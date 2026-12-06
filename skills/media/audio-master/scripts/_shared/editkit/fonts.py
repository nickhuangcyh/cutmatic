"""Find a font that can draw Chinese/Japanese text (burn-ins, captions)."""

from __future__ import annotations

import os
import subprocess
from functools import cache
from pathlib import Path

# Checked in order; the first that exists wins. $EDITKIT_FONT overrides.
CANDIDATES = [
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/google-noto-cjk/NotoSansCJK-Regular.ttc",
    "C:/Windows/Fonts/msjh.ttc",
    "C:/Windows/Fonts/msyh.ttc",
]
LATIN = ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/System/Library/Fonts/Helvetica.ttc",
         "C:/Windows/Fonts/arial.ttf"]


@cache
def cjk_font() -> str | None:
    env = os.environ.get("EDITKIT_FONT")
    if env and Path(env).is_file():
        return env
    for p in CANDIDATES:
        if Path(p).is_file():
            return p
    try:  # fontconfig, if present
        out = subprocess.run(["fc-match", "-f", "%{file}", ":lang=zh-tw"], capture_output=True, text=True, timeout=5)
        if out.returncode == 0 and out.stdout and Path(out.stdout).is_file():
            return out.stdout
    except (OSError, subprocess.SubprocessError):
        pass
    return None


@cache
def any_font() -> str | None:
    """A CJK font if there is one, else any Latin font (ASCII-only text)."""
    return cjk_font() or next((p for p in LATIN if Path(p).is_file()), None)
