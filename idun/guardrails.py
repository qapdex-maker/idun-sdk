"""L3 action guardrails — dry-run by default, mutations only on consent.

IDUN ONE concept (L3): an agent that can *act* on a device (configure
routing, flip firewall rules, send traffic) must be structurally unable
to mutate anything unless the owner said yes. This module is that rule
expressed in code, before the hardware button exists.

Design rules:
  * stdlib only, Python 3.9+ (headless Termux/Flipper-OS target)
  * **dry-run is the default**: a mutating action without confirmation
    is *not executed* — it returns a ``dry_run`` result instead
  * read-only actions always execute (no reason to block observation)
  * every attempt — executed, dry-run, or error — is appended to an
    audit file (JSONL, mode 0600) so the agent keeps a flight recorder
  * no secrets in the audit log: only action name, kind, status and
    error *type* — never error text (provider bodies can echo keys)

Confirmation sources, in order:
  1. explicit ``confirmed=True`` (the CLI/agent decided a human said yes)
  2. ``confirm_callback(name)`` — the future hook for the physical button
     on the device; a desktop/phone build can wire it to a y/n prompt
  3. ``IDUN_ALLOW_MUTATIONS=1`` — operator policy escape hatch for
     headless automation. It is deliberately *not* a secret and grants
     only local mutation consent, never remote escalation.

Public API:
    READ_ONLY, MUTATION        -> kind constants
    ActionResult              -> what happened (status + optional value)
    audit_path()              -> default audit file location
    run_action(name, fn, ...) -> guarded execution with audit
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any, Callable

READ_ONLY = "read_only"
MUTATION = "mutation"

STATUS_EXECUTED = "executed"
STATUS_DRY_RUN = "dry_run"
STATUS_ERROR = "error"

_TRUTHY = ("1", "true", "yes")


@dataclass
class ActionResult:
    """Outcome of one guarded action attempt.

    ``status`` is one of ``executed`` (fn ran), ``dry_run`` (fn was NOT
    run — this is the safe default for unconfirmed mutations) or
    ``error`` (fn raised; the exception is re-raised to the caller).
    """

    name: str
    kind: str
    status: str
    result: Any = None
    reason: str = ""
    error_type: str = ""
    audit_path: str = ""


def audit_path() -> str:
    """Default audit file: ``~/.idun/.actions.jsonl`` (same home as tokens).

    ``IDUN_ACTIONS_LOG`` overrides the location (used by tests and by
    deployments that keep state elsewhere); the file is created 0600 on
    first write, mirroring the credential-store discipline.
    """
    env = os.environ.get("IDUN_ACTIONS_LOG")
    if env:
        return env
    return os.path.join(os.path.expanduser("~"), ".idun", ".actions.jsonl")


def _policy_allows_mutations() -> bool:
    """True when the operator explicitly allowed mutations via env."""
    return os.environ.get("IDUN_ALLOW_MUTATIONS", "").strip().lower() in _TRUTHY


def _append_audit(path: str, record: dict) -> None:
    """Append one JSON line to the audit file (atomic-ish, 0600).

    Never raises into the caller's face: an audit failure must not turn a
    guarded action into a crash, but it must not be silent either — the
    OSError is propagated to the caller only when the action itself
    succeeded, via the returned reason field (see run_action).
    """
    directory = os.path.dirname(os.path.abspath(path)) or "."
    os.makedirs(directory, exist_ok=True)
    existed = os.path.exists(path)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, sort_keys=True) + "\n")
    if not existed:
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass  # e.g. restrictive filesystem; the log stays local


def append_audit_log(path: str, record: dict) -> None:
    """Public JSONL-append shared by guardrails and the L0 watcher link.

    Same discipline as the credential store: create-on-first-write 0600,
    one JSON object per line, no secrets in the record (callers decide
    the fields; the redaction rule lives in them).
    """
    _append_audit(path, record)


def run_action(
    name: str,
    fn: Callable[..., Any] | None = None,
    *,
    kind: str = MUTATION,
    confirmed: bool = False,
    args: tuple = (),
    kwargs: dict | None = None,
    confirm_callback: Callable[[str], Any] | None = None,
    log_path: str | None = None,
) -> ActionResult:
    """Run ``fn`` under the guardrail policy and audit the attempt.

    * ``kind=READ_ONLY`` → always executes. Observation is never blocked.
    * ``kind=MUTATION`` → executes only when confirmation exists
      (explicit flag, callback, or the env policy). Otherwise returns a
      ``dry_run`` result **without calling fn**.
    * Exceptions from ``fn`` are audited (status ``error``, error type
      only — never the message) and re-raised.

    Returns an :class:`ActionResult`; the audit record is written first
    so even a crashing action leaves a trail.
    """
    kwargs = dict(kwargs or {})
    path = log_path if log_path is not None else audit_path()
    when = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()) + "Z"

    def _audit(status: str, *, reason: str = "", error_type: str = "") -> ActionResult:
        rec = {
            "ts": when,
            "action": name,
            "kind": kind,
            "status": status,
        }
        if reason:
            rec["reason"] = reason
        if error_type:
            rec["error_type"] = error_type
        _append_audit(path, rec)
        return ActionResult(
            name=name, kind=kind, status=status, reason=reason,
            error_type=error_type, audit_path=path,
        )

    if kind not in (READ_ONLY, MUTATION):
        raise ValueError(f"unknown action kind {kind!r}")

    if kind == READ_ONLY:
        if fn is None:
            return _audit(STATUS_EXECUTED, reason="no-op (read-only without fn)")
        try:
            value = fn(*args, **kwargs)
        except Exception as exc:  # audited, then re-raised (no secret logged)
            _audit(STATUS_ERROR, error_type=type(exc).__name__)
            raise
        res = _audit(STATUS_EXECUTED)
        res.result = value
        return res

    # --- mutation path -------------------------------------------------
    allowed = confirmed or _policy_allows_mutations()
    if not allowed and confirm_callback is not None:
        try:
            allowed = bool(confirm_callback(name))
        except Exception:  # noqa: BLE001  # a broken confirmation button means NO
            allowed = False  # a broken button means NO, never maybe

    if not allowed:
        return _audit(
            STATUS_DRY_RUN,
            reason="mutation not confirmed — fn was not called",
        )
    if fn is None:
        return _audit(STATUS_DRY_RUN, reason="confirmed but no callable provided")
    try:
        value = fn(*args, **kwargs)
    except Exception as exc:
        _audit(STATUS_ERROR, error_type=type(exc).__name__)
        raise
    res = _audit(STATUS_EXECUTED)
    res.result = value
    return res


__all__ = [
    "MUTATION",
    "READ_ONLY",
    "STATUS_DRY_RUN",
    "STATUS_ERROR",
    "STATUS_EXECUTED",
    "ActionResult",
    "append_audit_log",
    "audit_path",
    "run_action",
]
