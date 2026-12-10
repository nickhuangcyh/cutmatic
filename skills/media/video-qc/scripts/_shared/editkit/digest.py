"""The finished film in one page, for the agent writing what goes out with it.

Title, description, chapters, thumbnail text and translations all need the same picture of
the film: what each scene is, what is said in it, its strongest shots, where and when it
was filmed, the route, the music credits. `build()` gathers that from the workspace
(timeline, outline, captions, describe, quality, cards, GPX, credits, media index) and
`markdown()` writes it as `.edit/publish/digest.md` — so the publishing skills read one
compact file instead of the raw analysis, as vlog-director reads its catalog.

Nothing here invents content: every line is quoted from a file, with output times.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

from . import channel, gpx, timemap
from .jsonio import read_json
from .paths import Workspace

TOP_SHOTS = 4          # per scene
BEST_MOMENTS = 10      # whole film
LINE_GAP = 0.6         # s; words further apart start a new line (when captions are not built)


def fmt_time(t: float) -> str:
    """Seconds -> m:ss (h:mm:ss past an hour), the way YouTube writes chapter times."""
    s = int(t)
    h, m, sec = s // 3600, s % 3600 // 60, s % 60
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def _load(p: Path, schema: str | None = None):
    try:
        return read_json(p, schema) if p.exists() else None
    except (ValueError, OSError):
        return None


def timeline(ws: Workspace) -> dict:
    tl = _load(ws.timeline)
    if tl is None:
        raise FileNotFoundError("no .edit/timeline.json — the film has not been cut yet (vlog-director)")
    return timemap.normalize(copy.deepcopy(tl))


def outline_title(ws: Workspace) -> str:
    if ws.outline.exists():
        for line in ws.outline.read_text(encoding="utf-8").splitlines():
            if line.startswith("# "):
                return line[2:].strip()
    return ""


def gpx_path(ws: Workspace) -> Path | None:
    """The hike's GPX: the cards' (graphics.json) or the route map's."""
    for plan, key in ((ws.graphics_plan, "gpx"), (ws.assets_dir / "route" / "plan.json", "gpx")):
        d = _load(plan)
        if d and d.get(key):
            p = Path(d[key]).expanduser()
            p = p if p.is_absolute() else ws.root / p
            if p.exists():
                return p
    return None


def route_summary(path: Path) -> dict | None:
    try:
        g = gpx.parse(path)
    except Exception:  # noqa: BLE001 — a broken GPX only means no route line
        return None
    tr = g["track"]
    if len(tr) < 2:
        return None
    dist = gpx.along(tr)[-1]
    eles = [p["ele"] for p in tr if p.get("ele") is not None]
    climb = sum(max(0.0, b - a) for a, b in zip(eles, eles[1:]))
    return {"file": path.name, "name": g["name"], "km": round(dist / 1000, 1),
            "climb_m": round(climb) if eles else None, "max_ele": round(max(eles)) if eles else None,
            "min_ele": round(min(eles)) if eles else None,
            "waypoints": [w["name"] for w in g["waypoints"] if w["name"]]}


def _lines_from_captions(ws: Workspace, rev) -> tuple[list[dict], str] | None:
    cues = _load(ws.captions_dir / "cues.json")
    if not cues or cues.get("timeline_revision") != rev:
        return None
    return [{"start": c["start"], "end": c["end"], "text": c["text"]} for c in cues["cues"]], "captions"


def _lines_from_transcripts(ws: Workspace, tl: dict) -> list[dict]:
    words_by_media = {}
    for m in {c["media"] for c in tl.get("clips", [])}:
        t = _load(ws.analysis(m) / "transcript.json")
        if t:
            words_by_media[m] = [w for s in t.get("segments", []) for w in s.get("words", [])]
    lines, cur = [], None
    for w in timemap.map_words(tl, words_by_media):
        if cur and w["out_start"] - cur["end"] <= LINE_GAP:
            cur["text"] += w["text"]
            cur["end"] = w["out_end"]
        else:
            cur = {"start": w["out_start"], "end": w["out_end"], "text": w["text"]}
            lines.append(cur)
    return lines


