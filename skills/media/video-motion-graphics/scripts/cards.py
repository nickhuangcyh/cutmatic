"""Planning the cards (pure): check .edit/plan/graphics.json against the timeline, fill
{ele} / {km} / {total_km} from a GPX (on the route map's distance scale when there is one)
and find the spoken arrival lines. No rendering here — graphics.py does that."""

from __future__ import annotations

import hashlib
import json
import re
from bisect import bisect_right
from datetime import datetime, timedelta
from pathlib import Path

from editkit import gpx, timemap

TEMPLATES = Path(__file__).resolve().parent.parent / "assets" / "templates"
FIELD = re.compile(r"\{(\w+)\}")
NUMBERS = {"ele", "km", "total_km"}
OFF_TRACK = 200.0        # m; a waypoint further from the track gets a distance warning
CUT_MARGIN = 0.5         # s; a card must start at least this long before its scene ends
ON_LINE = 1.0            # s; a card this close to the spoken arrival line is on it
LINE_GAP = 1.0           # s; two captions closer than this are read as one sentence
ARRIVAL = ["抵達", "到了", "來到", "我現在人在", "現在在", "現在人在", "到着", "着いた",
           "arrived", "we're at", "we are at", "here at", "made it to"]


def templates(kind: str | None = "overlay") -> dict[str, dict]:
    """Templates by name. kind "overlay" (cards over the picture, the default), "asset"
    (full-frame pictures cut in like footage) or None for both."""
    out = {}
    for d in sorted(TEMPLATES.iterdir()):
        meta = d / "template.json"
        if meta.exists():
            t = {**json.loads(meta.read_text(encoding="utf-8")), "dir": d}
            if kind is None or t.get("kind", "overlay") == kind:
                out[d.name] = t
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
            hint = (f" — '{name}' is a full-frame picture: make it with graphics.py asset and cut it in as "
                    f"an {{\"asset\": ...}} item" if name in templates("asset") else "")
            errors.append(f"{cid}: no card template '{name}' (have: {', '.join(tmpls)}){hint}")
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
            errors.append(f"{cid}: unknown field {{{'}, {'.join(sorted(unknown))}}} in the subtitle "
                          "(only {ele}, {km} and {total_km})")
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


def numbers(card: dict, tl: dict, media: dict[str, dict], g: dict | None,
            route: dict | None = None) -> tuple[dict, str, list[str], list[str]]:
    """Values for the card's {ele} / {km} / {total_km}: (values, where they came from, errors,
    warnings). With `route` (route_scale) distances are on the route map's scale."""
    need = set(FIELD.findall(card["subtitle"])) & NUMBERS
    if not need:
        return {}, "", [], []
    cid = card["id"]
    if g is None or not g["track"]:
        return {}, "", [f"{cid}: {{{'}, {'.join(sorted(need))}}} needs a GPX track (\"gpx\" in graphics.json) — "
                        "or write the numbers into the subtitle"], []
    values, warnings = {}, []
    if "total_km" in need:
        values["total_km"] = f"{(route['total'] if route else g['dists'][-1]) / 1000:.1f}"
    on_map = " · km as on the route map" if route and need & {"km", "total_km"} else ""
    if not need & {"ele", "km"}:
        return values, ("total as on the route map" if route else "GPX track length"), [], []
    name = card.get("waypoint") or card["title"]
    w = _waypoint(g, name)
    mapped = None                           # the route map's own distance for this waypoint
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
        if route:
            mapped = route["waypoints"].get(w["name"])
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
    if "ele" in need:
        values["ele"] = f"{round(ele):d}"
    if "km" in need:
        km = mapped if mapped is not None else to_route(route, dist) if route else dist
        values["km"] = f"{km / 1000:.1f}"
    return values, source + on_map, [], warnings


def gpx_sha(path: Path) -> str:
    """The GPX fingerprint video-route-map keeps in its plan (sha256, 16 hex digits)."""
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def route_scale(plan: dict, g: dict) -> dict | None:
    """Map the raw track's distances onto video-route-map's (smoothed) ones, so a card and
    the map never show two numbers for the same place: knots at each plan waypoint (nearest
    raw track point, in order), linear between them. None when the plan has no distance."""
    track, dists = g["track"], g["dists"]
    total = float(plan.get("distance") or 0)
    if len(track) < 2 or total <= 0 or dists[-1] <= 0:
        return None
    knots, lo = [(0.0, 0.0)], 0
    for w in plan.get("waypoints", []):
        if w.get("dist") is None:
            continue
        i = min(range(lo, len(track)), key=lambda k: gpx.haversine(track[k], w))
        raw, mapped = dists[i], float(w["dist"])
        if raw > knots[-1][0] and knots[-1][1] < mapped < total:
            knots.append((raw, mapped))
            lo = i
    if dists[-1] > knots[-1][0]:
        knots.append((dists[-1], total))
    return {"knots": knots, "total": total,
            "waypoints": {w["name"]: float(w["dist"]) for w in plan.get("waypoints", []) if w.get("dist") is not None}}


def to_route(route: dict, raw: float) -> float:
    """Raw along-track metres -> the route map's metres (piecewise linear between the knots)."""
    k = route["knots"]
    if len(k) < 2:
        return raw
    j = min(max(bisect_right([x for x, _ in k], raw), 1), len(k) - 1)
    (x0, y0), (x1, y1) = k[j - 1], k[j]
    return y0 + (raw - x0) * (y1 - y0) / (x1 - x0)


def _norm(text: str) -> str:
    return re.sub(r"\s+", "", text).lower().replace("’", "'")


def arrival_lines(cards: list[dict], cues: list[dict], spans: dict) -> list[str]:
    """Hints for cards that are not on the line where the vlogger says they arrived at the
    place ("我人現在已經抵達了擎天崗"). Cues are caption cues on the output timeline."""
    hints = []
    words = [_norm(a) for a in ARRIVAL]
    for c in cards:
        names = {_norm(n) for n in (c["title"], c.get("waypoint")) if n}
        scene = [q for q in cues if q.get("scene") == c["scene"]]
        for i, q in enumerate(scene):
            raw = q["text"]
            if i + 1 < len(scene) and scene[i + 1]["start"] - q["end"] < LINE_GAP:
                raw += " " + scene[i + 1]["text"]
            text, own = _norm(raw), _norm(q["text"])
            if not (any(n in own for n in names) or any(a in own for a in words)):
                continue
            hit = next((a for a in words if a in text), None)
            if hit is None or not any(n in text for n in names):
                continue
            if abs(c["at"] - q["start"]) > ON_LINE:
                if any(n in own for n in names) and any(a in own for a in words):
                    raw = q["text"]                 # the line alone says it
                cut = next((raw.lower().find(a) for a in ARRIVAL if a in raw.lower()), 0)
                said = ("…" if cut > 0 else "") + raw[cut:cut + 30].strip()
                at = q["start"] - spans[c["scene"]][0]
                hints.append(f"{c['id']}: the vlogger says \"{said}\" at {_fmt(q['start'])} — "
                             f"at: {at:.1f} puts the card on that line")
            break
    return hints


def _fmt(t: float) -> str:
    m, s = divmod(max(t, 0.0), 60)
    return f"{int(m):02d}:{s:04.1f}"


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
