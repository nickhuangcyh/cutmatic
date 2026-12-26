"""The timeline as the player needs it: which picture shows on which frame, which sound plays
when and how loud. Everything is worked out here with the code the render and the mix use
(editkit), so the page only plays what it is told and never does timeline maths of its own.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

from editkit import assets, audio, channel, cutting, ducking, lock, mixing, ops, timemap
from editkit.cues import load_words
from editkit.jsonio import read_json
from editkit.paths import Workspace, short_id

HERE = Path(__file__).resolve().parent
CARD_TEMPLATES = HERE.parent.parent / "video-motion-graphics" / "assets" / "templates"


def mix_settings(ws: Workspace, timeline: dict) -> dict:
    """The levels audio-master would use now (the timeline's own, an earlier mix's, the channel's, the defaults)."""
    side = ws.edit / "audio" / "mix.json"
    prev = (read_json(side).get("settings") or {}) if side.exists() else {}
    values, _ = mixing.resolve_settings({}, prev, channel.edit_prefs(ws).get("mix") or {}, timeline.get("mix"))
    return values


def sound_id(mid: str, role: str, speed: float, gain_db: float) -> str:
    """Names one processed copy of a clip's sound. The voice clean-up has a compressor, so a clip's
    own gain is part of it (it comes before the compressor in the mix too)."""
    return f"{mid}~{role}~{speed:g}~{gain_db if role == 'voice' else 0:g}"


def sounds(tl: dict, index: dict) -> list[dict]:
    """Every clip's sound window: where it plays (`at`), from where in its processed copy (`offset`)."""
    clips = {c["id"]: c for c in tl["clips"]}
    fades = audio.sound_fades(tl)
    out = []
    for w in timemap.audio_windows(tl):
        c, e = clips[w.clip_id], index.get(w.media) or {}
        role = audio.role_of(c)
        if role not in ("voice", "ambience") or not e.get("audio"):
            continue
        src_in, src_out, at = w.src_in, min(w.src_out, e.get("duration") or w.src_out), w.out_at
        if src_in < 0:                                     # a J cut reaching before the source starts
            at, src_in = at - src_in / w.speed, 0.0
        length = (src_out - src_in) / w.speed
        if length <= 0.01:
            continue
        gain = float((c.get("audio") or {}).get("gain_db", 0.0))
        fi, fo = (min(f, length / 2) for f in fades[c["id"]])
        out.append({"clip": c["id"], "role": role, "sound": sound_id(w.media, role, w.speed, gain),
                    "at": round(at, 6), "offset": round(src_in / w.speed, 6), "length": round(length, 6),
                    "gain_db": 0.0 if role == "voice" else gain, "clip_gain_db": gain,
                    "fade_in": round(fi, 4), "fade_out": round(fo, 4)})
    return out


def duck_curve(tl: dict, words: dict) -> list[list[float]]:
    """How far the music is down over time as [seconds, 0..1] corner points; straight lines between."""
    import numpy as np

    amount = ducking.duck_amount(ducking.speech_ranges(tl, words), tl["settings"]["duration"])
    bend = np.abs(np.diff(amount, 2)) > 1e-6
    keep = np.concatenate([[True], bend, [True]])
    return [[round(i / ducking.RATE, 3), round(float(amount[i]), 4)] for i in np.flatnonzero(keep)]


def music_sound(k: int, path: Path) -> str:
    """Names a music block's sound as its file is now: fitted again, it is another sound."""
    st = path.stat()
    return f"music~{k}~{st.st_size:x}{st.st_mtime_ns:x}"


def music(ws: Workspace, tl: dict) -> list[dict]:
    out = []
    for k, m in enumerate(tl.get("music") or []):
        path = ws.root / m["track"]
        if not path.exists():
            continue
        start = float(m.get("in", 0.0))
        end = float(m["out"]) if m.get("out") is not None else audio_seconds(path)
        if m.get("fitted") is not None:                     # the block is longer than its file until it is fitted again
            end = min(end, start + float(m["fitted"]))
        out.append({"block": m.get("block") or f"M{k}", "sound": music_sound(k, path), "at": float(m["at"]), "offset": start,
                    "length": round(min(end - start, tl["settings"]["duration"] - m["at"]), 6),
                    "gain_db": float(m.get("gain_db", 0.0)), "ducked": m.get("duck_under_voice", True),
                    "title": m.get("source") or path.stem, "file": m["track"]})
    return [m for m in out if m["length"] > 0]


def audio_seconds(path: Path) -> float:
    from editkit import probe
    return probe.duration(probe.ffprobe(path))


def cards(tl: dict) -> list[dict]:
    return [{"id": o.get("id") or f"card-{k}", "scene": o.get("scene"), "at": o["at"], "duration": o["duration"],
             "template": o["template"], "title": (o.get("params") or {}).get("title", ""),
             "subtitle": (o.get("params") or {}).get("subtitle", ""),
             "live": (CARD_TEMPLATES / o["template"] / "index.html").is_file()}
            for k, o in enumerate(tl.get("overlays") or [])]


def captions(ws: Workspace, revision) -> tuple[list[dict], bool]:
    """(cues, whether they belong to this revision of the cut)."""
    p = ws.captions_dir / "cues.json"
    if not p.exists():
        return [], True
    data = read_json(p)
    return ([{k: c.get(k) for k in ("id", "start", "end", "text", "low", "scene")} for c in data.get("cues", [])],
            data.get("timeline_revision") == revision)


def said(tl: dict, words: dict) -> dict[str, str]:
    out: dict[str, str] = {}
    for w in timemap.map_words(tl, words):
        out[w["clip"]] = out.get(w["clip"], "") + w["text"]
    return {k: v.strip() for k, v in out.items()}


def describe(ws: Workspace, shots: set[str]) -> dict[str, str]:
    out = {}
    for mid in {s.rpartition(":")[0] for s in shots}:
        p = ws.analysis(mid) / "describe.json"
        if p.exists():
            out.update({s["shot"]: s.get("summary", "") for s in read_json(p).get("shots", []) if s["shot"] in shots})
    return out


def history(ws: Workspace) -> dict:
    """The step Undo would take back and the one Redo would do again."""
    done, undone = ops.stacks(ops.log(ws))
    return {"undo": ops.summary(done[-1]) if done else None, "redo": ops.summary(undone[-1]) if undone else None}


def build(ws: Workspace) -> dict:
    timeline = read_json(ws.timeline, schema="timeline")
    tl = timemap.normalize(copy.deepcopy(timeline))
    index = assets.load_media(ws)
    st, fps = tl["settings"], float(tl["settings"]["fps"])
    used = {c["media"] for c in tl["clips"]}
    words = load_words(ws, used)
    text = said(tl, words)
    shots = describe(ws, {c["shot"] for c in tl["clips"] if c.get("shot")})
    cues, cues_fresh = captions(ws, timeline.get("revision"))
    warnings = []
    missing = sorted(used - set(index))
    if missing:
        warnings.append(f"media not in the index: {', '.join(missing)}")
    if not cues_fresh:
        warnings.append("captions belong to an earlier version of the cut")
    spans = [{"f0": s["f0"], "frames": s["frames"], "clip": s["clip"], "media": s["media"] if s["media"] in index else None,
              "src_in": round(max(s["src_in"], 0.0), 4), "speed": s["speed"]}
             for s in timemap.frame_spans(timemap.picture_spans(tl), fps)]
    return {
        "name": ws.root.name, "revision": timeline.get("revision"), "fps": fps,
        "width": int(st["width"]), "height": int(st["height"]),
        "duration": st["duration"], "frames": round(st["duration"] * fps),
        "lock": {k: lock.is_locked(timeline, k) for k in lock.KINDS},
        "scenes": [{"id": s["id"], "title": s.get("title", ""), "start": a, "end": b}
                   for s in tl.get("scenes") or [] for a, b in [timemap.scene_spans(tl).get(s["id"], (None, None))]
                   if a is not None],
        "clips": [{"id": c["id"], "scene": c.get("scene"), "track": c["track"], "media": c["media"],
                   "label": short_id(c["media"]), "at": c["at"], "duration": round(timemap.clip_duration(c), 6),
                   "in": c["in"], "out": c["out"], "speed": c["speed"], "role": audio.role_of(c),
                   "has_sound": bool((index.get(c["media"]) or {}).get("audio")),
                   "media_duration": (index.get(c["media"]) or {}).get("duration"),
                   "text": text.get(c["id"], ""), "summary": shots.get(c.get("shot", ""), ""),
                   "reason": c.get("reason", "")} for c in tl["clips"]],
        "spans": spans, "sounds": sounds(tl, index), "music": music(ws, tl), "duck": duck_curve(tl, words),
        "cues": cues, "cards": cards(tl), "mix": mix_settings(ws, timeline),
        "history": history(ws), "changed": ops.since_approval(ws, timeline), "warnings": warnings, "media_key": media_key(ws),
    }


def media_key(ws: Workspace) -> str:
    """Changes when footage or generated clips are added or left out."""
    return "-".join(str(p.stat().st_mtime_ns) if p.exists() else "0" for p in (ws.media_index, ws.assets_index))


def stops(ws: Workspace, mid: str) -> dict | None:
    """Where a clip of this media may start and end without cutting a word, and the words themselves (source seconds)."""
    e = assets.load_media(ws).get(mid)
    if e is None:
        return None
    words = load_words(ws, [mid]).get(mid, [])
    end = e.get("duration") or max([w["end"] for w in words], default=0.0)
    return {**cutting.stops(words, end), "words": [[w["start"], w["end"]] for w in words]}


def watched(ws: Workspace) -> list[Path]:
    """Files whose change means the page must look again, whoever changed them."""
    return [ws.timeline, ops.log_path(ws), ws.captions_dir / "cues.json", ws.edit / "audio" / "mix.json", ws.media_index,
            ws.assets_index, ws.graphics_plan, ws.graphics_dir / "placement.json", ws.project]


def card_page(ws: Workspace, card_id: str, fonts: list[tuple[str, str]]) -> str | None:
    """The card's own template as a page the player can hold at any moment (video-motion-graphics
    renders the same page to video for the export)."""
    from editkit import cardhtml

    timeline = read_json(ws.timeline)
    card = next((o for k, o in enumerate(timeline.get("overlays") or []) if (o.get("id") or f"card-{k}") == card_id), None)
    if card is None:
        return None
    folder = (CARD_TEMPLATES / card["template"]).resolve()
    if folder.parent != CARD_TEMPLATES.resolve() or not (folder / "index.html").is_file():
        return None
    meta = json.loads((folder / "template.json").read_text(encoding="utf-8"))
    html = cardhtml.fill({**meta, "dir": folder}, float(card["duration"]), 1280,
                         round(1280 * timeline["settings"]["height"] / timeline["settings"]["width"]), fonts)
    params = json.dumps(card.get("params") or {}, ensure_ascii=False).replace("<", "\\u003c")
    shim = ("<script>window.__hyperframes={getVariables:()=>(" + params + ")};"
            "window.seekCard=ms=>document.getAnimations().forEach(a=>{a.pause();a.currentTime=ms});</script>")
    return html.replace("<head>", "<head>" + shim, 1)
