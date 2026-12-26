"""On-screen cards on the timeline (timeline.overlays, written by video-motion-graphics).

A card is a rendered video with alpha (`file`) laid over the picture from `at` for
`duration` seconds. video-render draws them into the preview and final; video-qc and
vlog-director's status use the fingerprints here to tell a stale render or stale cards.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .paths import Workspace


def overlays_key(timeline: dict) -> str:
    """Fingerprint of the cards on the timeline: a render made with another key is stale."""
    cards = [{k: o.get(k) for k in ("id", "template", "params", "at", "duration", "file")}
             for o in timeline.get("overlays") or []]
    return hashlib.sha1(json.dumps(cards, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def plan_key(plan: dict) -> str:
    """Fingerprint of what the cards show and when (the reasons are left out)."""
    cards = [{k: v for k, v in c.items() if k != "why"} for c in plan.get("cards", [])]
    return hashlib.sha1(json.dumps([plan.get("gpx"), cards], sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def stale_reason(ws: Workspace, timeline: dict) -> str | None:
    """Why the cards on the timeline don't match .edit/plan/graphics.json, or None when they do
    (or there is no plan: no cards wanted)."""
    if not ws.graphics_plan.exists():
        bare = [str(o.get("id")) for o in timeline.get("overlays") or [] if not o.get("file")]
        return (f"cards on the timeline have no rendered file and no plan ({', '.join(bare[:3])}): they would be missing "
                "from the video; write .edit/plan/graphics.json and run graphics.py render") if bare else None
    plan = json.loads(ws.graphics_plan.read_text(encoding="utf-8"))
    placement = ws.graphics_dir / "placement.json"
    if not placement.exists():
        return ("the cards in .edit/plan/graphics.json are not rendered yet: run video-motion-graphics "
                "(graphics.py render)")
    done = json.loads(placement.read_text(encoding="utf-8"))
    if done.get("plan_key") != plan_key(plan):
        return ".edit/plan/graphics.json changed after the cards were rendered: run graphics.py render again"
    if done.get("overlays_key") != overlays_key(timeline):
        return ("the cards are not on the timeline any more (the edit was rebuilt): "
                "run graphics.py render again")
    missing = [o["file"] for o in timeline.get("overlays") or [] if o.get("file") and not (ws.root / o["file"]).exists()]
    if missing:
        return f"card files are missing ({', '.join(missing[:3])}): run graphics.py render again"
    return None


def span_cards(overlays: list[dict], f0: int, frames: int, fps: float) -> list[tuple[str, int]]:
    """Cards showing during output frames [f0, f0 + frames): (file, first frame of the card
    relative to f0 — negative when it began in an earlier span). Frames, not seconds, so a
    card lands on the same frame however the output is split."""
    out = []
    for o in overlays:
        if not o.get("file"):
            continue
        s, n = round(o["at"] * fps), round(o["duration"] * fps)
        if s < f0 + frames and s + n > f0:
            out.append((o["file"], s - f0))
    return out


def card_files(ws: Workspace, timeline: dict) -> list[Path]:
    return [ws.root / o["file"] for o in timeline.get("overlays") or [] if o.get("file")]
