"""Planning the cards (pure): check .edit/plan/graphics.json against the timeline and fill
{ele} / {km} from a GPX. No rendering here — graphics.py does that."""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from pathlib import Path

from editkit import gpx, timemap

TEMPLATES = Path(__file__).resolve().parent.parent / "assets" / "templates"
FIELD = re.compile(r"\{(\w+)\}")
NUMBERS = {"ele", "km"}
OFF_TRACK = 200.0        # m; a waypoint further from the track gets a distance warning
CUT_MARGIN = 0.5         # s; a card must start at least this long before its scene ends


def templates() -> dict[str, dict]:
    out = {}
    for d in sorted(TEMPLATES.iterdir()):
        meta = d / "template.json"
        if meta.exists():
            out[d.name] = {**json.loads(meta.read_text(encoding="utf-8")), "dir": d}
    return out


def plan_cards(plan: dict, tl: dict, tmpls: dict[str, dict]) -> tuple[list[dict], list[str], list[str]]:
    """Cards with output times: (cards sorted by start, errors, warnings). Expects a normalized timeline."""
    spans = timemap.scene_spans(tl)
    total = tl["settings"]["duration"]
    cards, errors, warnings, seen = [], [], [], set()
    for c in plan.get("cards", []):
        cid = c["id"]
        if cid in seen:
            errors.append(f"{cid}: two cards with this id")
            continue
        seen.add(cid)
        name = c.get("template", "place")
        t = tmpls.get(name)
        if t is None:
            errors.append(f"{cid}: no template '{name}' (have: {', '.join(tmpls)})")
            continue
        if c["scene"] not in spans:
            errors.append(f"{cid}: scene {c['scene']} is not on the timeline")
            continue
        a, b = spans[c["scene"]]
        dur = float(c.get("duration") or t["duration"])
        start = a + float(c["at"])
        if start > b - CUT_MARGIN:
            errors.append(f"{cid}: at {c['at']:g} s is past the end of {c['scene']} ({b - a:.1f} s long)")
            continue
        if start + dur > total + 1e-6:
            errors.append(f"{cid}: runs past the end of the video")
            continue
        if not (t["min_duration"] <= dur <= t["max_duration"]):
            warnings.append(f"{cid}: {dur:g} s on screen — {t['min_duration']:g}–{t['max_duration']:g} s reads well")
        if start + dur > b + 1e-6:
            warnings.append(f"{cid}: runs {start + dur - b:.1f} s into the next scene (move it earlier or shorten it)")
        title, sub = (c.get("title") or "").strip(), (c.get("subtitle") or "").strip()
        if not title:
            errors.append(f"{cid}: no title")
            continue
        if len(title) > t["title_max"]:
            warnings.append(f"{cid}: title '{title}' is long for a lower third (≤ {t['title_max']} characters reads at a glance)")
        unknown = set(FIELD.findall(sub)) - NUMBERS
        if unknown:
            errors.append(f"{cid}: unknown field {{{'}, {'.join(sorted(unknown))}}} in the subtitle (only {{ele}} and {{km}})")
            continue
        cards.append({"id": cid, "template": name, "scene": c["scene"], "at": round(start, 4), "duration": dur,
                      "title": title, "subtitle": sub, "waypoint": c.get("waypoint")})
    cards.sort(key=lambda x: x["at"])
    for p, q in zip(cards, cards[1:]):
        if q["at"] < p["at"] + p["duration"] - 1e-6:
            errors.append(f"{q['id']}: starts while {p['id']} is still on screen")
    return cards, errors, warnings


def load_track(path: Path) -> dict:
    g = gpx.parse(path)
    g["dists"] = gpx.along(g["track"]) if g["track"] else []
    return g


def _waypoint(g: dict, name: str) -> dict | None:
    want = re.sub(r"\s+", "", name)
    return next((w for w in g["waypoints"] if re.sub(r"\s+", "", w["name"]) == want), None)


def filming_moment(tl: dict, media: dict[str, dict], t: float) -> datetime | None:
    """Wall-clock time the picture at output time t was filmed (media creation_time + source offset)."""
    hit = timemap.output_to_source(tl, t)
    if hit is None:
        return None
    clip, src_t = hit
    ct = (media.get(clip["media"]) or {}).get("creation_time")
    if not ct:
        return None
    try:
        start = datetime.fromisoformat(ct)
    except ValueError:
        return None
    return start + timedelta(seconds=src_t) if start.tzinfo else None


def numbers(card: dict, tl: dict, media: dict[str, dict], g: dict | None) -> tuple[dict, str, list[str], list[str]]:
    """Values for the card's {ele} / {km}: (values, where they came from, errors, warnings)."""
    need = set(FIELD.findall(card["subtitle"])) & NUMBERS
    if not need:
        return {}, "", [], []
    cid = card["id"]
    if g is None or not g["track"]:
        return {}, "", [f"{cid}: {{{'}, {'.join(sorted(need))}}} needs a GPX track (\"gpx\" in graphics.json) — "
                        "or write the numbers into the subtitle"], []
    warnings = []
    name = card.get("waypoint") or card["title"]
    w = _waypoint(g, name)
    if card.get("waypoint") and w is None:
        return {}, "", [f"{cid}: no waypoint '{name}' in the GPX (have: {', '.join(x['name'] for x in g['waypoints'][:12])})"], []
    if w is not None:
        dist, off = gpx.nearest(g["track"], g["dists"], w["lat"], w["lon"])
        ele = w["ele"]
        if ele is None and "ele" in need:
            ele = min(g["track"], key=lambda p: gpx.haversine(p, w)).get("ele")
        if "km" in need and off > OFF_TRACK:
            warnings.append(f"{cid}: waypoint {w['name']} is {off:.0f} m off the track — {{km}} is that of the nearest track point")
        source = f"GPX waypoint {w['name']}"
    else:
        moment = filming_moment(tl, media, card["at"] + min(1.0, card["duration"] / 2))
        hit = gpx.at_time(g["track"], g["dists"], moment) if moment else None
        if hit is None:
            when = f" (filmed {moment.astimezone():%H:%M})" if moment else ""
            return {}, "", [f"{cid}: no GPX waypoint named '{name}', and the track has no recording at the moment "
                            f"this shot was filmed{when} — set \"waypoint\" to one of: "
                            f"{', '.join(x['name'] for x in g['waypoints'][:12]) or '(the GPX has none)'}, "
                            "or write the numbers into the subtitle"], []
        ele, dist = hit["ele"], hit["dist"]
        source = f"GPX track at {moment.astimezone():%H:%M:%S}"
    if "ele" in need and ele is None:
        return {}, "", [f"{cid}: the GPX has no height there — write it into the subtitle"], []
    values = {}
    if "ele" in need:
        values["ele"] = f"{round(ele):d}"
    if "km" in need:
        values["km"] = f"{dist / 1000:.1f}"
    return values, source, [], warnings


def drawn_warning(cards: list[dict], g: dict | None) -> str | None:
    """One warning for every {km} when the track looks drawn rather than recorded."""
    gap = gpx.sparse(g["track"]) if g and g["track"] else None
    users = [c["id"] for c in cards if "{km}" in c["subtitle"]]
    if gap and users:
        return (f"{', '.join(users)}: the GPX track looks drawn (a point every ~{gap:.0f} m), "
                "so the distances are approximate")
    return None


def fill(text: str, values: dict) -> str:
    return FIELD.sub(lambda m: values.get(m.group(1), m.group(0)), text)
