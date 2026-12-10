"""Fingerprints that tell when what goes out with a video is out of date.

youtube-metadata stores `metadata_key` with the description it composed; vlog-director's
status compares it with the current one, so a re-cut (chapter times move) or a music swap
(the credits change) shows the metadata as stale.
"""

from __future__ import annotations

import copy
import hashlib
import json

from . import timemap
from .paths import Workspace


def sha(data) -> str:
    raw = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False, sort_keys=True).encode()
    return hashlib.sha256(raw).hexdigest()[:16]


def metadata_key(ws: Workspace, timeline: dict) -> str:
    """What the description is made from: the cut (scene times) and the music credits."""
    tl = timemap.normalize(copy.deepcopy(timeline))
    spans = {k: [round(a, 2), round(b, 2)] for k, (a, b) in timemap.scene_spans(tl).items()}
    credits = ws.music_dir / "credits.txt"
    return sha({"revision": tl.get("revision"), "scenes": spans,
                "credits": credits.read_text(encoding="utf-8") if credits.exists() else ""})
