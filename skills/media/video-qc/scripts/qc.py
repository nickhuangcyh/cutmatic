# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22"]
# ///
"""Measure a render against the technical acceptance thresholds. Changes nothing.

    uv run scripts/qc.py [VIDEO] [--root DIR] [--mode roughcut|preview|final]

VIDEO defaults to `.edit/render/roughcut.mp4`. Reads the render's sidecar
(`<video>.json`, written by video-render) and `.edit/timeline.json`, measures, and
writes `.edit/qc/<video-name>.json`. Exit code 0 = passed, 1 = failed, 2 = could not run.

Every failed check names the skill that should fix it (`owner_skill`) and, where it
can, the timeline clips behind the problem, so the director can route the fix.
"""

from __future__ import annotations

import argparse
import copy
import os
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit import ffmpeg, probe, timemap  # noqa: E402
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace  # noqa: E402

BLACK_MIN = 0.25       # s; shorter black flashes are not reported
BLACK_PIX = 0.10       # pixel luma threshold (0–1) for "black"
BLACK_PIC = 0.98       # share of black pixels for a black frame
FREEZE_MIN = 2.0       # s of an unchanging picture
FREEZE_NOISE = 0.001   # freezedetect noise tolerance (≈ -60 dB)
AV_SYNC_TOL = 0.1      # s difference allowed between audio and video length

# Measured in later phases; listed so a roughcut report says what it did not check.
LATER = {
    "loudness": ("audio-master", "integrated loudness -14 LUFS ±1 (preview/final)"),
    "true_peak": ("audio-master", "true peak ≤ -1.0 dBTP (preview/final)"),
    "audio_clipping": ("audio-master", "no clipped samples (preview/final)"),
    "caption_cer": ("video-captions", "caption error rate < 2% (preview/final)"),
    "caption_readability": ("video-captions", "≤ 16 CJK chars per line, CPS ≤ 9 (preview/final)"),
    "color_match": ("video-color", "neighbouring shots ΔE2000 < 5 (preview/final)"),
}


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


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", nargs="?")
    ap.add_argument("--root")
    ap.add_argument("--mode", choices=["roughcut", "preview", "final"])
    args = ap.parse_args()

    ws = Workspace(args.root)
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
