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


def wait_for_exit(pid: int) -> None:
    """Block, without polling, until a process exits."""
    try:
        pidfd = os.pidfd_open(pid)
    except ProcessLookupError:
        return
    try:
        select.select([pidfd], [], [])
    finally:
        os.close(pidfd)


def main() -> None:
    """Keep the unit running exactly while a matching process is alive."""
    unit = os.environ["POWERD_UNIT"]
    interval = float(os.environ["POLL_INTERVAL"])
    running = None  # Unknown at startup, so the first scan always sets it.
    for pid in scan(os.environb[b"WATCH_ENTRY"]):
        wanted = pid is not None
        if wanted != running:
            verb = "start" if wanted else "stop"
            # Failures are reported by systemctl itself in the journal.
            subprocess.run(
                ["systemctl", "--no-ask-password", verb, unit], check=False
            )
            running = wanted
        if pid is None:
            time.sleep(interval)
        else:
            wait_for_exit(pid)


if __name__ == "__main__":
    main()
