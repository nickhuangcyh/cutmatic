"""Find ffmpeg/ffprobe and check which filters the build actually has.

Homebrew's plain `ffmpeg` formula was slimmed down in 2026 and ships without
libass (`subtitles`, `ass`), freetype (`drawtext`) and zimg (`zscale`). The
`ffmpeg-full` formula has them but is keg-only, so it is not on PATH. We prefer
it automatically when present.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from functools import cache
from pathlib import Path

_KEG_DIRS = [
    "/opt/homebrew/opt/ffmpeg-full/bin",  # Apple Silicon Homebrew
    "/usr/local/opt/ffmpeg-full/bin",     # Intel Homebrew
    "/home/linuxbrew/.linuxbrew/opt/ffmpeg-full/bin",
]

INSTALL_HINT = {
    "darwin": "brew install ffmpeg-full   (keg-only; editkit finds it automatically)",
    "linux": "install a full ffmpeg build (e.g. apt install ffmpeg, or a static build from johnvansickle.com)",
    "win32": "winget install Gyan.FFmpeg   (the 'full' build)",
}


@cache
def find(tool: str = "ffmpeg") -> str | None:
    """Path to `ffmpeg` or `ffprobe`. $EDITKIT_FFMPEG_DIR wins, then ffmpeg-full, then PATH."""
    env_dir = os.environ.get("EDITKIT_FFMPEG_DIR")
    dirs = ([env_dir] if env_dir else []) + _KEG_DIRS
    for d in dirs:
        p = Path(d) / tool
        if p.is_file() and os.access(p, os.X_OK):
            return str(p)
    return shutil.which(tool)


def require(tool: str = "ffmpeg") -> str:
    path = find(tool)
    if not path:
        import sys
        raise RuntimeError(f"{tool} not found. Install: {INSTALL_HINT.get(sys.platform, 'install ffmpeg')}")
    return path


@cache
def filters() -> frozenset[str]:
    exe = find("ffmpeg")
    if not exe:
        return frozenset()
    out = subprocess.run([exe, "-hide_banner", "-filters"], capture_output=True, text=True).stdout
    names = set()
    for line in out.splitlines():
        parts = line.split()
        # lines look like: " TS lut3d   V->V   Adjust colors..."
        if len(parts) >= 3 and "->" in parts[2]:
            names.add(parts[1])
    return frozenset(names)


def missing_filters(required: list[str]) -> list[str]:
    have = filters()
    return [f for f in required if f not in have]


def run(args: list[str], *, quiet: bool = True, check: bool = True) -> subprocess.CompletedProcess:
    """Run ffmpeg with sane defaults (`-hide_banner -nostdin -y`)."""
    cmd = [require("ffmpeg"), "-hide_banner", "-nostdin", "-y"]
    if quiet:
        cmd += ["-loglevel", "error"]
    cmd += args
    return subprocess.run(cmd, capture_output=True, text=True, check=check)
