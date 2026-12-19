#!/usr/bin/env python3
"""Idun MCP server (stdio, stdlib-only).

Exposes the NatureLM-Idun-5-MoE agent as MCP tools so other agents/clients
can call it. No FastMCP / httpx / pydantic: implements the minimal MCP
JSON-RPC-over-stdio wire contract with only the standard library.

Tools:
  idun_chat(prompt) -> final answer text
  idun_trace(prompt) -> full agent trajectory (steps + text)

Auth: reads FOUNDRY_TOKEN / FOUNDRY_RESOURCE / FOUNDRY_AGENT from the
environment (same as the CLI). Entra device-code login is the caller's job
(`idun login`); this server only relays.

Run:
  python3 idun_mcp.py            # stdio MCP server
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from idun import __version__ as IDUN_VERSION
from idun import providers as P
from idun.client import IdunClient

TOOLS = [
    {
        "name": "idun_chat",
        "description": "Ask the NatureLM-Idun-5-MoE agent a question and return the final answer text.",
        "inputSchema": {
            "type": "object",
            "properties": {"prompt": {"type": "string",
                                      "description": "The user prompt for the Idun agent."}},
            "required": ["prompt"],
        },
    },
    {
        "name": "idun_trace",
        "description": ("Ask the Idun agent and return the FULL trajectory (reasoning + "
                        "tool calls) plus the final text — for auditable, visible tool-agent use."),
        "inputSchema": {
            "type": "object",
            "properties": {"prompt": {"type": "string",
                                      "description": "The user prompt for the Idun agent."}},
            "required": ["prompt"],
        },
    },
    {
        "name": "idun_export",
        "description": ("Run a prompt and return the full agent trajectory as JSON or "
                        "human-readable Markdown (for archival / audit)."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "The user prompt."},
                "format": {"type": "string", "enum": ["json", "md"], "default": "json",
                           "description": "Output format."},
            },
            "required": ["prompt"],
        },
    },
    {
        "name": "idun_diff",
        "description": ("Compare two prompts' agent trajectories side-by-side and return "
                        "shared / unique tool queries and whether the final answer matches."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "prompt_a": {"type": "string", "description": "First prompt."},
                "prompt_b": {"type": "string", "description": "Second prompt."},
                "format": {"type": "string", "enum": ["json", "md"], "default": "md",
                           "description": "Diff output format."},
            },
            "required": ["prompt_a", "prompt_b"],
        },
    },
    {
        "name": "idun_packs",
        "description": "List the available bundled prompt packs (name, count, title).",
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "idun_run",
        "description": "Run a prompt from a bundled pack by name + key. For batch: pass 'keys' (array) to run several, or 'all'=true to run the entire pack.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "pack": {"type": "string", "description": "Pack name, e.g. 'contoso'."},
                "key": {"type": "string", "description": "Single prompt key (omit if using keys/all)."},
                "keys": {"type": "array", "items": {"type": "string"},
                         "description": "Multiple prompt keys to run as a batch."},
                "all": {"type": "boolean", "default": False,
                        "description": "Run every prompt in the pack."}
            },
            "required": ["pack"],
        },
    },
    {
        "name": "idun_token",
        "description": ("Inspect the stored Foundry token state WITHOUT exposing the secret. "
                        "Returns validity, seconds-until-expiry, and (if present) the account UPN. "
                        "Use this to debug auth before calling the agent tools."),
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "idun_providers",
        "description": (
            "List every provider in the Idun registry: id, label, transport, "
            "credential state and tier."),
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "idun_ask",
        "description": (
            "Send one prompt to ANY provider in the registry (not just the "
            "Azure agent) and return the normalized completion."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "The prompt to send."},
                "provider": {"type": "string",
                             "description": "Provider id (e.g. groq). Defaults to active."},
                "model": {"type": "string", "description": "Model id override."},
                "system": {"type": "string", "description": "System prompt."},
                "max_tokens": {"type": "integer", "default": 1024},
            },
            "required": ["prompt"],
        },
    },
    {
        "name": "idun_race",
        "description": (
            "Fan one prompt at several providers and return latency + preview "
            "+ error state for each."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "The prompt."},
                "providers": {"type": "string",
                              "description": "Comma-separated provider ids."},
                "max_tokens": {"type": "integer", "default": 512},
            },
            "required": ["prompt"],
        },
    },
]


def _client():
    return IdunClient()


def _tool_chat(prompt):
    res = _client().complete(prompt)
    return res.text


def _tool_trace(prompt):
    res = _client().complete(prompt)
    return {
        "text": res.text,
        "steps": [s.__dict__ for s in res.steps],
        "model": res.model,
    }


def _tool_export(prompt, fmt="json"):
    res = _client().complete(prompt)
    if fmt == "md":
        return res.to_markdown()
    return res.to_json()


def _tool_diff(prompt_a, prompt_b, fmt="md"):
    from idun import diff_traces, format_diff
    ra = _client().complete(prompt_a)
    rb = _client().complete(prompt_b)
    d = diff_traces(ra, rb)
    return format_diff(d, fmt)


def _tool_packs():
    from idun import list_packs
    return list_packs()


def _tool_run(pack, key=None, keys=None, all_pack=False):
    from idun import get_prompt, run_pack
    if all_pack or keys:
        selected = None if all_pack else (keys or [])
        results = run_pack(pack, keys=selected)
        out = []
        for k, r in results:
            if isinstance(r, Exception):
                out.append({"key": k, "error": str(r)})
            else:
                out.append({"key": k, "text": r.text})
        return out
    # single-key path
    prompt = get_prompt(pack, key)
    return _tool_chat(prompt)


def _tool_providers():
    """List all registry providers with credential + tier state."""
    rows = []
    for p in P.list_providers():
        cred = P.credential_status(p)
        rows.append({
            "id": p.id,
            "label": p.label,
            "transport": p.transport,
            "tier": "free" if p.free_tier else "paid",
            "credential": cred,
            "default_model": p.resolved_model(),
        })
    return rows


def _tool_ask(prompt, provider=None, model="", system="", max_tokens=1024):
    """Run one prompt through the multi-provider registry (any backend)."""
    pid = provider or P.default_provider()
    comp = P.complete(pid, prompt, model=model or "", system=system or "",
                      max_tokens=int(max_tokens))
    return comp.to_dict()


def _tool_race(prompt, providers=None, max_tokens=512):
    """Fan a prompt at several providers; return latency + preview + state."""
    if providers:
        pids = [x.strip() for x in providers.split(",") if x.strip()]
    else:
        pids = [p.id for p in P.list_providers()
                if P.credential_status(p) != "none"
                and p.transport != "azure"]
    out = []
    for pid in pids:
        try:
            comp = P.complete(pid, prompt, max_tokens=int(max_tokens))
            out.append({
                "provider": pid,
                "state": "ok",
                "latency_ms": comp.latency_ms,
                "tokens": comp.total_tokens,
                "model": comp.model,
                "preview": comp.text.strip().split("\n")[0][:160],
            })
        except (RuntimeError, ValueError) as e:
            out.append({"provider": pid, "state": "error", "error": str(e)[:200]})
    return out


def _tool_token():
    """Inspect token state without leaking the secret."""
    import time
    info = {"has_env_token": bool(os.environ.get("FOUNDRY_TOKEN"))}
    try:
        from idun.auth import _load_meta
        meta = _load_meta()
        if meta:
            exp = float(meta.get("expires_at", 0))
            left = exp - time.time()
            info["stored_token_present"] = bool(meta.get("access_token"))
            info["expires_in_seconds"] = int(left)
            info["valid"] = left > 300
            acct = meta.get("account_upn") or meta.get("username")
            if acct:
                info["account"] = acct
        else:
            info["stored_token_present"] = False
            info["valid"] = False
    except Exception as e:  # noqa: BLE001  # token metadata read is best-effort
        info["error"] = str(e)[:200]
    return info


def _dispatch(req):
    method = req.get("method")
    rid = req.get("id")
    params = req.get("params") or {}

    if method == "initialize":
        return {
            "jsonrpc": "2.0", "id": rid,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "idun-mcp", "version": IDUN_VERSION},
            },
        }
    if method == "notifications/initialized":
        return None  # notification: no response
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            if name == "idun_chat":
                out = _tool_chat(args.get("prompt", ""))
                content = [{"type": "text", "text": str(out)}]
            elif name == "idun_trace":
                out = _tool_trace(args.get("prompt", ""))
                content = [{"type": "text", "text": json.dumps(out, ensure_ascii=False, indent=2)}]
            elif name == "idun_export":
                out = _tool_export(args.get("prompt", ""), args.get("format", "json"))
                content = [{"type": "text", "text": str(out)}]
            elif name == "idun_diff":
                out = _tool_diff(args.get("prompt_a", ""), args.get("prompt_b", ""),
                                  args.get("format", "md"))
                content = [{"type": "text", "text": str(out)}]
            elif name == "idun_packs":
                out = _tool_packs()
                content = [{"type": "text", "text": json.dumps(out, ensure_ascii=False, indent=2)}]
            elif name == "idun_run":
                out = _tool_run(args.get("pack", ""), key=args.get("key"),
                                keys=args.get("keys"), all_pack=args.get("all", False))
                content = [{"type": "text", "text": str(out)}]
            elif name == "idun_token":
                out = _tool_token()
                content = [{"type": "text", "text": json.dumps(out, ensure_ascii=False, indent=2)}]
            elif name == "idun_providers":
                out = _tool_providers()
                content = [{"type": "text", "text": json.dumps(out, ensure_ascii=False, indent=2)}]
            elif name == "idun_ask":
                out = _tool_ask(args.get("prompt", ""),
                                provider=args.get("provider"),
                                model=args.get("model", ""),
                                system=args.get("system", ""),
                                max_tokens=args.get("max_tokens", 1024))
                content = [{"type": "text", "text": json.dumps(out, ensure_ascii=False, indent=2)}]
            elif name == "idun_race":
                out = _tool_race(args.get("prompt", ""),
                                providers=args.get("providers"),
                                max_tokens=args.get("max_tokens", 512))
                content = [{"type": "text", "text": json.dumps(out, ensure_ascii=False, indent=2)}]
            else:
                raise ValueError(f"unknown tool: {name}")
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": content}}
        except Exception as e:  # noqa: BLE001  # MCP tool errors become JSON-RPC errors
            return {"jsonrpc": "2.0", "id": rid,
                    "error": {"code": -32603, "message": str(e)[:400]}}
    if rid is not None:
        return {"jsonrpc": "2.0", "id": rid,
                "error": {"code": -32601, "message": f"method not found: {method}"}}
    return None


def main():
    # Provide a token if one is already stored and still valid. We do NOT call
    # load_token()/maybe_refresh() here: that would trigger an interactive
    # device-code login on an expired token, which hangs a headless MCP server.
    # A missing/invalid token simply yields a clean "no token" error on call.
    if not os.environ.get("FOUNDRY_TOKEN"):
        try:
            from idun.auth import _load_meta
            meta = _load_meta()
            if meta:
                exp = float(meta.get("expires_at", 0))
                tok = meta.get("access_token", "")
                # only use it if it is not already within the refresh slack
                if tok and (exp - __import__("time").time()) > 300:
                    os.environ["FOUNDRY_TOKEN"] = tok
        except Exception:  # noqa: BLE001,S110  # token env load is best-effort
            pass
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = _dispatch(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
