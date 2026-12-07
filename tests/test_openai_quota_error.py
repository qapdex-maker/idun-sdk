"""OpenAI 429 handling: quota exhaustion is actionable, real rate limits retry."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from idun import providers as P


class _Stub429(BaseHTTPRequestHandler):
    mode = "quota"
    calls = 0

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        self.rfile.read(length)
        type(self).calls += 1
        if type(self).mode == "quota" or type(self).calls == 1:
            msg = ("You have no credits remaining. Add credits to continue "
                   "using the API." if type(self).mode == "quota"
                   else "Rate limit reached for requests")
            kind = "insufficient_quota" if type(self).mode == "quota" else "rate_limit_exceeded"
            body = json.dumps({"error": {"message": msg, "type": kind}}).encode()
            self.send_response(429)
        else:
            body = json.dumps({
                "id": "stub", "object": "chat.completion", "created": 0,
                "model": "gpt-4o-mini",
                "choices": [{"index": 0, "finish_reason": "stop",
                             "message": {"role": "assistant", "content": "pong"}}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1,
                          "total_tokens": 2},
            }).encode()
            self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):  # noqa: A002 - stdlib signature
        pass


@pytest.fixture
def stub(monkeypatch, tmp_path):
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Stub429)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setattr(_Stub429, "calls", 0)
    monkeypatch.setenv("IDUN_OPENAI_BASE",
                       "http://127.0.0.1:%d/v1" % server.server_address[1])
    monkeypatch.setenv("OPENAI_API_KEY", "sk_synthetic_quota_key")
    monkeypatch.setattr(P, "CONFIG_DIR", str(tmp_path))
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def test_quota_exhaustion_has_actionable_message_and_no_retry(stub, monkeypatch):
    monkeypatch.setattr(_Stub429, "mode", "quota")
    monkeypatch.setattr(P.time, "sleep",
                        lambda *_: pytest.fail("quota 429 must not be retried"))
    with pytest.raises(RuntimeError) as exc:
        P.complete("openai", "ping", no_cache=True)
    text = str(exc.value)
    assert "OpenAI account has no credits" in text
    assert "add credits" in text.lower()
    assert "platform.openai.com" in text
    assert _Stub429.calls == 1


def test_transient_rate_limit_is_retried(stub, monkeypatch):
    monkeypatch.setattr(_Stub429, "mode", "transient")
    sleeps = []
    monkeypatch.setattr(P.time, "sleep", lambda secs: sleeps.append(secs))
    result = P.complete("openai", "ping", no_cache=True)
    assert getattr(result, "text", None) == "pong"
    assert _Stub429.calls == 2
    assert sleeps and sleeps[0] > 0


def test_quota_message_is_provider_neutral_for_non_openai(stub, monkeypatch):
    # _post_json also serves the anthropic/hf transports; its quota text must
    # not claim an OpenAI account or link platform.openai.com there.
    monkeypatch.setattr(_Stub429, "mode", "quota")
    url = "http://127.0.0.1:%d/messages" % stub.server_address[1]
    with pytest.raises(P.ProviderHTTPError) as exc:
        P._post_json(url, {}, {}, 5, provider_id="anthropic")
    text = str(exc.value)
    assert exc.value.quota is True
    assert "OpenAI" not in text
    assert "platform.openai.com" not in text
    assert "anthropic" in text
    assert "no credits" in text
