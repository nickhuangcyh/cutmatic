# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "numpy>=1.26"]
# ///
"""Render `.edit/timeline.json` to a video.

    uv run scripts/render.py --roughcut [--root DIR] [--jobs N] [--no-burnin] [--out PATH]

Rough cut (review gate 2): proxies, original sound only, 720p, with the scene, clip and
timecodes burned in so the user can point at moments ("S03, the second shot").
Output: `.edit/render/roughcut.mp4` plus `roughcut.json` (what it contains, for
video-qc). Preview/final modes (colour, music, captions, graphics) come in Phase 2.

How it works: the output is split into picture spans (which source is visible when,
overlays included), each span is rendered once to a cached segment, and the segments
are joined without re-encoding. Sound is rendered per clip window (J/L cuts, speed,
gain) and mixed sample-exactly. A revision that changes three clips re-renders three
spans, so verbal rough-cut edits come back fast.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import subprocess
import sys
import wave
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit import assets, ffmpeg, fonts, probe, timemap  # noqa: E402
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace, short_id  # noqa: E402

RENDER_VERSION = 3           # part of the segment cache key; bump when segment output changes
SR = 48000
ROUGH_MAX_H = 720
EDGE_FADE = 0.012            # s, fade at every sound edge so cuts don't click
BAND = 0.075                 # burn-in band height as a fraction of the frame


# ------------------------------------------------------------------ planning (pure)

def even(n: float) -> int:
    return max(2, int(n / 2 + 0.5) * 2)


def output_size(settings: dict, mode: str) -> tuple[int, int]:
    w, h = int(settings["width"]), int(settings["height"])
    if mode == "roughcut" and h > ROUGH_MAX_H:
        w, h = even(w * ROUGH_MAX_H / h), ROUGH_MAX_H
    return even(w), even(h)


def frame_spans(spans: list[dict], fps: float) -> list[dict]:
    """Snap span edges to frames so segment lengths add up exactly to the total."""
    out = []
    for s in spans:
        fa, fb = round(s["start"] * fps), round(s["end"] * fps)
        if fb > fa:
            out.append({**s, "f0": fa, "frames": fb - fa})
    return out


def intentional_black(timeline: dict, spans: list[dict]) -> list[list[float]]:
    rng = [[s["start"], s["end"]] for s in spans if s["clip"] is None]
    for c in timeline["clips"]:
        tr = c.get("transition_in") or {}
        if c.get("track", "main") == "main" and tr.get("type") == "dip_black" and tr.get("duration"):
            d = tr["duration"]
            rng.append([max(0.0, c["at"] - d / 2), c["at"] + d / 2])
    return sorted(rng)


def sound_fades(timeline: dict) -> dict[str, tuple[float, float]]:
    """Per clip: (fade-in, fade-out) seconds. Transition overlaps become crossfades."""
    fades = {c["id"]: (EDGE_FADE, EDGE_FADE) for c in timeline["clips"]}
    main = [c for c in timeline["clips"] if c.get("track", "main") == "main"]
    for prev, cur in zip(main, main[1:]):
        overlap = prev["at"] + timemap.clip_duration(prev) - cur["at"]
        if overlap > EDGE_FADE:
            fades[prev["id"]] = (fades[prev["id"]][0], overlap)
            fades[cur["id"]] = (overlap, fades[cur["id"]][1])
    return fades


def lanes_mix(windows: list[tuple[int, Path]], total: int, out: Path, block: int = SR * 10) -> int:
    """Sum 48 kHz stereo s16 WAVs placed at sample offsets into one WAV of `total` samples.

    Works block by block, so a 60-minute timeline never sits in memory. Returns the
    number of clipped samples (sums that overflowed 16 bits).
    """
    import numpy as np

    readers = []
    for start, path in sorted(windows):
        w = wave.open(str(path), "rb")
        readers.append([start, start + w.getnframes(), w])
    clipped = 0
    with wave.open(str(out), "wb") as o:
        o.setnchannels(2)
        o.setsampwidth(2)
        o.setframerate(SR)
        for b0 in range(0, total, block):
            b1 = min(total, b0 + block)
            acc = np.zeros((b1 - b0, 2), dtype=np.int32)
            for r in readers:
                s, e, w = r
                if e <= b0 or s >= b1:
                    continue
                lo, hi = max(s, b0), min(e, b1)
                w.setpos(lo - s)
                data = np.frombuffer(w.readframes(hi - lo), dtype="<i2").reshape(-1, 2)
                acc[lo - b0:lo - b0 + len(data)] += data
            over = (acc > 32767) | (acc < -32768)
            clipped += int(over.sum())
            o.writeframes(np.clip(acc, -32768, 32767).astype("<i2").tobytes())
    for _, _, w in readers:
        w.close()
    return clipped


# ------------------------------------------------------------------ ffmpeg helpers

def encoder_args(height: int) -> list[str]:
    if "h264_videotoolbox" in encoders():
        return ["-c:v", "h264_videotoolbox", "-b:v", "4M" if height <= 720 else "10M", "-allow_sw", "1"]
    return ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23"]


_ENC: set[str] | None = None


def encoders() -> set[str]:
    global _ENC
    if _ENC is None:
        out = subprocess.run([ffmpeg.require("ffmpeg"), "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
        _ENC = {ln.split()[1] for ln in out.splitlines() if len(ln.split()) > 1 and ln.startswith(" V")}
    return _ENC


def fps_arg(fps: float) -> str:
    """29.97 -> 30000/1001 so long renders don't drift."""
    for base in (24, 30, 60, 120):
        if abs(fps - base * 1000 / 1001) < 0.01:
            return f"{base * 1000}/1001"
    return f"{fps:g}"


