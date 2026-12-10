"""Fingerprint of what an export to other editors is made from (video-export-otio).

vlog-director's status compares it with `.edit/export/export.json` to tell a stale export.
"""

from __future__ import annotations

import hashlib
import json

from .paths import Workspace

PARTS = ("settings", "scenes", "clips", "music", "overlays", "markers")


def export_key(ws: Workspace, timeline: dict) -> str:
    """Changes when the cut, the music, the cards, the mix or the captions change."""
    parts: list = [{k: timeline.get(k) for k in PARTS}]
    mix = ws.edit / "audio" / "mix.json"
    parts.append(json.loads(mix.read_text(encoding="utf-8")).get("made_at") if mix.exists() else None)
    srt = ws.captions_dir / "captions.srt"
    parts.append(hashlib.sha1(srt.read_bytes()).hexdigest() if srt.exists() else None)
    return hashlib.sha1(json.dumps(parts, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:16]
