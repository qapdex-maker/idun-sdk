"""L0 watcher link — the RP2350 co-processor protocol, host side.

Flipper One's architecture (docs.flipper.net/one): a low-power MCU
(RP2350B) stays alive while the Linux SoC sleeps — it owns the buttons,
the power subsystem and the boot parameters. For IDUN ONE that MCU is
the agent's night nurse: it *wakes* the big core on events (button,
microphone, RTC), tells it to go back to sleep, and streams power
telemetry so the agent can price its own actions in milliwatts.

This module is the **host side** of that link, plus ``FakeMCU`` — a
PTY-backed stub of the RP2350 so the whole wake → agent → sleep loop
can be built and tested on x86 before any hardware exists (same
discipline as the emulated Debian/ARM64 userspace stand-in; see the
IDUN ONE emulation report). On the real device the MCU firmware speaks
the same lines over /dev/ttyACM0 or a UART; nothing here changes.

Wire format: one JSON object per line, UTF-8, ``\\n``-terminated.

MCU → host::

    {"type": "wake",    "source": "button" | "mic" | "rtc"}
    {"type": "sleep"}
    {"type": "power",   "mw": 740.0, "batt_pct": 82}
    {"type": "ping"}                        # heartbeat; host answers

host → MCU::

    {"type": "pong"}                        # automatic, on every ping
    {"type": "sleep_ack"}                   # supervisor confirms sleep

Design rules:
  * stdlib only, Python 3.9+, no threads in the host API (select-based)
  * the session object only needs a ``terminate()`` method, so
    ``subprocess.Popen`` qualifies — the wake handler can literally be
    "start the agent process", which is the HER-6 acceptance criterion
  * every event lands in the JSONL audit (~/.idun/.watcher.jsonl, 0600)
    via the shared guardrails appender — no secrets, only event fields
"""
from __future__ import annotations

import argparse
import json
import os
import select
import sys
import time
from dataclasses import dataclass
from typing import Any, Callable

from .guardrails import append_audit_log

EVT_WAKE = "wake"
EVT_SLEEP = "sleep"
EVT_POWER = "power"
EVT_PING = "ping"

MSG_PONG = "pong"
MSG_SLEEP_ACK = "sleep_ack"

_KNOWN_EVENTS = (EVT_WAKE, EVT_SLEEP, EVT_POWER, EVT_PING)


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()) + "Z"


@dataclass
class WatcherEvent:
    """One decoded MCU event (unknown types never reach the caller)."""

    type: str
    source: str = ""
    mw: float | None = None
    batt_pct: float | None = None
    ts: str = ""


def decode_line(line: str) -> WatcherEvent | None:
    """Decode one wire line; ``None`` for non-events (pong, junk, echo)."""
    try:
        obj = json.loads(line)
    except ValueError:
        return None
    if not isinstance(obj, dict) or obj.get("type") not in _KNOWN_EVENTS:
        return None  # our own pong/echo comes back on raw PTYs — ignore
    return WatcherEvent(
        type=obj["type"],
        source=str(obj.get("source", "")),
        mw=_num(obj.get("mw")),
        batt_pct=_num(obj.get("batt_pct")),
        ts=str(obj.get("ts", "")) or _now(),
    )


