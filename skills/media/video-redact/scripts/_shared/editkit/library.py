"""The footage as a list of shots to pick from: what each shows, what is said in it, its best part.
Built from what the perception skills wrote; generated clips (route maps, title cards) are in it too."""

from __future__ import annotations

import json
from pathlib import Path

from . import assets
from .jsonio import read_json
from .paths import Workspace, short_id


class NoShot(LookupError):
    pass


def _part(ws: Workspace, mid: str, name: str) -> dict:
    p: Path = ws.analysis(mid) / f"{name}.json"
    try:
        return read_json(p) if p.exists() else {}
    except (OSError, json.JSONDecodeError):
        return {}


def names(media: dict[str, dict]) -> dict[str, str]:
    """Media id -> the short name people see, or the full id where two clips share one."""
    count: dict[str, int] = {}
    for m in media:
        count[short_id(m)] = count.get(short_id(m), 0) + 1
    return {m: short_id(m) if count[short_id(m)] == 1 else m for m in media}


def shots_of(ws: Workspace, mid: str, entry: dict, label: str) -> list[dict]:
    """The shots of one clip: {shot, media, label, start, end, best, shows, tags, said, usable, sound, made}."""
    length = float(entry.get("duration") or 0.0)
    found = _part(ws, mid, "scenes").get("shots") or [{"id": f"{mid}:s001", "start": 0.0, "end": length}]
    quality = {q["shot"]: q for q in _part(ws, mid, "quality").get("shots", [])}
    seen = {d["shot"]: d for d in _part(ws, mid, "describe").get("shots", [])}
    said = [(x.get("start", x["words"][0]["start"] if x.get("words") else 0.0), x.get("text") or "".join(w["text"] for w in x.get("words", [])))
            for x in _part(ws, mid, "transcript").get("segments", [])]
    out = []
    for s in found:
        q, d = quality.get(s["id"], {}), seen.get(s["id"], {})
        a, b = float(s["start"]), min(float(s["end"]), length or float(s["end"]))
        best = [min(max(float(x), a), b) for x in q.get("best_range") or (a, b)]
        out.append({"shot": s["id"], "media": mid, "label": f"{label}:{s['id'].rpartition(':')[2]}", "start": round(a, 3), "end": round(b, 3),
                    "best": [round(x, 3) for x in best], "shows": d.get("summary") or entry.get("title", ""), "tags": d.get("tags", []),
                    "said": "".join(text for t, text in said if a <= t < b).strip(),
                    "usable": bool(q.get("usable", True)), "sound": bool(entry.get("audio")), "made": bool(entry.get("generator"))})
    return out


def shots(ws: Workspace) -> list[dict]:
    """Every shot of the project in filming order, generated clips last."""
    media = assets.load_media(ws)
    label = names(media)
    order = sorted(media, key=lambda m: (bool(media[m].get("generator")), media[m].get("creation_time") or "", m))
    return [s for m in order if media[m].get("kind") != "audio" for s in shots_of(ws, m, media[m], label[m])]


def find(ws: Workspace, media: dict[str, dict], ref: str) -> dict:
    """A shot by its id (DJI_0655:s001, short or full), or by a media id: its first shot, reaching to the clip's end."""
    mid, _, part = ref.rpartition(":") if ref not in media else (ref, "", "")
    if not mid:
        mid, part = ref, ""
    label = names(media)
    full = mid if mid in media else next((m for m, s in label.items() if s == mid), None)
    if full is None:
        raise NoShot(f"no footage {mid}")
    got = shots_of(ws, full, media[full], label[full])
    if not part:
        return {**got[0], "end": round(float(media[full].get("duration") or got[-1]["end"]), 3)}
    hit = next((s for s in got if s["shot"].rpartition(":")[2] == part), None)
    if hit is None:
        raise NoShot(f"{mid} has no shot {part} (it has {', '.join(s['shot'].rpartition(':')[2] for s in got)})")
    return hit
