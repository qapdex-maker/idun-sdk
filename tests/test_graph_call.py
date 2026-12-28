"""`idun graph call` — CLI parsing, URL building, token resolution, mocked HTTP.

Matches the Semantics Console command ``idun graph call {method} {path}``.
All HTTP is mocked; the suite never contacts graph.microsoft.com.
"""
from __future__ import annotations

import io
import json
import urllib.error
from types import SimpleNamespace

import pytest

import idun_cli as cli
from idun import graph as G


class _FakeResp:
    def __init__(self, status: int, body: bytes):
        self.status = status
        self._body = body

    def read(self):
        return self._body

    def getcode(self):
        return self.status

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _args(**overrides):
    base = {
        "graph_command": "call",
        "method": "GET",
        "path": "/me",
        "api_version": "v1.0",
        "token": "test-graph-token",
        "data": None,
        "header": [],
        "raw": False,
        "json": False,
    }
    base.update(overrides)
    return SimpleNamespace(**base)


def _clear_token_env(monkeypatch, tmp_path):
    monkeypatch.delenv("GRAPH_TOKEN", raising=False)
    monkeypatch.delenv("MS_GRAPH_TOKEN", raising=False)
    monkeypatch.delenv("FOUNDRY_TOKEN", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(G, "graph_token_file",
                        lambda: str(tmp_path / ".idun" / "graph.token"))


# --- CLI argument parsing -------------------------------------------------

def test_parser_graph_call_matches_semantics_console_shape():
    args = cli.build_parser().parse_args(["graph", "call", "GET", "/me"])
    assert args.command == "graph"
    assert args.graph_command == "call"
    assert args.method == "GET"
    assert args.path == "/me"
    assert args.api_version == "v1.0"
    assert args.func is cli.cmd_graph


def test_parser_accepts_optional_flags():
    args = cli.build_parser().parse_args([
        "graph", "call", "post", "me/events",
        "--api-version", "beta",
        "--token", "abc",
        "--data", '{"subject":"Hi"}',
        "--header", "ConsistencyLevel: eventual",
        "--header", "Prefer: outlook.timezone=\"UTC\"",
        "--json",
    ])
    assert args.method == "post"
    assert args.path == "me/events"
    assert args.api_version == "beta"
    assert args.token == "abc"
    assert args.data == '{"subject":"Hi"}'
    assert args.header == [
        "ConsistencyLevel: eventual",
        'Prefer: outlook.timezone="UTC"',
    ]
    assert args.json is True
    assert args.raw is False


def test_parser_version_alias_and_body_alias():
    args = cli.build_parser().parse_args([
        "graph", "call", "PATCH", "/me",
        "--version", "beta",
        "--body", "@payload.json",
        "--raw",
    ])
    assert args.api_version == "beta"
    assert args.data == "@payload.json"
    assert args.raw is True


def test_parser_help_lists_graph_call(capsys):
    with pytest.raises(SystemExit) as exc:
        cli.build_parser().parse_args(["graph", "call", "--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "Microsoft Graph" in out or "graph.microsoft.com" in out
    assert "--api-version" in out
    assert "--token" in out


# --- URL construction -----------------------------------------------------

@pytest.mark.parametrize("path,version,expected", [
    ("/me", "v1.0", "https://graph.microsoft.com/v1.0/me"),
    ("me", "v1.0", "https://graph.microsoft.com/v1.0/me"),
    ("/me/events", "v1.0", "https://graph.microsoft.com/v1.0/me/events"),
    ("/users/{id}", "v1.0", "https://graph.microsoft.com/v1.0/users/{id}"),
    ("/me", "beta", "https://graph.microsoft.com/beta/me"),
    ("me/events", "beta", "https://graph.microsoft.com/beta/me/events"),
    ("/me/events?$top=5", "v1.0",
     "https://graph.microsoft.com/v1.0/me/events?$top=5"),
    ("/v1.0/me", "beta", "https://graph.microsoft.com/v1.0/me"),
    ("https://graph.microsoft.com/v1.0/me", "beta",
     "https://graph.microsoft.com/v1.0/me"),
    ("https://graph.microsoft.com/beta/me/events", "v1.0",
     "https://graph.microsoft.com/beta/me/events"),
    ("https://graph.microsoft.com/me", "v1.0",
     "https://graph.microsoft.com/v1.0/me"),
])
def test_build_graph_url(path, version, expected):
    assert G.build_graph_url(path, version) == expected


def test_build_graph_url_rejects_foreign_host():
    with pytest.raises(G.GraphError, match="graph.microsoft.com"):
        G.build_graph_url("https://evil.example/me")


def test_invalid_api_version():
    with pytest.raises(G.GraphError, match="invalid Graph API version"):
        G.build_graph_url("/me", "v2.0")


# --- method validation ----------------------------------------------------

@pytest.mark.parametrize("method", ["GET", "get", "Post", "PATCH", "put",
                                    "DELETE", "head"])
def test_normalize_method_accepts_allowed(method):
    assert G.normalize_method(method) == method.upper()


def test_normalize_method_rejects_unknown():
    with pytest.raises(G.GraphError, match="invalid HTTP method"):
        G.normalize_method("TRACE")


def test_cmd_graph_invalid_method_exits_cleanly(capsys, monkeypatch, tmp_path):
    _clear_token_env(monkeypatch, tmp_path)
    rc = cli.cmd_graph(_args(method="TRACE"))
    assert rc == 1
    err = capsys.readouterr().err
    assert "invalid HTTP method" in err
    assert "TRACE" in err


# --- token resolution -----------------------------------------------------

def test_token_flag_wins(monkeypatch, tmp_path):
    _clear_token_env(monkeypatch, tmp_path)
    monkeypatch.setenv("GRAPH_TOKEN", "from-env")
    assert G.resolve_graph_token("from-flag") == "from-flag"


def test_token_from_graph_token_env(monkeypatch, tmp_path):
    _clear_token_env(monkeypatch, tmp_path)
    monkeypatch.setenv("GRAPH_TOKEN", "env-graph")
    monkeypatch.setenv("MS_GRAPH_TOKEN", "env-ms")
    assert G.resolve_graph_token() == "env-graph"


def test_token_from_ms_graph_token_env(monkeypatch, tmp_path):
    _clear_token_env(monkeypatch, tmp_path)
    monkeypatch.setenv("MS_GRAPH_TOKEN", "env-ms")
    assert G.resolve_graph_token() == "env-ms"


def test_token_from_file(monkeypatch, tmp_path):
    _clear_token_env(monkeypatch, tmp_path)
    token_dir = tmp_path / ".idun"
    token_dir.mkdir()
    (token_dir / "graph.token").write_text("file-token\n", encoding="utf-8")
    assert G.resolve_graph_token() == "file-token"


def test_foundry_token_is_not_used(monkeypatch, tmp_path):
    _clear_token_env(monkeypatch, tmp_path)
    monkeypatch.setenv("FOUNDRY_TOKEN", "foundry-audience-token")
    with pytest.raises(G.GraphError, match="No Graph bearer token"):
        G.resolve_graph_token()


def test_missing_token_error_does_not_mention_a_secret(monkeypatch, tmp_path):
    _clear_token_env(monkeypatch, tmp_path)
    with pytest.raises(G.GraphError) as exc:
        G.resolve_graph_token()
    msg = str(exc.value)
    assert "GRAPH_TOKEN" in msg
    assert "MS_GRAPH_TOKEN" in msg
    assert "--token" in msg


def test_cmd_graph_missing_token(capsys, monkeypatch, tmp_path):
    _clear_token_env(monkeypatch, tmp_path)
    rc = cli.cmd_graph(_args(token=None))
    assert rc == 1
    captured = capsys.readouterr()
    assert "No Graph bearer token" in captured.err
    assert captured.out == ""


# --- body / headers -------------------------------------------------------

def test_load_request_body_json_string():
    body = G.load_request_body('{"subject":"Hi"}')
    assert json.loads(body) == {"subject": "Hi"}


def test_load_request_body_from_file(tmp_path):
    path = tmp_path / "event.json"
    path.write_text('{"subject":"FromFile"}', encoding="utf-8")
    body = G.load_request_body("@" + str(path))
    assert json.loads(body) == {"subject": "FromFile"}


def test_load_request_body_rejects_non_json():
    with pytest.raises(G.GraphError, match="JSON"):
        G.load_request_body("not-json")


def test_parse_header_flag():
    assert G.parse_header_flag("ConsistencyLevel: eventual") == (
        "ConsistencyLevel", "eventual")


def test_parse_header_flag_rejects_missing_colon():
    with pytest.raises(G.GraphError, match="--header"):
        G.parse_header_flag("NoColon")


# --- mocked HTTP ----------------------------------------------------------

def test_graph_get_success(monkeypatch, capsys, tmp_path):
    _clear_token_env(monkeypatch, tmp_path)
    seen = {}

    def fake_urlopen(req, timeout=0):
        seen["url"] = req.full_url
        seen["method"] = req.get_method()
        seen["headers"] = {k.lower(): v for k, v in req.header_items()}
        seen["timeout"] = timeout
        return _FakeResp(200, b'{"displayName":"Ada"}')

    monkeypatch.setattr(G.urllib.request, "urlopen", fake_urlopen)
    rc = cli.cmd_graph(_args(method="get", path="me"))
    assert rc == 0
    assert seen["url"] == "https://graph.microsoft.com/v1.0/me"
    assert seen["method"] == "GET"
    assert seen["headers"]["authorization"] == "Bearer test-graph-token"
    assert seen["headers"]["accept"] == "application/json"
    out = capsys.readouterr().out
    assert json.loads(out)["displayName"] == "Ada"


def test_graph_post_sends_json_body(monkeypatch, capsys, tmp_path):
    _clear_token_env(monkeypatch, tmp_path)
    seen = {}

    def fake_urlopen(req, timeout=0):
        seen["url"] = req.full_url
        seen["method"] = req.get_method()
        seen["headers"] = {k.lower(): v for k, v in req.header_items()}
        seen["data"] = req.data
        return _FakeResp(201, b'{"id":"evt-1"}')

    monkeypatch.setattr(G.urllib.request, "urlopen", fake_urlopen)
    rc = cli.cmd_graph(_args(
        method="POST",
        path="/me/events",
        api_version="beta",
        data='{"subject":"Standup"}',
        header=["Prefer: outlook.timezone=\"UTC\""],
    ))
    assert rc == 0
    assert seen["url"] == "https://graph.microsoft.com/beta/me/events"
    assert seen["method"] == "POST"
    assert seen["headers"]["content-type"] == "application/json"
    assert seen["headers"]["prefer"] == 'outlook.timezone="UTC"'
    assert json.loads(seen["data"]) == {"subject": "Standup"}
    assert json.loads(capsys.readouterr().out)["id"] == "evt-1"


def test_graph_http_error_prints_body_and_returns_nonzero(monkeypatch, capsys,
                                                         tmp_path):
    _clear_token_env(monkeypatch, tmp_path)

    def fake_urlopen(req, timeout=0):
        raise urllib.error.HTTPError(
            req.full_url, 404, "Not Found", hdrs={},
            fp=io.BytesIO(b'{"error":{"code":"Request_ResourceNotFound"}}'),
        )

    monkeypatch.setattr(G.urllib.request, "urlopen", fake_urlopen)
    rc = cli.cmd_graph(_args(path="/me/missing"))
    assert rc == 1
    captured = capsys.readouterr()
    assert "Request_ResourceNotFound" in captured.out
    assert "HTTP 404" in captured.err
    assert "test-graph-token" not in captured.err
    assert "test-graph-token" not in captured.out


def test_graph_network_error_returns_nonzero(monkeypatch, capsys, tmp_path):
    _clear_token_env(monkeypatch, tmp_path)

    def fake_urlopen(req, timeout=0):
        raise urllib.error.URLError("dns failed")

    monkeypatch.setattr(G.urllib.request, "urlopen", fake_urlopen)
    rc = cli.cmd_graph(_args())
    assert rc == 1
    err = capsys.readouterr().err
    assert "network error" in err
    assert "test-graph-token" not in err


def test_graph_raw_output(monkeypatch, capsys, tmp_path):
    _clear_token_env(monkeypatch, tmp_path)

    def fake_urlopen(req, timeout=0):
        return _FakeResp(200, b'{"a":1}')

    monkeypatch.setattr(G.urllib.request, "urlopen", fake_urlopen)
    rc = cli.cmd_graph(_args(raw=True))
    assert rc == 0
    assert capsys.readouterr().out.strip() == '{"a":1}'


def test_main_propagates_graph_failure(monkeypatch, tmp_path):
    _clear_token_env(monkeypatch, tmp_path)
    monkeypatch.setattr(cli, "maybe_welcome", lambda: None)
    monkeypatch.setattr(
        "sys.argv",
        ["idun", "graph", "call", "GET", "/me"],
    )
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code == 1
