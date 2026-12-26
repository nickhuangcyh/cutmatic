"""What an agent needs to follow the user: where they are in the Studio, what is there, and
finding a place by what is said or shown. Plain data for the command line and the MCP server."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import view as V
from editkit import mixing, ops
from editkit.jsonio import read_json, write_json
from editkit.paths import Workspace


def path(ws: Workspace):
    return ws.edit / "studio" / "context.json"


def save(ws: Workspace, frame: int, picked: dict | None) -> None:
    """The page says where the user is."""
    write_json(path(ws), {"frame": int(frame), "picked": picked,
                          "at": datetime.now(UTC).isoformat(timespec="seconds")})


def clock(t: float) -> str:
    m, s = divmod(max(t, 0.0), 60)
    return f"{int(m):02d}:{s:05.2f}"


def _clip(v: dict, c: dict) -> dict:
    gain = next((s["clip_gain_db"] for s in v["sounds"] if s["clip"] == c["id"]), None)
    out = {"id": c["id"], "track": c["track"], "scene": c["scene"], "from": clock(c["at"]), "to": clock(c["at"] + c["duration"]),
           "seconds": round(c["duration"], 2), "media": c["label"], "source_in": c["in"], "source_out": c["out"],
           "sound": c["role"], "gain_db": gain, "said": c["text"], "shows": c["summary"], "why": c["reason"]}
    return {k: x for k, x in out.items() if x not in (None, "")}


def _cue(c: dict) -> dict:
    return {"id": c["id"], "from": clock(c["start"]), "to": clock(c["end"]), "text": c["text"]}


def _music(m: dict) -> dict:
    return {"block": m["block"], "track": m["title"], "from": clock(m["at"]), "to": clock(m["at"] + m["length"]),
            "gain_db": m["gain_db"]}


def _during(items: list[dict], t: float, start: str, end) -> list[dict]:
    return [x for x in items if x[start] <= t < end(x)]


def at(v: dict, t: float) -> dict:
    """Everything on the timeline at output second `t`."""
    clip_end = lambda c: c["at"] + c["duration"]  # noqa: E731
    return {"time": clock(t), "scene": next((f"{s['id']} {s['title']}" for s in v["scenes"] if s["start"] <= t < s["end"]), None),
            "clips": [_clip(v, c) for c in _during(v["clips"], t, "at", clip_end)],
            "captions": [_cue(c) for c in _during(v["cues"], t, "start", lambda c: c["end"])],
            "cards": [{"id": c["id"], "title": c["title"], "subtitle": c["subtitle"]} for c in _during(v["cards"], t, "at", clip_end)],
            "music": [_music(m) for m in _during(v["music"], t, "at", lambda m: m["at"] + m["length"])]}


def get(ws: Workspace) -> dict:
    v = V.build(ws)
    here = read_json(path(ws)) if path(ws).exists() else None
    done, undone = ops.stacks(ops.log(ws))
    out = {"video": v["name"], "length": clock(v["duration"]), "revision": v["revision"], "locked": v["lock"],
           "levels_db_below_voice": {mixing.SETTING[k]: x for k, x in v["mix"].items()}, "warnings": v["warnings"],
           "last_steps": [ops.summary(e) for e in done[-5:]], "can_undo": bool(done), "can_redo": bool(undone)}
    if here:
        picked = here.get("picked") or {}
        out["user"] = {"seen_at": here["at"], "playhead": at(v, here["frame"] / v["fps"])}
        if picked.get("kind") == "clip":
            out["user"]["selected"] = next((_clip(v, c) for c in v["clips"] if c["id"] == picked["id"]), None)
        elif picked.get("kind") == "music":
            out["user"]["selected"] = next((_music(m) for m in v["music"] if m["block"] == picked["id"]), None)
    return out


def seconds(text: str) -> float | None:
    """'2:14', '02:14.5', '1:02:14' as seconds; None if it is not a time."""
    parts = text.strip().split(":")
    if len(parts) not in (2, 3):
        return None
    try:
        out = 0.0
        for p in parts:
            out = out * 60 + float(p)
        return out
    except ValueError:
        return None


def find(ws: Workspace, text: str, limit: int = 20) -> dict:
    """Places by time ('2:14'), by id (c012, k0034, S03, M2) or by words said, shown, captioned or on a card."""
    v = V.build(ws)
    if (t := seconds(text)) is not None:
        return at(v, t)
    q = "".join(text.lower().split())
    has = lambda *xs: any(q in "".join(str(x or "").lower().split()) for x in xs)  # noqa: E731
    if not q:
        return {}
    got = {"scenes": [{"id": s["id"], "title": s["title"], "from": clock(s["start"]), "to": clock(s["end"])}
                      for s in v["scenes"] if has(s["title"]) or q == s["id"].lower()],
           "clips": [_clip(v, c) for c in v["clips"] if q == c["id"].lower() or has(c["text"], c["summary"], c["reason"], c["label"])],
           "captions": [_cue(c) for c in v["cues"] if q == c["id"] or has(c["text"])],
           "cards": [{"id": c["id"], "title": c["title"], "subtitle": c["subtitle"], "from": clock(c["at"])}
                     for c in v["cards"] if q == c["id"].lower() or has(c["title"], c["subtitle"])],
           "music": [_music(m) for m in v["music"] if q == m["block"].lower() or has(m["title"])]}
    out = {k: x[:limit] for k, x in got.items() if x}
    more = {k: len(x) - limit for k, x in got.items() if len(x) > limit}
    return {**out, **({"not_shown": more} if more else {})}


def show(data) -> str:
    return json.dumps(data, ensure_ascii=False, indent=1)
