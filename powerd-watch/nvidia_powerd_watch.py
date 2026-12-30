#!/usr/bin/env python3
"""Run nvidia-powerd only while some process asks for it in its environment."""

import os
import select
import subprocess
import time
from collections.abc import Iterator


def has_entry(pid: str, entry: bytes) -> bool:
    """Tell whether a process was started with an environment entry."""
    try:
        with open(f"/proc/{pid}/environ", "rb") as environ:
            return entry in environ.read().split(b"\0")
    except OSError:  # Already gone, or owned by another user.
        return False


def scan(entry: bytes) -> Iterator[int | None]:
    """Yield, once per scan, the PID of a matching process or None.

    Only processes not seen before are read, and twice, in consecutive scans:
    a new one may be caught between fork() and exec(), before it has its final
    environment. Those left unread when a match is found stay pending.
    """
    fresh: set[str] = set()
    settled: set[str] = set()
    while True:
        alive = {name for name in os.listdir("/proc") if name.isdigit()}
        fresh &= alive
        settled &= alive
        match = None
        for pid in alive - settled:
            if has_entry(pid, entry):
                match = int(pid)
                break
            if pid in fresh:
                fresh.remove(pid)
                settled.add(pid)
            else:
                fresh.add(pid)
        yield match


def wait_for_exit(pid: int, timeout: float | None) -> None:
    """Block, without polling, until a process exits or the timeout expires."""
    try:
        pidfd = os.pidfd_open(pid)
    except ProcessLookupError:
        return
    try:
        select.select([pidfd], [], [], timeout)
    finally:
        os.close(pidfd)


def systemctl(verb: str, unit: str) -> bool:
    """Run a systemctl verb on a unit and tell whether it succeeded.

    Failures are reported by systemctl itself in the journal.
    """
    command = ["systemctl", "--no-ask-password", verb, unit]
    return subprocess.run(command, check=False).returncode == 0


def main() -> None:
    """Keep the unit running while a matching process is alive.

    The unit is stopped only after a delay without matches: launching a game
    can spawn several short-lived processes, and systemd refuses to start a
    unit that is restarted too often.
    """
    unit = os.environ["POWERD_UNIT"]
    interval = float(os.environ["POLL_INTERVAL"])
    stop_delay = float(os.environ["STOP_DELAY"])
    running = None  # Unknown at startup, so the first scan always sets it.
    last_seen = float("-inf")
    for pid in scan(os.environb[b"WATCH_ENTRY"]):
        if pid is not None:
            running = running or systemctl("start", unit)
            # If it could not start, wake up to try again.
            wait_for_exit(pid, None if running else interval)
            last_seen = time.monotonic()
            continue
        if running is not False and time.monotonic() - last_seen >= stop_delay:
            systemctl("stop", unit)
            running = False
        time.sleep(interval)


if __name__ == "__main__":
    main()
