"""Google Gemini provider: registered, key-based, isolated credentials.

Google is not a separate registry entry: the existing ``gemini`` provider
already targets the OpenAI-compatible Gemini endpoint and accepts both
GEMINI_API_KEY and GOOGLE_API_KEY. These tests prove the credential really
reaches the transport and lands only in ~/.idun/gemini.token.
"""
import argparse
import getpass
import json
import stat
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import ClassVar

from idun import providers as P


class _Stub(BaseHTTPRequestHandler):
    seen: ClassVar[list] = []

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
            "model": body.get("model", ""),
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

    def log_message(self, format, *args):
        pass


def _complete_against_stub(monkeypatch, tmp_path, env):
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Stub)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    _Stub.seen = []
    try:
        monkeypatch.setattr(P, "CONFIG_DIR", str(tmp_path))
        monkeypatch.setenv(
            "IDUN_GEMINI_BASE",
            f"http://127.0.0.1:{server.server_address[1]}/v1beta/openai")
        for key in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GEMINI_TOKEN"):
            monkeypatch.delenv(key, raising=False)
        for key, value in env.items():
            monkeypatch.setenv(key, value)
        return P.complete("gemini", "ping", no_cache=True)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def test_gemini_registered_as_google_provider():
    p = P.get_provider("gemini")
    assert "Google" in p.label
    assert p.base == "https://generativelanguage.googleapis.com/v1beta/openai"
    assert p.transport == "openai"
    assert "GEMINI_API_KEY" in p.env_keys
    assert "GOOGLE_API_KEY" in p.env_keys
    assert p.token_file.endswith("gemini.token")
    assert p.default_model in p.models


def test_gemini_complete_sends_google_api_key_to_stub(monkeypatch, tmp_path):
    result = _complete_against_stub(
        monkeypatch, tmp_path, {"GOOGLE_API_KEY": "goog-syn..._key"})
    assert getattr(result, "text", None) == "pong"
    assert len(_Stub.seen) == 1
    assert _Stub.seen[0]["path"] == "/v1beta/openai/chat/completions"
    assert _Stub.seen[0]["authorization"] == "Bearer goog-syn..._key"
    assert _Stub.seen[0]["model"] == P.get_provider("gemini").resolved_model()


def test_gemini_primary_env_key_wins_over_google_alias(monkeypatch, tmp_path):
    _complete_against_stub(monkeypatch, tmp_path, {
        "GEMINI_API_KEY": "primary-syn..._key",
        "GOOGLE_API_KEY": "alias-syn..._key",
    })
    assert _Stub.seen[0]["authorization"] == "Bearer primary-syn..._key"


def test_gemini_login_persists_only_to_gemini_token_file(monkeypatch, tmp_path):
    import idun_multi

    monkeypatch.setattr(P, "CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(getpass, "getpass", lambda prompt="": "goog-syn..._key")
    rc = idun_multi.cmd_login(argparse.Namespace(provider="gemini"))
    assert rc == 0
    token_file = tmp_path / "gemini.token"
    assert token_file.is_file()
    assert token_file.read_text(encoding="utf-8") == "goog-syn..._key"
    assert stat.S_IMODE(token_file.stat().st_mode) == 0o600
    assert not (tmp_path / "google.token").exists()
    assert not (tmp_path / "openai.token").exists()
    assert P.resolve_credential(P.get_provider("gemini")) == "goog-syn..._key"
