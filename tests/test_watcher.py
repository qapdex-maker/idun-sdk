"""Tests for idun.watcher (L0: RP2350 protocol host side + FakeMCU stub).

The whole wake → session → sleep loop runs against a real PTY via
FakeMCU, so the acceptance criteria of the watcher ticket are proven on
x86 without any hardware: a wake starts a session, sleep terminates it
cleanly, power telemetry lands in the JSONL audit.
"""
import json
import os
import subprocess
import sys

import pytest

from idun import watcher as W

pytestmark = pytest.mark.skipif(
    not hasattr(os, "openpty"), reason="FakeMCU needs a POSIX pty")


class FakeSession:
    """The session contract: terminate(). Popen qualifies too."""

    def __init__(self):
        self.terminated = False

    def terminate(self):
        self.terminated = True


@pytest.fixture()
def mcu():
    fake = W.FakeMCU()
    yield fake
    fake.close()


@pytest.fixture()
def link(mcu, tmp_path):
    with W.WatcherLink(device=mcu.device) as lnk:
        yield lnk


# --- protocol -------------------------------------------------------------

def test_decode_roundtrip_wake():
    ev = W.decode_line('{"type": "wake", "source": "mic", "ts": "t"}\n')
    assert ev is not None and ev.type == W.EVT_WAKE and ev.source == "mic"


def test_decode_ignores_pong_and_junk():
    assert W.decode_line('{"type": "pong"}\n') is None
    assert W.decode_line("not json at all\n") is None
    assert W.decode_line('{"type": "battery_fire"}\n') is None


def test_decode_power_fields():
    ev = W.decode_line('{"type": "power", "mw": 740.5, "batt_pct": 82}\n')
    assert ev is not None
    assert ev.type == W.EVT_POWER
    assert ev.mw == 740.5
    assert ev.batt_pct == 82


def test_default_log_path_env_override(monkeypatch, tmp_path):
    monkeypatch.setenv("IDUN_WATCHER_LOG", str(tmp_path / "w.jsonl"))
    assert W.default_log_path() == str(tmp_path / "w.jsonl")


# --- link over a real PTY ---------------------------------------------------

def test_link_receives_wake(mcu, link):
    mcu.emit_wake("button")
    ev = link.next_event(timeout=2.0)
    assert ev is not None
    assert ev.type == W.EVT_WAKE
    assert ev.source == "button"


def test_link_answers_ping_with_pong(mcu, link):
    mcu.emit_ping()
    assert link.next_event(timeout=2.0) is None  # ping never surfaces
    assert mcu.recv_line(timeout=2.0) == json.dumps({"type": "pong"}, sort_keys=True)


def test_link_timeout_returns_none(mcu, link):
    assert link.next_event(timeout=0.2) is None


# --- supervisor: the HER-6 acceptance criteria -------------------------------

def test_wake_starts_session_sleep_stops_it_cleanly(mcu, link, tmp_path):
    log = str(tmp_path / "watcher.jsonl")
    started = []

    def on_wake(event):
        session = FakeSession()
        started.append((event.source, session))
        return session

    sup = W.AgentSupervisor(link, on_wake, log_path=log)

    # 1) wake starts the session
    mcu.emit_wake("mic")
    ev = link.next_event(timeout=2.0)
    sup.handle(ev)
    assert len(started) == 1
    assert started[0][0] == "mic"
    assert sup.session is started[0][1]
    assert not started[0][1].terminated

    # 2) a bouncing second wake is ignored, not a second session
    mcu.emit_wake("button")
    sup.handle(link.next_event(timeout=2.0))
    assert len(started) == 1

    # 3) sleep terminates cleanly and ACKs the MCU
    mcu.emit_sleep()
    sup.handle(link.next_event(timeout=2.0))
    assert started[0][1].terminated is True
    assert sup.session is None
    assert mcu.recv_line(timeout=2.0) == json.dumps(
        {"type": "sleep_ack"}, sort_keys=True)

    # 4) the whole story is in the audit log
    with open(log, encoding="utf-8") as fh:
        lines = [json.loads(row) for row in fh.read().splitlines()]
    statuses = [row["status"] for row in lines]
    assert statuses == ["session_started", "wake_ignored_session_running",
                        "session_stopped"]


def test_power_telemetry_logged_and_sampled(mcu, link, tmp_path):
    log = str(tmp_path / "watcher.jsonl")
    sup = W.AgentSupervisor(link, lambda ev: None, log_path=log)

    mcu.emit_power(740.0, batt_pct=82)
    sup.handle(link.next_event(timeout=2.0))

    assert sup.power_samples[-1]["mw"] == 740.0
    assert sup.power_samples[-1]["batt_pct"] == 82
    with open(log, encoding="utf-8") as fh:
        line = json.loads(fh.read().splitlines()[-1])
    assert line["event"] == W.EVT_POWER
    assert line["status"] == "telemetry"
    assert line["mw"] == 740.0


def test_wake_with_popen_session(mcu, link, tmp_path):
    """The documented real-world shape: on_wake returns a Popen."""
    log = str(tmp_path / "watcher.jsonl")

    def on_wake(event):
        return subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(30)"])

    sup = W.AgentSupervisor(link, on_wake, log_path=log)
    mcu.emit_wake("rtc")
    sup.handle(link.next_event(timeout=2.0))
    assert sup.session is not None and sup.session.poll() is None

    mcu.emit_sleep()
    sup.handle(link.next_event(timeout=2.0))
    assert sup.session is None


def test_run_loop_counts_events(mcu, link, tmp_path):
    log = str(tmp_path / "watcher.jsonl")
    sup = W.AgentSupervisor(link, lambda ev: FakeSession(), log_path=log)
    mcu.emit_wake()
    mcu.emit_power(500.0)
    handled = sup.run(max_events=2, idle_timeout=2.0)
    assert handled == 2
    assert sup.session is not None
