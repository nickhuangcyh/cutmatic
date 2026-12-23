# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22"]
# ///
"""Measure a render against the technical acceptance thresholds. Changes nothing.

    uv run scripts/qc.py [VIDEO] [--root DIR] [--mode roughcut|preview|final]
    uv run scripts/qc.py --captions [--root DIR]

VIDEO defaults to `.edit/render/roughcut.mp4`. Reads the render's sidecar
(`<video>.json`, written by video-render) and `.edit/timeline.json`, measures, and
writes `.edit/qc/<video-name>.json`. Exit code 0 = passed, 1 = failed, 2 = could not run.

Every failed check names the skill that should fix it (`owner_skill`) and, where it
can, the timeline clips behind the problem, so the director can route the fix.

`--captions` checks `.edit/captions/` (video-captions) instead of a render: in step with
the timeline, SRT = cues, timing, line length, no word from project.json `avoid_terms`
(failures); reading speed, captions across
a picture cut, how much the user had to correct (warnings, never failures). Writes
`.edit/qc/captions.json`.
"""

from __future__ import annotations

import argparse
import copy
import difflib
import os
import re
import subprocess
import sys
import unicodedata
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit import audio, avoid, ffmpeg, overlays, probe, timemap  # noqa: E402
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace  # noqa: E402

BLACK_MIN = 0.25       # s; shorter black flashes are not reported
BLACK_PIX = 0.10       # pixel luma threshold (0–1) for "black"
BLACK_PIC = 0.98       # share of black pixels for a black frame
FREEZE_MIN = 2.0       # s of an unchanging picture
FREEZE_NOISE = 0.001   # freezedetect noise tolerance (≈ -60 dB)
AV_SYNC_TOL = 0.1      # s difference allowed between audio and video length
LOUDNESS = (-14.0, 1.0)  # integrated LUFS target ± tolerance (YouTube's playback reference)
TRUE_PEAK_MAX = -1.0     # dBTP on the rendered (AAC) file; audio-master masters to −3 so encoding stays under

# Not measured in every mode; listed so a report says what it did not check.
SOUND = {
    "loudness": ("audio-master", "integrated loudness -14 LUFS ±1 (preview/final)"),
    "true_peak": ("audio-master", "true peak ≤ -1.0 dBTP (preview/final)"),
    "audio_clipping": ("audio-master", "no clipped samples (preview/final)"),
}
LATER = {
    "captions": ("video-captions", "caption checks run separately: qc.py --captions"),
    "color_match": ("video-color", "neighbouring shots ΔE2000 < 5 (not built yet)"),
}
_PEAK = re.compile(r"Overall.*?Peak level dB:\s*(-?[\d.]+|-?inf).*?Peak count:\s*([\d.]+)", re.S)


def clipped_samples(video: Path) -> tuple[float | None, int]:
    """(peak level dBFS, samples at a full-scale peak) of the decoded sound."""
    r = subprocess.run([ffmpeg.require("ffmpeg"), "-hide_banner", "-nostats", "-i", str(video), "-vn",
                        "-af", "astats=measure_perchannel=none", "-f", "null", "-"], capture_output=True, text=True)
    m = _PEAK.search(r.stderr)
    if not m or "inf" in m.group(1):
        return None, 0
    peak = float(m.group(1))
    return peak, int(float(m.group(2))) if peak >= -0.01 else 0