def fmt_tc(t: float) -> str:
    h, rem = divmod(max(t, 0.0), 3600)
    m, s = divmod(rem, 60)
    return f"{int(h):d}:{int(m):02d}:{s:04.1f}" if h else f"{int(m):02d}:{s:04.1f}"


def clean(text: str) -> str:
    # drawtext expands %{...}; a lone % or a backslash would break the text file
    return text.replace("\\", "/").replace("%", "％").replace("\n", " ")


def src_timecode(src_in: float, speed: float) -> str:
    """drawtext text for the running source time MM:SS.s; `t` (output time) is scaled by speed."""
    v = f"(t*{speed:g}+{src_in:.3f})"
    return (f"%{{eif:floor({v}/60):d:2}}:%{{eif:floor(mod({v},60)):d:2}}"
            f".%{{eif:floor(mod({v}*10,10)):d}}")


def burnin_filters(span: dict, label: str, w: int, h: int, font: str | None, workdir: Path, key: str) -> list[str]:
    band = max(24, round(h * BAND))
    size = max(14, round(band * 0.62))
    top = workdir / f"{key}.top.txt"
    bot = workdir / f"{key}.bot.txt"
    src = f"  src {src_timecode(span['src_in'], span['speed'])}" if span["clip"] else ""
    top.write_text(clean(label) + src, encoding="utf-8")
    bot.write_text(f"%{{pts:hms:{span['f0_time']:.3f}}}", encoding="utf-8")
    ff = f":fontfile='{font}'" if font else ""
    common = f"fontsize={size}:fontcolor=white:box=1:boxcolor=black@0.65:boxborderw=6{ff}"
    return [
        f"drawbox=x=0:y=0:w=iw:h={band}:color=black@0.45:t=fill",
        f"drawtext=textfile='{top.name}':x=10:y=({band}-th)/2:{common}",
        f"drawbox=x=0:y=ih-{band}:w=iw:h={band}:color=black@0.45:t=fill",
        f"drawtext=textfile='{bot.name}':x=w-tw-12:y=h-{band}+({band}-th)/2:{common}",
    ]


