"""One writer at a time on a project's files, across programs: the Studio page, an agent's
commands and the other skills all change `.edit/timeline.json`.

    with editing(ws):
        tl = read_json(ws.timeline); …; write_json(ws.timeline, tl)

Hold it only around read → change → write, never while something long runs.
"""

from __future__ import annotations

import contextlib
import os
import time

from .paths import Workspace

WAIT = 20.0        # s before giving up


class Busy(RuntimeError):
    pass


def _try(fd: int) -> bool:
    try:
        if os.name == "nt":  # pragma: no cover - Windows
            import msvcrt
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


@contextlib.contextmanager
def editing(ws: Workspace, wait: float = WAIT, name: str = ".lock"):
    """`name`: another lock than the one on the project's files, for work that takes longer."""
    (ws.edit / name).parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(ws.edit / name, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        end = time.monotonic() + wait
        while not _try(fd):
            if time.monotonic() > end:
                raise Busy("another program is changing this project; try again in a moment")
            time.sleep(0.02)
        yield
    finally:
        os.close(fd)                 # closing gives the lock back