def sound_checks(video: Path, mode: str, tl: dict | None, side: dict, mix: dict | None = None) -> list[dict]:
    if mode == "roughcut":
        return [check(cid, True, owner, skipped=True, details=f"not measured in {mode}: {what}")
                for cid, (owner, what) in SOUND.items()]
    out = []
    if tl is not None and side.get("audio_key"):
        ok = side["audio_key"] == audio.audio_key(tl)
        newer = bool(mix and side.get("mix_made_at") != mix.get("made_at"))
        out.append(check("mix_up_to_date", ok and not newer, "audio-master", value=side["audio_key"],
                         threshold=audio.audio_key(tl),
                         details="the sound is the current mix of the current timeline" if ok and not newer else
                         "the timeline's sound or music changed after this mix: run audio-master, then render again"
                         if not ok else "the sound was mixed again after this render: render again (video-render)"))
    lo = audio.loudness(video)
    i, tp = lo["integrated_lufs"], lo["true_peak_dbtp"]
    target, tol = LOUDNESS
    out.append(check("loudness", i is not None and abs(i - target) <= tol, "audio-master", value=i, threshold=target,
                     details=f"integrated {i} LUFS (target {target:g} ±{tol:g}), loudness range {lo['lra']} LU"))
    out.append(check("true_peak", tp is not None and tp <= TRUE_PEAK_MAX, "audio-master", value=tp,
                     threshold=TRUE_PEAK_MAX, details=f"true peak {tp} dBTP (max {TRUE_PEAK_MAX:g})"))
    peak, n = clipped_samples(video)
    out.append(check("audio_clipping", n == 0, "audio-master", value=n, threshold=0,
                     details=f"sample peak {peak} dBFS, {n} samples at full scale"))
    return out


def graphics_check(ws: Workspace, timeline: dict, side: dict) -> dict:
    """The on-screen cards drawn in are the current ones (video-motion-graphics)."""
    why = overlays.stale_reason(ws, timeline)
    key = overlays.overlays_key(timeline)
    drawn = side.get("overlays_key") == key
    n = len([o for o in timeline.get("overlays") or [] if o.get("file")])
    details = (why if why else f"{n} cards, as on the timeline" if drawn else
               "the cards on the timeline changed after this render: render again (video-render)")
    return check("graphics_up_to_date", why is None and drawn, "video-motion-graphics" if why else "video-render",
                 value=side.get("overlays_key"), threshold=key, details=details)


# ------------------------------------------------------------------ parsing (pure)

_BLACK = re.compile(r"black_start:\s*([\d.]+)\s+black_end:\s*([\d.]+)")
_FREEZE_S = re.compile(r"freeze_start:\s*([\d.]+)")
_FREEZE_E = re.compile(r"freeze_end:\s*([\d.]+)")


def parse_events(log: str, duration: float) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    blacks = [(float(a), float(b)) for a, b in _BLACK.findall(log)]
    freezes, start = [], None
    for line in log.splitlines():
        if (m := _FREEZE_S.search(line)):
            start = float(m.group(1))
        elif (m := _FREEZE_E.search(line)) and start is not None:
            freezes.append((start, float(m.group(1))))
            start = None
    if start is not None:                       # frozen until the end
        freezes.append((start, duration))
    return blacks, freezes


def subtract(event: tuple[float, float], allowed: list[list[float]], tol: float = 0.05) -> float:
    """Seconds of `event` not covered by any allowed range."""
    a, b = event
    left = [(a, b)]
    for lo, hi in allowed:
        nxt = []
        for x, y in left:
            if hi + tol <= x or lo - tol >= y:
                nxt.append((x, y))
                continue
            if x < lo - tol:
                nxt.append((x, lo - tol))
            if y > hi + tol:
                nxt.append((hi + tol, y))
        left = nxt
    return sum(y - x for x, y in left)