def render_segment(span: dict, src: str | None, w: int, h: int, fps: float, burn: list[str] | None,
                   out: Path, workdir: Path) -> None:
    n = span["frames"]
    if src is None:
        inp = ["-f", "lavfi", "-i", f"color=c=black:s={w}x{h}:r={fps_arg(fps)}"]
        chain = ["format=yuv420p"]
    else:
        inp = ["-ss", f"{max(span['src_in'], 0.0):.4f}", "-i", src]
        chain = [f"setpts=(PTS-STARTPTS)/{span['speed']}", f"fps={fps_arg(fps)}",
                 f"scale={w}:{h}:force_original_aspect_ratio=decrease:flags=bicubic:out_color_matrix=bt709:out_range=tv",
                 f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2", "setsar=1", "format=yuv420p",
                 "tpad=stop=-1:stop_mode=clone"]          # source shorter than asked: hold the last frame
    chain += burn or []
    cmd = [ffmpeg.require("ffmpeg"), "-hide_banner", "-nostdin", "-y", "-loglevel", "error", *inp,
           "-an", "-sn", "-dn", "-vf", ",".join(chain), "-frames:v", str(n), "-r", fps_arg(fps),
           *encoder_args(h), "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709",
           "-color_trc", "bt709", "-color_range", "tv", "-video_track_timescale", "90000", str(out.name)]
    tmp = out.with_suffix(".part.mp4")
    cmd[-1] = tmp.name
    r = subprocess.run(cmd, cwd=workdir, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"segment {span.get('clip')} @ {span['start']:.2f}s failed: {r.stderr.strip()[-400:]}")
    os.replace(tmp, out)


