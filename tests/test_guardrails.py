"""Tests for idun.guardrails (L3: dry-run default, mutation on consent only).

Every test passes an explicit ``log_path`` under ``tmp_path`` so the suite
never touches the real ``~/.idun`` audit file, and ``IDUN_ALLOW_MUTATIONS``
is scrubbed from the environment so the env-policy escape hatch cannot
make an "unconfirmed" test pass by accident.
"""
import json
import os

import pytest

from idun import guardrails as G


@pytest.fixture(autouse=True)
def _no_env_policy(monkeypatch):
    monkeypatch.delenv("IDUN_ALLOW_MUTATIONS", raising=False)
    monkeypatch.delenv("IDUN_ACTIONS_LOG", raising=False)
    yield


# --- read-only actions ---------------------------------------------------

def test_read_only_always_executes(tmp_path):
    log = str(tmp_path / "actions.jsonl")

    res = G.run_action(
        "scan_hosts", lambda: "3 hosts", kind=G.READ_ONLY, log_path=log,
    )
    assert res.status == G.STATUS_EXECUTED
    assert res.result == "3 hosts"
    assert res.audit_path == log


def test_read_only_error_is_audited_and_reraised(tmp_path):
    log = str(tmp_path / "actions.jsonl")

    def boom():
        raise RuntimeError("secret sk-abc123 in message")

    with pytest.raises(RuntimeError):
        G.run_action("bad_scan", boom, kind=G.READ_ONLY, log_path=log)

    with open(log, encoding="utf-8") as fh:
        line = json.loads(fh.read().splitlines()[-1])
    assert line["status"] == G.STATUS_ERROR
    assert line["error_type"] == "RuntimeError"
    # No secret may leak into the audit log — only the error *type*.
    assert "sk-abc123" not in json.dumps(line)


# --- mutations: dry-run is the default ------------------------------------

def test_mutation_defaults_to_dry_run_and_does_not_call_fn(tmp_path):
    log = str(tmp_path / "actions.jsonl")
    calls = []

    res = G.run_action(
        "apply_firewall",
        lambda: calls.append(1) or "applied",
        kind=G.MUTATION,
        log_path=log,
    )
    assert res.status == G.STATUS_DRY_RUN
    assert res.result is None
    assert calls == []  # the whole point: fn was never invoked
    assert "not confirmed" in res.reason

    with open(log, encoding="utf-8") as fh:
        line = json.loads(fh.read().splitlines()[-1])
    assert line == {
        "ts": line["ts"],
        "action": "apply_firewall",
        "kind": G.MUTATION,
        "status": G.STATUS_DRY_RUN,
        "reason": "mutation not confirmed — fn was not called",
    }


def test_mutation_confirmed_executes(tmp_path):
    log = str(tmp_path / "actions.jsonl")

    res = G.run_action(
        "apply_firewall", lambda: "applied",
        kind=G.MUTATION, confirmed=True, log_path=log,
    )
    assert res.status == G.STATUS_EXECUTED
    assert res.result == "applied"


def test_confirm_callback_can_grant(tmp_path):
    """The future physical-button hook: callback decides."""
    log = str(tmp_path / "actions.jsonl")
    asked = []

    res = G.run_action(
        "vpn_up", lambda: "up",
        kind=G.MUTATION, confirm_callback=lambda n: asked.append(n) or True,
        log_path=log,
    )
    assert res.status == G.STATUS_EXECUTED
    assert asked == ["vpn_up"]


def test_broken_confirm_callback_means_no(tmp_path):
    """A broken button must never turn into a maybe."""
    log = str(tmp_path / "actions.jsonl")

    def broken(_name):
        raise OSError("button wiring fault")

    res = G.run_action(
        "vpn_up", lambda: "up",
        kind=G.MUTATION, confirm_callback=broken, log_path=log,
    )
    assert res.status == G.STATUS_DRY_RUN


def test_env_policy_escape_hatch(tmp_path, monkeypatch):
    """IDUN_ALLOW_MUTATIONS=1 is the documented headless automation path."""
    log = str(tmp_path / "actions.jsonl")
    monkeypatch.setenv("IDUN_ALLOW_MUTATIONS", "1")

    res = G.run_action("apply_firewall", lambda: "ok", kind=G.MUTATION, log_path=log)
    assert res.status == G.STATUS_EXECUTED


# --- audit trail shape -----------------------------------------------------

def test_audit_file_is_jsonl_with_0600(tmp_path):
    log = str(tmp_path / "actions.jsonl")
    G.run_action("a", lambda: None, kind=G.READ_ONLY, log_path=log)
    G.run_action("b", lambda: None, kind=G.MUTATION, log_path=log)  # dry-run

    with open(log, encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    assert len(lines) == 2
    for line in lines:
        json.loads(line)  # every line is valid JSON
    mode = os.stat(log).st_mode & 0o777
    assert mode == 0o600


def test_audit_path_env_override(monkeypatch, tmp_path):
    custom = str(tmp_path / "custom-audit.jsonl")
    monkeypatch.setenv("IDUN_ACTIONS_LOG", custom)
    assert G.audit_path() == custom


def test_audit_path_default_shape():
    default = G.audit_path()
    assert default.endswith(os.path.join(".idun", ".actions.jsonl"))


def test_unknown_kind_rejected(tmp_path):
    with pytest.raises(ValueError):
        G.run_action("x", lambda: None, kind="destruction", log_path=str(tmp_path / "a.jsonl"))


def test_args_kwargs_pass_through(tmp_path):
    log = str(tmp_path / "actions.jsonl")

    def add(a, b=0):
        return a + b

    res = G.run_action(
        "add", add, args=(2,), kwargs={"b": 3},
        kind=G.READ_ONLY, log_path=log,
    )
    assert res.result == 5