def speech_cuts(tl: dict, words_by_media: dict[str, list[dict]], tol: float = 0.03) -> list[dict]:
    """Words cut off or faded at a voice clip's sound edges (incl. transition crossfades)."""
    main = [c for c in tl["clips"] if c.get("track", "main") == "main"]
    over_out, over_in = {}, {}
    seamless_out, seamless_in = set(), set()
    for prev, cur in zip(main, main[1:]):
        ov = prev["at"] + timemap.clip_duration(prev) - cur["at"]
        if ov > 0:
            over_out[prev["id"]], over_in[cur["id"]] = ov, ov
        # two sub-shots of one take placed back to back: the sound runs on, there is no cut
        if (prev["media"] == cur["media"] and abs(prev["out"] - cur["in"]) < 0.02 and ov <= 0.001
                and prev.get("speed", 1.0) == cur.get("speed", 1.0)):
            seamless_out.add(prev["id"])
            seamless_in.add(cur["id"])
    clips = {c["id"]: c for c in tl["clips"]}
    events = []
    for w in timemap.audio_windows(tl):
        c = clips[w.clip_id]
        if (c.get("audio") or {}).get("role", "voice") != "voice":
            continue
        a = c.get("audio") or {}
        fade_out = 0.0 if a.get("l_cut") else over_out.get(c["id"], 0.0) * w.speed
        fade_in = 0.0 if a.get("j_cut") else over_in.get(c["id"], 0.0) * w.speed
        for word in words_by_media.get(w.media, []):
            s, e = word["start"], word["end"]
            if c["id"] not in seamless_out and s < w.src_out - tol and e > w.src_out - fade_out + tol:
                edge, where = w.to_output(w.src_out), "end"
            elif c["id"] not in seamless_in and e > w.src_in + tol and s < w.src_in + fade_in - tol:
                edge, where = w.to_output(w.src_in), "start"
            else:
                continue
            events.append({"start": round(edge - (fade_out if where == "end" else 0), 3),
                           "end": round(edge + (fade_in if where == "start" else 0), 3),
                           "clips": [c["id"]], "word": word.get("text", "").strip(), "edge": where})
    return sorted(events, key=lambda ev: ev["start"])


def clips_in(spans: list[dict], a: float, b: float) -> list[str]:
    return sorted({s["clip"] for s in spans if s.get("clip") and s["start"] < b and s["end"] > a})


# ------------------------------------------------------------------ measuring

def scan_picture(video: Path, top: int, bottom: int, height: int) -> str:
    """One decode pass with blackdetect + freezedetect on the picture minus burn-in bands."""
    crop = ""
    if top or bottom:
        crop = f"crop=iw:{height - top - bottom}:0:{top},"
    vf = (f"{crop}blackdetect=d={BLACK_MIN}:pix_th={BLACK_PIX}:pic_th={BLACK_PIC},"
          f"freezedetect=n={FREEZE_NOISE}:d={FREEZE_MIN}")
    cmd = [ffmpeg.require("ffmpeg"), "-hide_banner", "-nostdin", "-loglevel", "info"]
    if sys.platform == "darwin":
        cmd += ["-hwaccel", "videotoolbox"]
    cmd += ["-i", str(video), "-an", "-vf", vf, "-f", "null", "-"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 and "-hwaccel" in cmd:          # retry in software
        cmd = [c for c in cmd if c not in ("-hwaccel", "videotoolbox")]
        r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip()[-400:])
    return r.stderr


def check(cid: str, passed: bool, owner: str, **kw) -> dict:
    return {"id": cid, "passed": bool(passed), "owner_skill": owner, **kw}


# ------------------------------------------------------------------ captions

CER_WARN = 0.02        # share of caption characters the user had to correct


def _cjk(ch: str) -> bool:
    return "CJK" in unicodedata.name(ch, "") or "\u3040" <= ch <= "\u30ff"


def cap_width(text: str) -> float:
    return sum(1.0 if (_cjk(ch) or unicodedata.east_asian_width(ch) in ("W", "F")) else 0.5 for ch in text)


def cap_cps(cue: dict) -> float:
    n = sum(1 for ch in cue["text"] if _cjk(ch)) + 0.5 * sum(1 for ch in cue["text"] if ch.isalnum() and not _cjk(ch))
    return n / max(cue["end"] - cue["start"], 0.01)