def clip_shots(ws: Workspace, tl: dict) -> list[dict]:
    """Every timeline clip that shows a described shot, with its description and quality:
    [{shot, clip, scene, at, end, track, summary, location, shot_type, mood, highlight, faces}].
    Expects a normalized timeline."""
    desc, qual, out = {}, {}, []
    for c in tl.get("clips", []):
        if not c.get("shot"):
            continue
        m = c["media"]
        if m not in desc:
            d = _load(ws.analysis(m) / "describe.json") or {}
            q = _load(ws.analysis(m) / "quality.json") or {}
            desc[m] = {s["shot"]: s for s in d.get("shots", [])}
            qual[m] = {s["shot"]: s for s in q.get("shots", [])}
        d = desc[m].get(c["shot"])
        if d is None:
            continue
        q = qual[m].get(c["shot"], {})
        out.append({"shot": c["shot"], "clip": c["id"], "scene": c.get("scene"), "at": c["at"],
                    "end": c["at"] + timemap.clip_duration(c), "track": c.get("track", "main"),
                    "summary": d.get("summary", ""), "location": d.get("location", ""),
                    "shot_type": d.get("shot_type", ""), "mood": d.get("mood", ""),
                    "highlight": d.get("highlight", 0.0), "faces": q.get("faces", 0)})
    return out


def _shots(ws: Workspace, tl: dict) -> list[dict]:
    """Every described shot the film shows, at its first appearance."""
    out: dict[str, dict] = {}
    for x in clip_shots(ws, tl):
        if x["shot"] not in out or x["at"] < out[x["shot"]]["at"]:
            out[x["shot"]] = x
    return sorted(out.values(), key=lambda s: s["at"])


def build(ws: Workspace) -> dict:
    tl = timeline(ws)
    rev = tl.get("revision")
    proj = _load(ws.project) or {}
    spans = timemap.scene_spans(tl)
    got = _lines_from_captions(ws, rev)
    lines, lines_from = got if got else (_lines_from_transcripts(ws, tl), "transcript")
    shots = _shots(ws, tl)
    cards = [{"at": o["at"], "scene": o.get("scene"), **(o.get("params") or {})} for o in tl.get("overlays") or []]

    scenes = []
    for s in tl.get("scenes", []):
        if s["id"] not in spans:
            continue
        a, b = spans[s["id"]]
        scenes.append({
            "id": s["id"], "title": s.get("title", ""), "purpose": s.get("purpose", ""), "start": a, "end": b,
            "said": [ln["text"] for ln in lines if a - 1e-6 <= ln["start"] < b - 1e-6],
            "shots": sorted((x for x in shots if x["scene"] == s["id"]), key=lambda x: -x["highlight"])[:TOP_SHOTS],
            "cards": [c for c in cards if a - 1e-6 <= c["at"] < b - 1e-6],
        })

    idx = _load(ws.media_index) or {"media": []}
    used = {c["media"] for c in tl.get("clips", [])}
    media = [m for m in idx.get("media", []) if m["id"] in used]
    dates = sorted({m["creation_time"][:10] for m in media if m.get("creation_time")})
    gps = next(({"lat": round(m["gps"]["lat"], 4), "lon": round(m["gps"]["lon"], 4)}
                for m in media if m.get("gps")), None)
    devices = sorted({m["device"] for m in media if isinstance(m.get("device"), str) and m.get("device")})

    film = None
    for mode in ("final", "preview"):
        side = _load(ws.render_dir / f"{mode}.json")
        if side:
            film = {"mode": mode, "file": side.get("file"), "duration": side.get("duration"),
                    "width": side.get("width"), "height": side.get("height"),
                    "current": side.get("timeline_revision") == rev}
            break

    credits = ws.music_dir / "credits.txt"
    g = gpx_path(ws)
    ch_dir, ch = channel.load(ws)
    return {
        "title": outline_title(ws), "brief": proj.get("brief", ""), "language": proj.get("language", ""),
        "glossary": [t["term"] for t in proj.get("glossary") or []],
        "timeline_revision": rev, "duration": tl["settings"]["duration"],
        "locked": {k: bool((tl.get("lock") or {}).get(k)) for k in ("picture", "captions")},
        "film": film, "dates": dates, "gps": gps, "devices": devices,
        "route": route_summary(g) if g else None,
        "music": [m.get("source") for m in tl.get("music") or []],
        "credits": credits.read_text(encoding="utf-8").strip() if credits.exists() else "",
        "lines_from": lines_from, "scenes": scenes,
        "best": sorted(shots, key=lambda x: -x["highlight"])[:BEST_MOMENTS],
        "channel": (ch or {}).get("name", ""), "insights": channel.insights(ch_dir),
    }


