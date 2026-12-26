"""Fits the music to the cut again after an edit made a block longer or shorter.

The blocks move with their scenes at once (editkit.cutting); their files are fitted a moment later, by
music-library, when the user has stopped cutting. Without that skill, the linked library or the music
plan nothing happens here: the music plays as long as its file goes, and audio-master asks for the fit.
"""

from __future__ import annotations

import asyncio
import contextlib
import shutil
from pathlib import Path

import exporting
from editkit import lock
from editkit.filelock import Busy, editing
from editkit.jsonio import read_json
from editkit.paths import Workspace

LIBRARY = Path(__file__).resolve().parent.parent.parent / "music-library" / "scripts" / "library.py"
QUIET = 2.0                  # s without another change before fitting starts


def loose(ws: Workspace) -> list | None:
    """What does not fit (to tell one state from the next), or None when all does or it cannot be fitted here."""
    if not (LIBRARY.is_file() and shutil.which("uv") and ws.music_plan.exists() and ws.project.exists()):
        return None
    tl = read_json(ws.timeline)
    blocks = tl.get("music") or []
    if not any(m.get("fitted") is not None or not (ws.root / m["track"]).exists() for m in blocks):
        return None
    if not lock.is_locked(tl, "captions") or not (read_json(ws.project).get("music") or {}).get("library"):
        return None
    return [tl.get("revision"), *([m["at"], m.get("out"), m.get("fitted")] for m in blocks)]


def held(ws: Workspace) -> bool:
    """An export is reading the music files; they must stay as they are."""
    try:
        with editing(ws, 0, exporting.MUSIC):
            return False
    except Busy:
        return True


async def fit(ws: Workspace) -> str | None:
    """Run music-library's `place`. Returns what went wrong, or None."""
    with editing(ws, 0, exporting.MUSIC):
        return await _place(ws)


async def _place(ws: Workspace) -> str | None:
    p = await asyncio.create_subprocess_exec("uv", "run", "-q", str(LIBRARY), "place", cwd=ws.root, stdin=asyncio.subprocess.DEVNULL,
                                             stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
    try:
        out, _ = await p.communicate()
    except asyncio.CancelledError:
        with contextlib.suppress(ProcessLookupError):
            p.terminate()
        raise
    lines = out.decode(errors="replace").strip().splitlines()
    return None if p.returncode == 0 else (lines[-1].strip() if lines else "music-library place failed")