def parse_srt(text: str) -> list[dict]:
    out = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = block.splitlines()
        m = re.match(r"(\d+):(\d+):(\d+),(\d+) --> (\d+):(\d+):(\d+),(\d+)", lines[1] if len(lines) > 1 else "")
        if not m:
            continue
        g = [int(x) for x in m.groups()]
        out.append({"start": g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000,
                    "end": g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000, "text": "\n".join(lines[2:])})
    return out


def changed_chars(a: str, b: str) -> int:
    n = 0
    for op, a0, a1, b0, b1 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op != "equal":
            n += max(a1 - a0, b1 - b0)
    return n


def caption_checks(ws: Workspace, timeline: dict, tl: dict) -> list[dict]:
    d = ws.captions_dir
    cues_p = d / "cues.json"
    if not cues_p.exists():
        return [check("captions", False, "video-captions", details="no .edit/captions/cues.json — run video-captions")]
    data = read_json(cues_p, schema="captions")
    cues, st = data["cues"], data.get("settings") or {}
    max_chars, cps_warn = float(st.get("max_chars", 16)), float(st.get("cps_warn", 9))
    out = []
    rev_now, rev_c = timeline.get("revision"), data.get("timeline_revision")
    out.append(check("caption_up_to_date", rev_now == rev_c, "video-captions", value=rev_c, threshold=rev_now,
                     details="captions match the current timeline" if rev_now == rev_c
                     else f"captions are from revision {rev_c}, timeline is at {rev_now}: run captions.py build"))
    srt_p = d / "captions.srt"
    srt = parse_srt(srt_p.read_text(encoding="utf-8")) if srt_p.exists() else []
    same = len(srt) == len(cues) and all(abs(a["start"] - b["start"]) < 0.002 and abs(a["end"] - b["end"]) < 0.002
                                         and a["text"] == b["text"] for a, b in zip(srt, cues))
    out.append(check("caption_srt", same, "video-captions", value=len(srt), threshold=len(cues),
                     details="captions.srt matches cues.json" if same else "captions.srt is missing or stale: build again"))
    dur = tl["settings"]["duration"]
    bad = []
    for k, c in enumerate(cues):
        why = []
        if c["end"] - c["start"] < 0.2:
            why.append("shorter than 0.2 s")
        if k + 1 < len(cues) and c["end"] > cues[k + 1]["start"] + 1e-6:
            why.append(f"overlaps {cues[k + 1]['id']}")
        if c["end"] > dur + 1e-6:
            why.append("ends after the film")
        if why:
            bad.append({"start": c["start"], "end": c["end"], "clips": c.get("clips", []), "cue": c["id"],
                        "text": c["text"], "why": ", ".join(why)})
    out.append(check("caption_timing", not bad, "video-captions", value=len(bad), threshold=0, events=bad,
                     details="no overlapping, too short or out-of-film captions" if not bad else "fix the timing"))
    long_ = [{"start": c["start"], "end": c["end"], "clips": c.get("clips", []), "cue": c["id"], "text": c["text"]}
             for c in cues if cap_width(c["text"]) > max_chars or "\n" in c["text"]]
    out.append(check("caption_line_length", not long_, "video-captions", value=len(long_), threshold=0, events=long_,
                     details=f"every caption is one line of ≤ {max_chars:g} characters" if not long_ else
                     "shorten these or split them with ' / ' in review.md"))
    fast = [{"start": c["start"], "end": c["end"], "clips": c.get("clips", []), "cue": c["id"], "text": c["text"],
             "cps": round(cap_cps(c), 1)} for c in cues if cap_cps(c) > cps_warn]
    out.append(check("caption_reading_speed", True, "video-captions", warning=bool(fast), value=len(fast),
                     threshold=cps_warn, events=fast,
                     details=f"{len(fast)} caption(s) faster than {cps_warn:g} characters/s (kept in sync with the "
                     "voice; shorten in review.md if they read too fast)" if fast else "all captions readable"))
    cuts = timemap.cut_points(tl)
    cross = [{"start": c["start"], "end": c["end"], "clips": c.get("clips", []), "cue": c["id"], "text": c["text"]}
             for c in cues if any(c["start"] + 0.3 < x < c["end"] - 0.3 for x in cuts)]
    out.append(check("caption_cut_crossing", True, "video-captions", warning=bool(cross), value=len(cross),
                     events=cross, details=f"{len(cross)} caption(s) stay on screen across a picture cut "
                     "(normal when B-roll changes under the voice)"))
    corr_p = d / "corrections.json"
    items = read_json(corr_p, schema="caption-corrections")["items"] if corr_p.exists() else []
    total = max(1, sum(len(c["text"]) for c in cues))
    user = agent = 0
    for i in items:
        hist = i.get("history", [])
        before_user = next((h["text"] for h in reversed(hist) if h["by"] == "agent"), i["orig"]) if i["by"] == "user" else None
        if i["by"] == "user":
            user += changed_chars(before_user, i["text"])
            agent += changed_chars(i["orig"], before_user)
        else:
            agent += changed_chars(i["orig"], i["text"])
    rate = user / total
    out.append(check("caption_corrections", True, "video-transcribe", warning=rate > CER_WARN,
                     value=round(rate, 4), threshold=CER_WARN,
                     details=f"user corrected {user} of {total} characters ({rate:.1%}); the agent corrected "
                     f"{agent} before review. High rates mean the transcription needs a better glossary or model."))
    hits = avoid.find([(c["id"], c["text"]) for c in cues], avoid.load(ws.root))
    by_id = {c["id"]: c for c in cues}
    banned = [{"start": by_id[h["where"]]["start"], "end": by_id[h["where"]]["end"],
               "clips": by_id[h["where"]].get("clips", []), "cue": h["where"], "text": by_id[h["where"]]["text"],
               "why": f"「{h['term']}」" + (f" — {h['why']}" if h["why"] else "")} for h in hits]
    out.append(check("caption_avoid_terms", not banned, "video-captions", value=len(banned), threshold=0, events=banned,
                     details="no caption says a word from project.json avoid_terms" if not banned else
                     "these captions name what must never appear: rewrite or empty them in review.md "
                     "(the sound may need a cut or a bleep too — ask the user)"))
    dropped = data.get("dropped_corrections") or []
    out.append(check("caption_dropped_corrections", True, "video-captions", warning=bool(dropped), value=len(dropped),
                     details="all corrections still apply" if not dropped else
                     f"{len(dropped)} correction(s) no longer match the cut — re-check them in review.md"))
    return out