def _kind(x: dict) -> str:
    bits = [x["shot_type"]] if x["shot_type"] else []
    if x["faces"]:
        bits.append(f"{x['faces']} face(s)")
    return f" {', '.join(bits)}" if bits else ""


def markdown(d: dict) -> str:
    out = [f"# Digest: {d['title'] or '(no outline title)'}", ""]
    if d["brief"]:
        out.append(f"**Brief:** {d['brief']}")
    f = d["film"]
    if f:
        size = f"{f['width']}×{f['height']}" if f.get("width") else ""
        state = "current" if f["current"] else "OUT OF DATE — the timeline changed after this render"
        out.append(f"**Film:** {f['file']} — {fmt_time(f['duration'] or d['duration'])}, {size} ({f['mode']}, {state})")
    else:
        out.append(f"**Film:** not rendered yet — the timeline runs {fmt_time(d['duration'])}")
    if not d["locked"]["picture"]:
        out.append("**Picture not locked:** scenes and times may still change.")
    if d["dates"]:
        out.append(f"**Filmed:** {', '.join(d['dates'])}" + (f" · {', '.join(d['devices'])}" if d["devices"] else ""))
    if d["gps"]:
        out.append(f"**GPS of the footage:** {d['gps']['lat']}, {d['gps']['lon']} (coordinates only — name places from "
                   "speech, signs, cards or the user)")
    r = d["route"]
    if r:
        bits = [f"{r['km']} km"]
        if r["climb_m"] is not None:
            bits.append(f"+{r['climb_m']} m climbed (from the track, approximate)")
        if r["max_ele"] is not None:
            bits.append(f"{r['min_ele']}–{r['max_ele']} m")
        out.append(f"**Route ({r['file']}):** {', '.join(bits)}"
                   + (f"; waypoints: {', '.join(r['waypoints'])}" if r["waypoints"] else ""))
    if d["glossary"]:
        out.append(f"**Proper nouns (glossary):** {', '.join(d['glossary'])}")
    out += ["", "## Scenes", ""]
    if d["lines_from"] == "transcript":
        out += ["(Lines below are from the raw transcript — the captions are not built for this cut yet, so "
                "they may hold recognition errors.)", ""]
    for s in d["scenes"]:
        head = f"### {s['id']} {s['title']} ({fmt_time(s['start'])}–{fmt_time(s['end'])}, {s['end'] - s['start']:.0f} s)"
        out.append(head + (f" — {s['purpose']}" if s["purpose"] else ""))
        if s["said"]:
            out.append("Said: " + " / ".join(s["said"]))
        for c in s["cards"]:
            out.append(f"Card {fmt_time(c['at'])}: {c.get('title', '')}" + (f" · {c['subtitle']}" if c.get("subtitle") else ""))
        for x in s["shots"]:
            where = f" ({x['location']})" if x["location"] else ""
            out.append(f"- {fmt_time(x['at'])} `{x['shot']}` ★{x['highlight']:.2f}{_kind(x)}: {x['summary']}{where}")
        out.append("")
    if d["best"]:
        out += ["## Strongest shots of the film", ""]
        for x in d["best"]:
            out.append(f"- {fmt_time(x['at'])} {x['scene']} `{x['shot']}` ★{x['highlight']:.2f}{_kind(x)}: {x['summary']}")
        out.append("")
    out += ["## Music credits", "", d["credits"] or "(no music placed yet)", ""]
    if d["insights"].strip():
        out += ["## What earlier videos taught (channel insights.md)", "", d["insights"].strip(), ""]
    return "\n".join(out)


def write(ws: Workspace) -> tuple[Path, dict]:
    d = build(ws)
    p = ws.publish_dir / "digest.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(markdown(d), encoding="utf-8")
    (ws.publish_dir / "digest.json").write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return p, d