def _num(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _encode(obj: dict) -> str:
    return json.dumps(obj, sort_keys=True) + "\n"


def default_log_path() -> str:
    """Default watcher audit: ``~/.idun/.watcher.jsonl`` (0600, no secrets)."""
    env = os.environ.get("IDUN_WATCHER_LOG")
    if env:
        return env
    return os.path.join(os.path.expanduser("~"), ".idun", ".watcher.jsonl")


# ---------------------------------------------------------------- fake MCU

class FakeMCU:
    """PTY-backed RP2350 stub — a ``/dev/pts/N`` that behaves like the MCU.

    The slave fd is configured and closed immediately, so exactly one
    reader (the host under test) holds the device — like a real serial
    port. ECHO is switched off where termios exists; the link ignores
    echoed junk anyway (defence in depth, see decode_line).
    """

    def __init__(self) -> None:
        if not hasattr(os, "openpty"):  # pragma: no cover - POSIX only
            raise OSError("FakeMCU needs a POSIX pty (os.openpty)")
        master, slave = os.openpty()
        try:
            import termios
            attrs = termios.tcgetattr(slave)
            attrs[3] &= ~termios.ECHO  # lflag: no echo of host writes
            termios.tcsetattr(slave, termios.TCSANOW, attrs)
        except Exception:  # noqa: BLE001,S110  # raw fallback tolerated
            pass  # raw fallback: link tolerates echoed lines anyway
        self.device = os.ttyname(slave)
        os.close(slave)  # only the host under test holds the slave end
        self._master = master

    # -- MCU side of the wire -------------------------------------------
    def _emit(self, obj: dict) -> None:
        os.write(self._master, _encode(obj).encode("utf-8"))

    def emit_wake(self, source: str = "button") -> None:
        self._emit({"type": EVT_WAKE, "source": source, "ts": _now()})

    def emit_sleep(self) -> None:
        self._emit({"type": EVT_SLEEP, "ts": _now()})

    def emit_power(self, mw: float, batt_pct: float | None = None) -> None:
        obj: dict = {"type": EVT_POWER, "mw": mw, "ts": _now()}
        if batt_pct is not None:
            obj["batt_pct"] = batt_pct
        self._emit(obj)

    def emit_ping(self) -> None:
        self._emit({"type": EVT_PING, "ts": _now()})

    def recv_line(self, timeout: float = 1.0) -> str | None:
        """Read one line the host sent (its pong/sleep_ack)."""
        deadline = time.time() + timeout
        buf = getattr(self, "_recv_buf", b"")
        while b"\n" not in buf:
            remaining = deadline - time.time()
            if remaining <= 0:
                self._recv_buf = buf
                return None
            ready, _, _ = select.select([self._master], [], [], remaining)
            if not ready:
                continue
            buf += os.read(self._master, 4096)
        line, _, rest = buf.partition(b"\n")
        self._recv_buf = rest
        return line.decode("utf-8", "replace").strip()

    def close(self) -> None:
        try:
            os.close(self._master)
        except OSError:
            pass


# ---------------------------------------------------------------- host link

class WatcherLink:
    """Host side of the MCU serial line (device, PTY path, or FakeMCU)."""

    def __init__(self, device: str | None = None) -> None:
        self.device = device or os.environ.get("IDUN_WATCHER_DEVICE", "") \
            or "/dev/ttyACM0"
        self._r: Any = None
        self._w: Any = None

    def open(self) -> WatcherLink:
        # Two handles on one tty: "r+" on a non-seekable device raises
        # io.UnsupportedOperation (TextIOWrapper needs seek for mixed
        # read/write). Real serial ports behave the same, so this is
        # not a PTY workaround — it is the correct shape.
        self._r = open(self.device, "r", encoding="utf-8", newline="\n")  # noqa: SIM115  # paired open with cleanup
        try:
            self._w = open(self.device, "w", encoding="utf-8", newline="\n")  # noqa: SIM115  # paired open with cleanup
        except OSError:
            self._r.close()
            raise
        return self

    def close(self) -> None:
        for handle in (self._r, self._w):
            if handle is not None:
                try:
                    handle.close()
                finally:
                    pass
        self._r = None
        self._w = None

    def __enter__(self) -> WatcherLink:  # noqa: PYI034  # runtime returns self; Self needs typing_extensions on 3.9
        return self.open()

    def __exit__(self, *exc) -> None:
        self.close()

    def send(self, obj: dict) -> None:
        """Write one message to the MCU (pong, sleep_ack)."""
        if self._w is None:
            raise OSError("watcher link not open")
        self._w.write(_encode(obj))
        self._w.flush()

    def next_event(self, timeout: float | None = None) -> WatcherEvent | None:
        """Block (up to ``timeout`` s) for the next MCU event.

        Pings are answered automatically and never surface; unknown or
        echoed lines are skipped. Returns ``None`` on timeout.
        """
        if self._r is None:
            raise OSError("watcher link not open")
        deadline = None if timeout is None else time.time() + timeout
        while True:
            if deadline is None:
                line = self._r.readline()
            else:
                remaining = deadline - time.time()
                if remaining <= 0:
                    return None
                ready, _, _ = select.select(
                    [self._r], [], [], remaining)
                if not ready:
                    return None
                line = self._r.readline()
                if not line:
                    return None  # MCU went away (EOF on the device)
            if not line:
                return None
            event = decode_line(line)
            if event is None:
                continue  # pong echo / junk — keep waiting
            if event.type == EVT_PING:
                self.send({"type": MSG_PONG})
                continue
            return event


# -------------------------------------------------------------- supervisor

class AgentSupervisor:
    """Wake → session → sleep loop, driven by MCU events.

    ``on_wake`` receives the :class:`WatcherEvent` and returns a *session*
    object whose only contract is ``terminate()`` — a ``subprocess.Popen``
    qualifies, so "Wake-Event startet Agent-Prozess" is literally
    ``Popen([...])``. A second wake while a session runs is logged and
    ignored (the MCU may bounce). ``sleep`` terminates the session
    cleanly and the supervisor is ready for the next wake.
    """

    def __init__(
        self,
        link: WatcherLink,
        on_wake: Callable[[WatcherEvent], Any],
        log_path: str | None = None,
    ) -> None:
        self.link = link
        self.on_wake = on_wake
        self.log_path = log_path if log_path is not None else default_log_path()
        self.session: Any = None
        self.power_samples: list = []

    def _log(self, **record: Any) -> None:
        rec = {"ts": _now()}
        rec.update(record)
        append_audit_log(self.log_path, rec)

    def handle(self, event: WatcherEvent) -> None:
        if event.type == EVT_WAKE:
            if self.session is not None:
                self._log(event=EVT_WAKE, source=event.source,
                          status="wake_ignored_session_running")
                return
            self.session = self.on_wake(event)
            self._log(event=EVT_WAKE, source=event.source,
                      status="session_started")
        elif event.type == EVT_SLEEP:
            had_session = self.session is not None
            if had_session:
                self.session.terminate()
                self.session = None
            self._log(event=EVT_SLEEP,
                      status="session_stopped" if had_session
                      else "sleep_no_session")
            self.link.send({"type": MSG_SLEEP_ACK})
        elif event.type == EVT_POWER:
            sample = {"mw": event.mw, "batt_pct": event.batt_pct, "ts": event.ts}
            self.power_samples.append(sample)
            self._log(event=EVT_POWER, status="telemetry",
                      mw=event.mw, batt_pct=event.batt_pct)

    def run(
        self,
        max_events: int | None = None,
        idle_timeout: float | None = None,
    ) -> int:
        """Event loop; returns the number of handled events (for tests/CLI)."""
        handled = 0
        while max_events is None or handled < max_events:
            event = self.link.next_event(idle_timeout)
            if event is None:
                break
            self.handle(event)
            handled += 1
        return handled


# --------------------------------------------------------------------- CLI

def main(argv: list | None = None) -> int:
    """``python -m idun.watcher`` — watch the MCU line and print events.

    On wake this prints the event and returns a no-op session; wire a
    real ``Popen`` here once the agent command exists on the device.
    """
    parser = argparse.ArgumentParser(
        prog="python -m idun.watcher",
        description="IDUN ONE L0 watcher link (RP2350 protocol host side)")
    parser.add_argument("--device", default=None,
                        help="serial device (default: $IDUN_WATCHER_DEVICE"
                             " or /dev/ttyACM0)")
    parser.add_argument("--log", default=None,
                        help="watcher audit JSONL (default: ~/.idun/.watcher.jsonl)")
    parser.add_argument("--max-events", type=int, default=None,
                        help="exit after N handled events (default: run forever)")
    parser.add_argument("--idle-timeout", type=float, default=None,
                        help="exit after N s without events")
    args = parser.parse_args(argv)

    def _print_session(event: WatcherEvent) -> Any:
        print(f"[wake] source={event.source} — no-op session (wire Popen here)",
              file=sys.stderr)
        return None

    with WatcherLink(args.device) as link:
        supervisor = AgentSupervisor(link, _print_session, log_path=args.log)
        handled = supervisor.run(max_events=args.max_events,
                                 idle_timeout=args.idle_timeout)
    print(f"[watcher] handled {handled} events", file=sys.stderr)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