def captions_main(ws: Workspace) -> int:
    if not ws.timeline.exists():
        print("no .edit/timeline.json")
        return 2
    timeline = read_json(ws.timeline, schema="timeline")
    tl = timemap.normalize(copy.deepcopy(timeline))
    checks = caption_checks(ws, timeline, tl)
    passed = all(c["passed"] for c in checks)
    report = {"version": 1, "target": ".edit/captions/captions.srt", "mode": "captions",
              "timeline_revision": timeline.get("revision"),
              "measured_at": datetime.now(UTC).isoformat(timespec="seconds"), "passed": passed, "checks": checks}
    out = ws.qc_dir / "captions.json"
    write_json(out, report, schema="qc-report")
    print(f"{'PASSED' if passed else 'FAILED'}  captions → {os.path.relpath(out, ws.root)}")
    for c in checks:
        mark = "ok  " if c["passed"] and not c.get("warning") else ("warn" if c["passed"] else "FAIL")
        print(f"  {mark} {c['id']}: {c.get('details') or c.get('value')}")
        if not c["passed"] or c.get("warning"):
            for ev in c.get("events", [])[:8]:
                extra = f" {ev['cps']} c/s" if "cps" in ev else (f" ({ev['why']})" if "why" in ev else "")
                print(f"        {ev['cue']} {ev['start']:.1f}s 「{ev['text']}」{extra}")
    return 0 if passed else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", nargs="?")
    ap.add_argument("--root")
    ap.add_argument("--mode", choices=["roughcut", "preview", "final"])
    ap.add_argument("--captions", action="store_true", help="check .edit/captions/ instead of a render")
    args = ap.parse_args()

    ws = Workspace(args.root)
    if args.captions:
        return captions_main(ws)
    video = Path(args.video).resolve() if args.video else ws.render_dir / "roughcut.mp4"
    if not video.exists():
        print(f"{video} not found — render it first (video-render).")
        return 2
    side_path = video.with_suffix(".json")
    side = read_json(side_path, schema="render") if side_path.exists() else {}
    mode = args.mode or side.get("mode") or "roughcut"
    timeline = read_json(ws.timeline, schema="timeline") if ws.timeline.exists() else None
    tl = timemap.normalize(copy.deepcopy(timeline)) if timeline else None

    info = probe.ffprobe(video)
    v = probe.first_stream(info, "video") or {}
    a = probe.first_stream(info, "audio")
    fps = probe.rate(v.get("avg_frame_rate") or v.get("r_frame_rate") or "0/1") or float(side.get("fps") or 30)
    vdur = float(v.get("duration") or probe.duration(info))
    frames = int(v.get("nb_frames") or round(vdur * fps))
    checks = []

    # -- up to date: the render shows the timeline as it is now
    if timeline is not None and side:
        rev_now, rev_r = timeline.get("revision"), side.get("timeline_revision")
        checks.append(check("up_to_date", rev_now == rev_r, "video-render", value=rev_r, threshold=rev_now,
                            details="render matches the current timeline revision" if rev_now == rev_r
                            else f"render shows revision {rev_r}, timeline is at {rev_now}: render again"))
        if mode != "roughcut":
            checks.append(graphics_check(ws, timeline, side))

    # -- duration against the timeline (±1 frame)
    if tl is not None:
        want = round(tl["settings"]["duration"] * fps)
        checks.append(check("duration", abs(frames - want) <= 1, "video-render", value=frames, threshold=want,
                            details=f"{frames} frames ({vdur:.3f} s) vs timeline {want} frames "
                                    f"({tl['settings']['duration']:.3f} s), ±1 frame allowed"))
    else:
        checks.append(check("duration", True, "video-render", skipped=True, details="no timeline.json to compare"))

    # -- resolution / frame rate
    if side:
        want_w, want_h, want_fps = side["width"], side["height"], float(side["fps"])
    elif tl is not None:
        want_w, want_h, want_fps = tl["settings"]["width"], tl["settings"]["height"], float(tl["settings"]["fps"])
    else:
        want_w = want_h = want_fps = None
    if want_w:
        ok = (v.get("width"), v.get("height")) == (want_w, want_h)
        checks.append(check("resolution", ok, "video-render", value=f"{v.get('width')}x{v.get('height')}",
                            threshold=f"{want_w}x{want_h}"))
        checks.append(check("frame_rate", abs(fps - want_fps) < 0.01, "video-render", value=round(fps, 3),
                            threshold=want_fps))

    # -- sound present and as long as the picture
    if a is None:
        checks.append(check("audio_stream", False, "video-render", details="the render has no audio stream"))
    else:
        adur = float(a.get("duration") or vdur)
        checks.append(check("audio_stream", abs(adur - vdur) <= AV_SYNC_TOL, "video-render",
                            value=round(adur, 3), threshold=round(vdur, 3),
                            details=f"audio {adur:.3f} s vs video {vdur:.3f} s (±{AV_SYNC_TOL} s)"))

    # -- black and frozen picture
    burn = side.get("burnin") or {}
    try:
        log = scan_picture(video, int(burn.get("top", 0)), int(burn.get("bottom", 0)), int(v.get("height") or 0))
    except RuntimeError as ex:
        print(f"could not decode {video.name}: {ex}")
        return 2
    blacks, freezes = parse_events(log, vdur)
    spans = side.get("spans") or ([{"start": s["start"], "end": s["end"], "clip": s["clip"]}
                                   for s in timemap.picture_spans(tl)] if tl else [])
    allowed = side.get("intentional_black") or []
    bad_black = []
    for ev in blacks:
        extra = subtract(ev, allowed)
        if extra >= BLACK_MIN:
            bad_black.append({"start": round(ev[0], 3), "end": round(ev[1], 3), "clips": clips_in(spans, *ev)})
    checks.append(check("black_frames", not bad_black, "vlog-director", value=len(bad_black), threshold=0,
                        events=bad_black,
                        details="no unintended black" if not bad_black else
                        "black picture not marked as a gap or dip-to-black: replace or trim these clips"))
    bad_freeze = [{"start": round(s, 3), "end": round(e, 3), "clips": clips_in(spans, s, e)} for s, e in freezes]
    checks.append(check("freeze_frames", not bad_freeze, "vlog-director", value=len(bad_freeze), threshold=0,
                        events=bad_freeze,
                        details=f"no picture frozen for ≥ {FREEZE_MIN:g} s" if not bad_freeze else
                        "picture does not change: a still source, a clip running past its media's end, "
                        "or a decode problem"))

    # -- speech cut mid-word (needs video-transcribe's word timings)
    words_by_media, have_tr = {}, False
    for c in (tl or {}).get("clips", []):
        tp = ws.analysis(c["media"]) / "transcript.json"
        if c["media"] not in words_by_media and tp.exists():
            have_tr = True
            words_by_media[c["media"]] = [w for seg in read_json(tp).get("segments", []) for w in seg.get("words", [])]
    if tl is not None and have_tr:
        cuts = speech_cuts(tl, words_by_media)
        checks.append(check("speech_cut", not cuts, "vlog-director", value=len(cuts), threshold=0, events=cuts,
                            details="no word cut off or faded at a cut" if not cuts else
                            "words fall inside a cut or crossfade: move the in/out point to a pause, "
                            "shorten the transition, or use a J/L cut"))
    else:
        checks.append(check("speech_cut", True, "vlog-director", skipped=True,
                            details="no transcripts (video-transcribe) to check word boundaries"))

    if a is not None:
        mix_side = ws.edit / "audio" / "mix.json"
        checks += sound_checks(video, mode, tl, side, read_json(mix_side) if mix_side.exists() else None)
    for cid, (owner, what) in LATER.items():
        checks.append(check(cid, True, owner, skipped=True, details=f"not measured in {mode}: {what}"))

    passed = all(c["passed"] for c in checks)
    report = {"version": 1, "target": os.path.relpath(video, ws.root), "mode": mode,
              "timeline_revision": side.get("timeline_revision") if side else (timeline or {}).get("revision"),
              "measured_at": datetime.now(UTC).isoformat(timespec="seconds"), "passed": passed, "checks": checks}
    out = ws.qc_dir / f"{video.stem}.json"
    write_json(out, report, schema="qc-report")

    print(f"{'PASSED' if passed else 'FAILED'}  {report['target']} ({mode}) → {os.path.relpath(out, ws.root)}")
    for c in checks:
        if c.get("skipped"):
            continue
        mark = "ok  " if c["passed"] else "FAIL"
        print(f"  {mark} {c['id']}: {c.get('details') or c.get('value')}")
        for ev in c.get("events", [])[:10]:
            word = f"  「{ev['word']}」 at clip {ev['edge']}" if ev.get("word") else ""
            print(f"        {ev['start']:.2f}–{ev['end']:.2f}s  clips {', '.join(ev['clips']) or '(none)'}{word}")
    skipped = [c["id"] for c in checks if c.get("skipped")]
    if skipped:
        print(f"  not measured in {mode}: {', '.join(skipped)}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
