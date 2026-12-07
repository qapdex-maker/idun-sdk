"""OpenAI transport must actually consume the OpenAI key (offline proof).

A resolver returning a value is not enough: the credential has to reach the
transport. These tests point the OpenAI provider at a local stub server and
inspect the request that was really sent. No live call, no real secret.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from idun import providers as P


class _Stub(BaseHTTPRequestHandler):
    seen = []

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length).decode("utf-8"))
        _Stub.seen.append({
            "path": self.path,
            "authorization": self.headers.get("Authorization", ""),
            "model": body.get("model", ""),
        })
        payload = {
            "id": "chatcmpl-stub", "object": "chat.completion", "created": 0,
            "model": body.get("model", "gpt-4o-mini"),
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": "pong"}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1,
                      "total_tokens": 2},
        }
        data = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format, *args):  # noqa: A002 - BaseHTTPRequestHandler signature
        pass


def _stub_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Stub)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def test_openai_complete_sends_bearer_key_to_configured_base(monkeypatch, tmp_path):
    server, thread = _stub_server()
    _Stub.seen = []
    try:
        monkeypatch.setattr(P, "CONFIG_DIR", str(tmp_path))
        monkeypatch.setenv("IDUN_OPENAI_BASE",
                           "http://127.0.0.1:%d/v1" % server.server_address[1])
        monkeypatch.setenv("OPENAI_API_KEY", "sk_synthetic_transport_key")
        result = P.complete("openai", "ping", model="gpt-4o-mini",
                            max_tokens=16, no_cache=True)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)

    assert getattr(result, "text", None) == "pong"
    assert len(_Stub.seen) == 1
    assert _Stub.seen[0]["path"] == "/v1/chat/completions"
    assert _Stub.seen[0]["authorization"] == "Bearer sk_synthetic_transport_key"
    assert _Stub.seen[0]["model"] == "gpt-4o-mini"


def test_openai_complete_without_key_fails_before_any_request(monkeypatch, tmp_path):
    _Stub.seen = []
    monkeypatch.setattr(P, "CONFIG_DIR", str(tmp_path))
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_TOKEN", raising=False)
    try:
        P.complete("openai", "ping", no_cache=True)
    except RuntimeError as exc:
        assert "no credential" in str(exc)
    else:
        raise AssertionError("missing key must raise")
    assert _Stub.seen == []
