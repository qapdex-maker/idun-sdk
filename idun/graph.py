"""Microsoft Graph HTTP helper for `idun graph call` (stdlib-only).

The Semantics Console (https://qapdex-maker.github.io/msgraph/react/) emits
``idun graph call {method} {path}`` for a Graph v1.0 request. This module
builds the matching ``https://graph.microsoft.com/<version><path>`` URL,
resolves a bearer token from flags / environment / ``~/.idun/graph.token``,
and performs the request with urllib.

No tenant coordinates or credentials are bundled. Tokens are never logged.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request

GRAPH_HOST = "graph.microsoft.com"
GRAPH_ORIGIN = "https://graph.microsoft.com"
DEFAULT_API_VERSION = "v1.0"
ALLOWED_API_VERSIONS = ("v1.0", "beta")
ALLOWED_METHODS = ("GET", "POST", "PATCH", "PUT", "DELETE", "HEAD")
TOKEN_ENV_VARS = ("GRAPH_TOKEN", "MS_GRAPH_TOKEN")
DEFAULT_TIMEOUT = 60


def graph_token_file() -> str:
    """Path of the optional on-disk Graph token (``~/.idun/graph.token``)."""
    return os.path.join(os.path.expanduser("~"), ".idun", "graph.token")


class GraphError(ValueError):
    """User-facing Graph CLI error (invalid input, missing token, bad URL)."""


def normalize_method(method: str) -> str:
    """Return an uppercase Graph HTTP method, or raise GraphError."""
    value = (method or "").strip().upper()
    if value not in ALLOWED_METHODS:
        allowed = ", ".join(ALLOWED_METHODS)
        raise GraphError(
            f"invalid HTTP method {method!r}. Use one of: {allowed}."
        )
    return value


def normalize_api_version(version: str | None) -> str:
    """Accept v1.0 / 1.0 / v1 / beta (case-insensitive). Default is v1.0."""
    raw = (version or DEFAULT_API_VERSION).strip().lower()
    if raw in ("v1.0", "1.0", "v1"):
        return "v1.0"
    if raw == "beta":
        return "beta"
    allowed = ", ".join(ALLOWED_API_VERSIONS)
    raise GraphError(
        f"invalid Graph API version {version!r}. Use one of: {allowed}."
    )


def _split_path_query(path: str) -> tuple[str, str]:
    if "?" not in path:
        return path, ""
    bare, query = path.split("?", 1)
    return bare, query


def _ensure_leading_slash(path: str) -> str:
    if not path:
        return "/"
    return path if path.startswith("/") else "/" + path


def _strip_version_prefix(path: str) -> tuple[str | None, str]:
    """If *path* already starts with /v1.0 or /beta, return that version."""
    lowered = path.lower()
    for ver in ALLOWED_API_VERSIONS:
        prefix = "/" + ver
        if lowered == prefix:
            return ver, "/"
        if lowered.startswith(prefix + "/"):
            return ver, path[len(prefix):] or "/"
    return None, path


def build_graph_url(path: str, version: str | None = None) -> str:
    """Build ``https://graph.microsoft.com/<version><path>``.

    *path* may be relative (``/me``, ``me``, ``/me/events?$top=5``) or a full
    ``https://graph.microsoft.com/...`` URL. A missing leading slash is added.
    When a full URL already includes ``/v1.0`` or ``/beta``, that version is
    kept. Otherwise *version* (default ``v1.0``) is inserted.
    """
    api_version = normalize_api_version(version)
    raw = (path or "").strip()
    if not raw:
        raise GraphError("Graph path is required (e.g. /me, /me/events).")

    parsed = urllib.parse.urlparse(raw)
    if parsed.scheme or parsed.netloc:
        if parsed.scheme.lower() != "https" or parsed.netloc.lower() != GRAPH_HOST:
            raise GraphError(
                "only https://graph.microsoft.com URLs are supported "
                f"(got {raw!r})."
            )
        rel = parsed.path or "/"
        query = parsed.query
        embedded, rest = _strip_version_prefix(_ensure_leading_slash(rel))
        use_version = embedded or api_version
        url = f"{GRAPH_ORIGIN}/{use_version}{_ensure_leading_slash(rest)}"
        if query:
            url += "?" + query
        return url

    rel, query = _split_path_query(raw)
    rel = _ensure_leading_slash(rel)
    embedded, rest = _strip_version_prefix(rel)
    use_version = embedded or api_version
    url = f"{GRAPH_ORIGIN}/{use_version}{_ensure_leading_slash(rest)}"
    if query:
        url += "?" + query
    return url


def resolve_graph_token(explicit: str | None = None) -> str:
    """Resolve a Graph bearer token without printing it.

    Order: ``--token``, ``GRAPH_TOKEN``, ``MS_GRAPH_TOKEN``,
    ``~/.idun/graph.token``. Foundry / Azure tokens are intentionally ignored:
    they are issued for a different audience.
    """
    if explicit is not None:
        tok = explicit.strip()
        if tok:
            return tok
    for name in TOKEN_ENV_VARS:
        tok = (os.environ.get(name) or "").strip()
        if tok:
            return tok
    try:
        with open(graph_token_file(), encoding="utf-8") as fh:
            tok = fh.read().strip()
            if tok:
                return tok
    except OSError:
        pass
    raise GraphError(
        "No Graph bearer token available. Pass --token, export GRAPH_TOKEN "
        "or MS_GRAPH_TOKEN, or store a token in ~/.idun/graph.token."
    )


def parse_header_flag(raw: str) -> tuple[str, str]:
    """Parse a ``Key: Value`` header flag."""
    text = (raw or "").strip()
    if ":" not in text:
        raise GraphError(
            f"invalid --header {raw!r}. Use 'Key: Value' (repeatable)."
        )
    key, value = text.split(":", 1)
    key = key.strip()
    value = value.strip()
    if not key:
        raise GraphError(
            f"invalid --header {raw!r}. Header name must not be empty."
        )
    return key, value


def load_request_body(data: str | None) -> bytes | None:
    """Return request body bytes from a JSON string or ``@file`` path."""
    if data is None:
        return None
    raw = data
    if raw.startswith("@"):
        path = raw[1:]
        if not path:
            raise GraphError("--data @file needs a file path after '@'.")
        try:
            with open(path, encoding="utf-8") as fh:
                raw = fh.read()
        except OSError as exc:
            raise GraphError(f"cannot read --data file {path!r}: {exc}") from exc
    text = raw.strip()
    if not text:
        return b""
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise GraphError(
            f"--data must be JSON (or @file containing JSON): {exc}"
        ) from exc
    return json.dumps(parsed, ensure_ascii=False).encode("utf-8")


def graph_request(
    method: str,
    url: str,
    token: str,
    body: bytes | None = None,
    extra_headers: list[tuple[str, str]] | None = None,
    timeout: int = DEFAULT_TIMEOUT,
) -> tuple[int, bytes]:
    """Perform one Graph HTTP request. Returns ``(status, body_bytes)``.

    HTTP error responses are returned (not raised) so the CLI can print the
    Graph error payload and still exit non-zero. Network failures raise
    GraphError.
    """
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    }
    if extra_headers:
        for key, value in extra_headers:
            headers[key] = value
    if body is not None:
        headers.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = getattr(resp, "status", None) or resp.getcode()
            return int(status), resp.read() or b""
    except urllib.error.HTTPError as exc:
        payload = b""
        try:
            payload = exc.read() or b""
        except OSError:
            payload = b""
        return int(exc.code), payload
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", exc)
        raise GraphError(f"network error calling Microsoft Graph: {reason}") from exc
    except TimeoutError as exc:
        raise GraphError("network error calling Microsoft Graph: timed out") from exc


def format_response_body(payload: bytes, raw: bool = False) -> str:
    """Decode a Graph response for CLI printing."""
    text = payload.decode("utf-8", "replace")
    if raw or not text.strip():
        return text
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return text
    return json.dumps(parsed, indent=2, ensure_ascii=False)
