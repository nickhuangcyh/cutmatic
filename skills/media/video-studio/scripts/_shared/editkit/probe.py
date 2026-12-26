"""Thin ffprobe wrapper returning plain dicts."""

from __future__ import annotations

import json
import subprocess
from fractions import Fraction

from . import ffmpeg


def ffprobe(path: str) -> dict:
    exe = ffmpeg.require("ffprobe")
    out = subprocess.run(
        [exe, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path],
        capture_output=True, text=True, check=True,
    ).stdout
    return json.loads(out)


def rate(s: str | None) -> float | None:
    """'30000/1001' -> 29.97; '0/0' or None -> None."""
    if not s or s in ("0/0", "N/A"):
        return None
    try:
        v = float(Fraction(s))
    except (ValueError, ZeroDivisionError):
        return None
    return v or None


def first_stream(info: dict, kind: str) -> dict | None:
    return next((s for s in info.get("streams", []) if s.get("codec_type") == kind), None)


def duration(path: str) -> float:
    info = ffprobe(path)
    return float(info.get("format", {}).get("duration") or 0.0)