def render_window(win: timemap.AudioWindow, src: str, src_dur: float, gain_db: float,
                  fade: tuple[float, float], out: Path) -> bool:
    """Cut one clip's sound window to a 48 kHz stereo WAV (output-time length)."""
    s_in, s_out = win.src_in, min(win.src_out, src_dur) if src_dur else win.src_out
    if s_out - max(s_in, 0.0) <= 0.01:
        return False
    lead = max(0.0, -s_in) / win.speed                   # j-cut reaching before the source starts
    length = (s_out - max(s_in, 0.0)) / win.speed
    af = []
    if abs(win.speed - 1.0) > 1e-3:
        af.append(f"atempo={win.speed}")
    af += [f"aresample={SR}", "aformat=sample_fmts=s16:channel_layouts=stereo",
           f"afade=t=in:st=0:d={min(fade[0], length / 2):.4f}",
           f"afade=t=out:st={max(0.0, length - min(fade[1], length / 2)):.4f}:d={min(fade[1], length / 2):.4f}"]
    if gain_db:
        af.append(f"volume={gain_db}dB")
    if lead > 0:
        af.append(f"adelay={int(lead * 1000)}:all=1")
    tmp = out.with_suffix(".part.wav")
    r = subprocess.run([ffmpeg.require("ffmpeg"), "-hide_banner", "-nostdin", "-y", "-loglevel", "error",
                        "-ss", f"{max(s_in, 0.0):.4f}", "-t", f"{s_out - max(s_in, 0.0):.4f}", "-i", src,
                        "-vn", "-af", ",".join(af), "-c:a", "pcm_s16le", "-ar", str(SR), "-ac", "2", str(tmp)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"sound of {win.clip_id} failed: {r.stderr.strip()[-400:]}")
    os.replace(tmp, out)
    return True


# ------------------------------------------------------------------ main

def key_of(*parts) -> str:
    return hashlib.sha1(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:16]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--roughcut", action="store_true", help="review gate 2: proxies, original sound, burn-in")
    mode.add_argument("--preview", action="store_true", help="(Phase 2) colour, music, captions")
    mode.add_argument("--final", action="store_true", help="(Phase 2) full quality")
    ap.add_argument("--no-burnin", action="store_true", help="rough cut without scene/timecode text")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--out", help="output video path (default .edit/render/<mode>.mp4)")
    args = ap.parse_args()
    if not args.roughcut:
        print("Preview and final renders arrive with Phase 2 (captions, music, colour). Use --roughcut for now.")
        return 2

    ws = Workspace(args.root)
    if not ws.timeline.exists():
        print("No .edit/timeline.json — the director writes it (vlog-director) before anything can be rendered.")
        return 1
    timeline = read_json(ws.timeline, schema="timeline")
    tl = timemap.normalize(copy.deepcopy(timeline))
    index = assets.load_media(ws)          # footage + generated assets (route maps, …)
    missing = sorted({c["media"] for c in tl["clips"] if c["media"] not in index})
    if missing:
        print(f"timeline uses media not in .edit/media/index.json or .edit/assets/index.json: "
              f"{', '.join(missing)} — run video-ingest (footage) or the skill that makes that asset.")
        return 1

    m = "roughcut"
    st = tl["settings"]
    fps = float(st["fps"])
    w, h = output_size(st, m)
    total_frames = round(st["duration"] * fps)
    if total_frames <= 0:
        print("timeline is empty.")
        return 1
    scenes = {s["id"]: s for s in tl.get("scenes", [])}
    clips = {c["id"]: c for c in tl["clips"]}
    font = fonts.any_font()
    burn_ok = not args.no_burnin and not ffmpeg.missing_filters(["drawtext"])
    warnings = []
    if not args.no_burnin and not burn_ok:
        warnings.append("ffmpeg has no drawtext filter: rendered without burn-in. " + ffmpeg.INSTALL_HINT.get(sys.platform, ""))
    elif burn_ok and not fonts.cjk_font():
        warnings.append("no Chinese font found: burn-in shows scene ids only (set EDITKIT_FONT to a .ttc/.ttf)")

    def source_for(mid: str) -> str:
        e = index[mid]
        p = ws.root / (e.get("proxy") or e["path"])
        return str(p if p.exists() else ws.root / e["path"])

    def label_for(span: dict) -> str:
        if span["clip"] is None:
            return "(gap)"
        c = clips[span["clip"]]
        sc = scenes.get(c.get("scene", ""), {})
        title = sc.get("title", "") if fonts.cjk_font() else ""
        head = f"{c.get('scene', '')} {title}".strip()
        return f"{head}  |  {c['id']}  {short_id(c['media'])}" if head else f"{c['id']}  {short_id(c['media'])}"

    cache = ws.edit / "cache" / "render" / m
    cache.mkdir(parents=True, exist_ok=True)
    spans = frame_spans(timemap.picture_spans(tl), fps)
    for s in spans:
        s["f0_time"] = s["f0"] / fps

    # ---- picture
    jobs, seg_paths = [], []
    for s in spans:
        src = source_for(s["media"]) if s["clip"] else None
        label = label_for(s) if burn_ok else ""
        fp = index[s["media"]].get("fingerprint") if s["clip"] else None
        k = key_of(RENDER_VERSION, m, src, fp, round(s["src_in"], 4), s["frames"], s["speed"], w, h, fps,
                   label, round(s["f0_time"], 4), burn_ok, font, sorted(encoders() & {"h264_videotoolbox"}))
        out = cache / f"v-{k}.mp4"
        seg_paths.append(out)
        if not out.exists():
            jobs.append((s, src, label, k, out))
    print(f"{len(spans)} picture spans, {len(spans) - len(jobs)} cached, rendering {len(jobs)}…", file=sys.stderr)

    def do_seg(job):
        s, src, label, k, out = job
        burn = burnin_filters(s, label, w, h, font, cache, k) if burn_ok else None
        render_segment(s, src, w, h, fps, burn, out, cache)

    errors = []
    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        for fut in [pool.submit(do_seg, j) for j in jobs]:
            try:
                fut.result()
            except Exception as ex:  # noqa: BLE001
                errors.append(str(ex))
    if errors:
        print("\n".join(errors[:10]))
        return 1

    # ---- sound
    fades = sound_fades(tl)
    win_jobs, placed = [], []
    for win in timemap.audio_windows(tl):
        e = index[win.media]
        if not e.get("audio"):
            continue
        src = str(ws.root / e["path"])                    # original sound, not the proxy's 128k AAC
        gain = float((clips[win.clip_id].get("audio") or {}).get("gain_db", 0.0))
        k = key_of(RENDER_VERSION, "a", src, e.get("fingerprint"), win.src_in, win.src_out, win.speed, gain,
                   fades[win.clip_id])
        out = cache / f"a-{k}.wav"
        start = round(win.out_at * SR)
        if start < 0:
            warnings.append(f"{win.clip_id}: sound starts before 0 (j_cut too long); trimmed")
        win_jobs.append((win, src, e.get("duration") or 0.0, gain, fades[win.clip_id], out, start))

    def do_win(job):
        win, src, dur, gain, fade, out, start = job
        if out.exists() or render_window(win, src, dur, gain, fade, out):
            return (max(start, 0), out)
        return None

    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        for r in pool.map(do_win, win_jobs):
            if r:
                placed.append(r)
    total_samples = round(total_frames / fps * SR)
    mix = cache / "mix.wav"
    clipped = lanes_mix(placed, total_samples, mix)
    if clipped:
        warnings.append(f"{clipped} sound samples clipped where clips overlap (lower audio.gain_db on J/L cuts)")

    # ---- join
    out_path = Path(args.out) if args.out else ws.render_dir / f"{m}.mp4"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lst = cache / "concat.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in seg_paths), encoding="utf-8")
    tmp = out_path.with_name(out_path.stem + ".part.mp4")
    r = subprocess.run([ffmpeg.require("ffmpeg"), "-hide_banner", "-nostdin", "-y", "-loglevel", "error",
                        "-f", "concat", "-safe", "0", "-i", lst.name, "-i", mix.name,
                        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
                        "-movflags", "+faststart", "-t", f"{total_frames / fps:.6f}", str(tmp.resolve())],
                       cwd=cache, capture_output=True, text=True)
    if r.returncode != 0:
        print(f"joining segments failed: {r.stderr.strip()[-600:]}")
        return 1
    os.replace(tmp, out_path)

    info = probe.ffprobe(out_path)
    v = probe.first_stream(info, "video") or {}
    got_frames = int(v.get("nb_frames") or round(probe.duration(info) * fps))
    band = max(24, round(h * BAND)) if burn_ok else 0
    side = {
        "version": 1, "mode": m, "file": os.path.relpath(out_path, ws.root),
        "timeline_revision": timeline.get("revision"),
        "rendered_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "width": w, "height": h, "fps": fps, "frames": got_frames,
        "duration": round(got_frames / fps, 4),
        "burnin": {"top": band, "bottom": band},
        "intentional_black": intentional_black(tl, [s for s in spans]),
        "spans": [{"start": round(s["f0"] / fps, 4), "end": round((s["f0"] + s["frames"]) / fps, 4),
                   "clip": s["clip"], "scene": clips[s["clip"]].get("scene") if s["clip"] else None} for s in spans],
        "warnings": warnings,
    }
    write_json(out_path.with_suffix(".json"), side, schema="render")

    print(f"\n{side['file']}: {fmt_tc(side['duration'])} ({got_frames} frames, {w}x{h} @ {fps:g} fps), "
          f"timeline revision {timeline.get('revision', '–')}")
    if got_frames != total_frames:
        print(f"  frame count {got_frames} differs from the timeline's {total_frames} — run video-qc")
    for wmsg in warnings:
        print(f"  warning: {wmsg}")
    print("Next: run video-qc on it before showing it to the user.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
