# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "numpy>=1.26"]
# ///
"""Render `.edit/timeline.json` to a video.

    uv run scripts/render.py --roughcut [--root DIR] [--jobs N] [--no-burnin] [--out PATH]
    uv run scripts/render.py --preview  [--root DIR] [--jobs N] [--out PATH] [--force]
    uv run scripts/render.py --final    [--root DIR] [--jobs N] [--out PATH] [--force]

Rough cut (review gate 2): proxies, original sound only, 720p, with the scene, clip and
timecodes burned in so the user can point at moments ("S03, the second shot").
Preview (gate 4) and final: the original footage (1080p for the preview, full size for
the final), video-motion-graphics' cards drawn in, audio-master's mix, and the locked
captions as a switchable subtitle track.
Output: `.edit/render/<mode>.mp4` plus `<mode>.json` (what it contains, for video-qc).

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
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit import assets, ffmpeg, fonts, lock, overlays, probe, timemap  # noqa: E402
from editkit.audio import SR, audio_key, lanes_mix, render_window, sound_fades  # noqa: E402
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace, short_id  # noqa: E402

RENDER_VERSION = 4           # part of the segment cache key; bump when segment output changes
MAX_H = {"roughcut": 720, "preview": 1080, "final": None}
BAND = 0.075                 # burn-in band height as a fraction of the frame
LANG3 = {"zh": "chi", "en": "eng", "ja": "jpn", "ko": "kor", "fr": "fre", "de": "ger", "es": "spa"}


# ------------------------------------------------------------------ planning (pure)

def even(n: float) -> int:
    return max(2, int(n / 2 + 0.5) * 2)


def output_size(settings: dict, mode: str) -> tuple[int, int]:
    w, h = int(settings["width"]), int(settings["height"])
    cap = MAX_H[mode]
    if cap and h > cap:
        w, h = even(w * cap / h), cap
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


# ------------------------------------------------------------------ ffmpeg helpers

def encoder_args(height: int, mode: str = "roughcut") -> list[str]:
    if "h264_videotoolbox" in encoders():
        rate = "4M" if height <= 720 else "12M" if height <= 1080 else "45M"
        return ["-c:v", "h264_videotoolbox", "-b:v", rate, "-allow_sw", "1"]
    return ["-c:v", "libx264", "-preset", "veryfast" if mode != "final" else "medium",
            "-crf", "23" if mode == "roughcut" else "18"]


# ------------------------------------------------------------------ disk space (pure, but for disk_usage)

AUDIO_BPS = {"roughcut": 160_000, "preview": 320_000, "final": 320_000}
DISK_MARGIN = 1.15           # headroom over the estimate: libx264's rate varies with the picture


def video_bps(height: int, mode: str) -> int:
    """About what the encoder writes per second: the hardware rates of encoder_args; libx264 at
    CRF 18 lands near them (a real 23-min 4K final was 7.8 GB ≈ 45 Mbit/s)."""
    return 4_000_000 if height <= 720 else 12_000_000 if height <= 1080 else 45_000_000


def space_needed(new_seconds: float, total_seconds: float, height: int, mode: str) -> int:
    """Bytes a render writes: the segments still to render, then the joined file (a second copy of the
    picture, written next to the old render before it replaces it)."""
    v, a = video_bps(height, mode), AUDIO_BPS[mode]
    return int(((new_seconds + total_seconds) * v + total_seconds * a) / 8 * DISK_MARGIN)


def size_of(p: Path) -> int:
    if p.is_file():
        return p.stat().st_size
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) if p.is_dir() else 0


def deletable(ws: Workspace, mode: str, keep: set[Path]) -> list[tuple[Path, int, str]]:
    """What can go without losing work: other modes' segment caches, this mode's segments the
    current cut no longer uses, half-written renders and old renders (all can be made again)."""
    out = []
    root = ws.edit / "cache" / "render"
    if root.is_dir():
        for d in sorted(root.iterdir()):
            if d.is_dir() and d.name != mode:
                out.append((d, size_of(d), f"segment cache of the {d.name} renders"))
        stale = [f for f in sorted((root / mode).glob("v-*.mp4")) if f not in keep]
        if stale:
            out.append((root / mode / "v-*.mp4", sum(size_of(f) for f in stale),
                        f"{len(stale)} {mode} segments the current cut no longer uses (not the {len(keep)} it uses)"))
    if ws.render_dir.is_dir():
        for f in sorted(ws.render_dir.glob("*.mp4")):
            why = ("a half-written render" if f.name.endswith(".part.mp4") else
                   f"the previous {mode} (this render replaces it)" if f.name == f"{mode}.mp4" else "an older render")
            out.append((f, size_of(f), why))
    return [x for x in out if x[1] > 0]


def disk_problem(ws: Workspace, mode: str, need: int, keep: set[Path]) -> str | None:
    """None when the disk holding .edit/render/ has room for `need` bytes, else what to tell the user."""
    where = ws.render_dir
    while not where.exists() and where != where.parent:
        where = where.parent
    free = shutil.disk_usage(where).free
    if free >= need:
        return None
    gb = 1024 ** 3
    lines = [f"Not enough disk space for the {mode} render: about {need / gb:.1f} GB needed (segments + the "
             f"joined file), {free / gb:.1f} GB free on the disk of {os.path.relpath(ws.render_dir, ws.root)}/.",
             "Safe to delete (all can be rendered again):"]
    lines += [f"  {os.path.relpath(p, ws.root)}  {n / gb:.1f} GB — {why}" for p, n, why in deletable(ws, mode, keep)]
    if len(lines) == 2:
        lines.append("  nothing in .edit/ — free space elsewhere on that disk")
    lines.append("Ask the user before deleting anything, then render again (or --force to try anyway).")
    return "\n".join(lines)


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


def card_filters(cards: list[tuple[str, int]], w: int, h: int, fps: float) -> list[str]:
    """filter_complex parts laying cards (inputs 1…) over [base]; ends in [v]. A card's first
    frame d is relative to the segment: trimmed when it began earlier, delayed (in whole
    frames, so it lands exactly) when it starts later."""
    parts, last = [], "base"
    for i, (_, d) in enumerate(cards, 1):
        move = f"trim=start_frame={-d},setpts=PTS-STARTPTS" if d < 0 else f"setpts=PTS-STARTPTS+{d}"
        parts.append(f"[{i}:v]fps={fps_arg(fps)},{move},scale={w}:{h}:flags=bicubic,format=yuva444p[g{i}]")
        parts.append(f"[{last}][g{i}]overlay=eof_action=pass:format=auto[o{i}]")
        last = f"o{i}"
    parts.append(f"[{last}]format=yuv420p[v]")
    return parts


def render_segment(span: dict, src: str | None, w: int, h: int, fps: float, burn: list[str] | None,
                   out: Path, workdir: Path, mode: str = "roughcut", cards: list[tuple[str, int]] | None = None) -> None:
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
    if cards:
        for path, _ in cards:
            inp += ["-i", path]
        graph = [f"[0:v]{','.join(chain)}[base]", *card_filters(cards, w, h, fps)]
        pic = ["-filter_complex", ";".join(graph), "-map", "[v]"]
    else:
        pic = ["-vf", ",".join(chain)]
    cmd = [ffmpeg.require("ffmpeg"), "-hide_banner", "-nostdin", "-y", "-loglevel", "error", *inp,
           "-an", "-sn", "-dn", *pic, "-frames:v", str(n), "-r", fps_arg(fps),
           *encoder_args(h, mode), "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709",
           "-color_trc", "bt709", "-color_range", "tv", "-video_track_timescale", "90000", str(out.name)]
    tmp = out.with_suffix(".part.mp4")
    cmd[-1] = tmp.name
    r = subprocess.run(cmd, cwd=workdir, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"segment {span.get('clip')} @ {span['start']:.2f}s failed: {r.stderr.strip()[-400:]}")
    os.replace(tmp, out)


# ------------------------------------------------------------------ main

def key_of(*parts) -> str:
    return hashlib.sha1(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:16]


def segment_key(mode: str, src: str | None, fp: str | None, span: dict, w: int, h: int, fps: float, label: str,
                burn_ok: bool, font: str | None, cards: list[tuple[str, int]]) -> str:
    """Cache key of one picture span: everything its pixels depend on. Where it sits in the film
    counts only when the timecode is burned in; otherwise a clip made longer near the start would
    render everything after it again."""
    return key_of(RENDER_VERSION, mode, src, fp, round(span["src_in"], 4), span["frames"], span["speed"], w, h, fps,
                  label, round(span["f0_time"], 4) if burn_ok else None, burn_ok, font if burn_ok else None,
                  sorted(encoders() & {"h264_videotoolbox"}), [(Path(p).name, d) for p, d in cards])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--roughcut", action="store_true", help="review gate 2: proxies, original sound, burn-in")
    mode.add_argument("--preview", action="store_true", help="review gate 4: original footage at 1080p, the mix, captions")
    mode.add_argument("--final", action="store_true", help="full size, the mix, captions")
    ap.add_argument("--no-burnin", action="store_true", help="rough cut without scene/timecode text")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--out", help="output video path (default .edit/render/<mode>.mp4)")
    ap.add_argument("--force", action="store_true", help="render even when the disk looks too full")
    args = ap.parse_args()
    m = "roughcut" if args.roughcut else "preview" if args.preview else "final"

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

    mix, cards_on = None, []
    if m != "roughcut":
        mix, why = current_mix(ws, timeline, tl)
        if why:
            print(why)
            return 1
        why = overlays.stale_reason(ws, timeline)
        if why:
            print(f"Cards: {why}.")
            return 1
        cards_on = [o for o in timeline.get("overlays") or [] if o.get("file")]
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
    burn_ok = m == "roughcut" and not args.no_burnin and not ffmpeg.missing_filters(["drawtext"])
    warnings = []
    if m == "roughcut" and not args.no_burnin and not burn_ok:
        warnings.append("ffmpeg has no drawtext filter: rendered without burn-in. " + ffmpeg.INSTALL_HINT.get(sys.platform, ""))
    elif burn_ok and not fonts.cjk_font():
        warnings.append("no Chinese font found: burn-in shows scene ids only (set EDITKIT_FONT to a .ttc/.ttf)")

    graded_later = set()

    def source_for(mid: str) -> str:
        e = dict(index[mid])
        # media index `redacted`: {"path", "proxy"} — a copy with faces / plates pixelated
        # (same length and frame rate). Its picture replaces the original's everywhere;
        # the sound still comes from the original.
        red = e.get("redacted") or {}
        if red.get("path") and (ws.root / red["path"]).exists():
            e["path"] = red["path"]
            e["proxy"] = red.get("proxy") if red.get("proxy") and (ws.root / red["proxy"]).exists() else None
        if m != "roughcut":
            # original footage, unless it needs a colour transform the proxy already has
            # (HLG / log): that is video-color's job, until then the proxy stands in
            if (e.get("color") or {}).get("guess", "rec709") == "rec709" or not e.get("proxy"):
                return str(ws.root / e["path"])
            graded_later.add(mid)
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
    jobs, seg_paths, queued = [], [], set()
    for s in spans:
        src = source_for(s["media"]) if s["clip"] else None
        label = label_for(s) if burn_ok else ""
        fp = index[s["media"]].get("fingerprint") if s["clip"] else None
        if src and (index[s["media"]].get("redacted") or {}).get("path"):
            st = Path(src).stat()  # a redacted copy can be redone in place: key on the file itself
            fp = f"{fp}|{st.st_size}:{st.st_mtime_ns}"
        on = [(str((ws.root / f).resolve()), d) for f, d in overlays.span_cards(cards_on, s["f0"], s["frames"], fps)]
        k = segment_key(m, src, fp, s, w, h, fps, label, burn_ok, font, on)
        out = cache / f"v-{k}.mp4"
        seg_paths.append(out)
        if not out.exists() and out not in queued:      # the same picture twice (two equal gaps): render it once
            queued.add(out)
            jobs.append((s, src, label, k, out, on))
    if m != "roughcut" and not args.force:
        # a 23-min 4K final is ~8 GB and its segments as much again: stop before ffmpeg runs out of room
        need = space_needed(sum(j[0]["frames"] for j in jobs) / fps, total_frames / fps, h, m)
        why = disk_problem(ws, m, need, set(seg_paths))
        if why:
            print(why)
            return 1
    print(f"{len(spans)} picture spans, {len(spans) - len(jobs)} reused, rendering {len(jobs)}…", file=sys.stderr)

    def do_seg(job):
        s, src, label, k, out, on = job
        burn = burnin_filters(s, label, w, h, font, cache, k) if burn_ok else None
        render_segment(s, src, w, h, fps, burn, out, cache, m, on)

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

    if graded_later:
        warnings.append(f"{len(graded_later)} HLG/log clips use their tone-mapped proxy until video-color grades "
                        "them: " + ", ".join(sorted(short_id(x) for x in graded_later)[:8]))

    # ---- sound: the rough cut's original sound, or audio-master's mix
    if mix is not None:
        sound = ws.root / mix["file"]
    else:
        sound = rough_sound(ws, tl, index, clips, cache, total_frames / fps, args.jobs, warnings)

    # ---- join
    out_path = Path(args.out) if args.out else ws.render_dir / f"{m}.mp4"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lst = cache / "concat.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in seg_paths), encoding="utf-8")
    tmp = out_path.with_name(out_path.stem + ".part.mp4")
    srt = ws.captions_dir / "captions.srt"
    subs = m != "roughcut" and lock.is_locked(timeline, "captions") and srt.exists()
    cmd = [ffmpeg.require("ffmpeg"), "-hide_banner", "-nostdin", "-y", "-loglevel", "error",
           "-f", "concat", "-safe", "0", "-i", lst.name, "-i", str(sound.resolve())]
    if subs:
        cmd += ["-i", str(srt.resolve())]
    cmd += ["-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k" if m == "roughcut" else "320k"]
    if subs:
        lang = LANG3.get(str(read_json(ws.project).get("language", "") if ws.project.exists() else "")[:2].lower(), "und")
        cmd += ["-map", "2:s", "-c:s", "mov_text", "-metadata:s:s:0", f"language={lang}", "-disposition:s:0", "default"]
    cmd += ["-movflags", "+faststart", "-t", f"{total_frames / fps:.6f}", str(tmp.resolve())]
    r = subprocess.run(cmd, cwd=cache, capture_output=True, text=True)
    if r.returncode != 0:
        print(f"joining segments failed: {r.stderr.strip()[-600:]}")
        return 1
    os.replace(tmp, out_path)
    return finish(ws, timeline, tl, m, out_path, spans, clips, w, h, fps, burn_ok, total_frames, warnings,
                  mix, srt if subs else None, len(cards_on))


def current_mix(ws: Workspace, timeline: dict, tl: dict) -> tuple[dict | None, str | None]:
    """audio-master's mix for this timeline, or why there is none to use."""
    if not lock.is_locked(timeline, "captions"):
        return None, ("The preview and final come after review gate 3: the captions are not locked yet "
                      "(vlog-director lock.py captions).")
    side = ws.edit / "audio" / "mix.json"
    if not side.exists():
        return None, "No mix yet: run audio-master (scripts/mix.py) first — it makes .edit/audio/mix.wav."
    mix = read_json(side, schema="mix")
    if mix.get("audio_key") != audio_key(tl) or mix.get("timeline_revision") != timeline.get("revision"):
        return None, ("The mix is out of date (the timeline's sound or music changed since it was made): "
                      "run audio-master again.")
    if not (ws.root / mix["file"]).exists():
        return None, f"{mix['file']} is missing: run audio-master again."
    return mix, None


def rough_sound(ws: Workspace, tl: dict, index: dict, clips: dict, cache: Path, seconds: float, jobs: int,
                warnings: list[str]) -> Path:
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

    with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        placed = [r for r in pool.map(do_win, win_jobs) if r]
    mix = cache / "mix.wav"
    clipped = lanes_mix(placed, round(seconds * SR), mix)
    if clipped:
        warnings.append(f"{clipped} sound samples clipped where clips overlap (lower audio.gain_db on J/L cuts)")
    return mix


def finish(ws, timeline, tl, m, out_path, spans, clips, w, h, fps, burn_ok, total_frames, warnings, mix, srt,
           n_cards: int = 0) -> int:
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
        **({"audio_key": mix["audio_key"], "mix": mix["file"], "mix_made_at": mix.get("made_at", "")} if mix else {}),
        **({"captions": os.path.relpath(srt, ws.root)} if srt else {}),
        **({"overlays_key": overlays.overlays_key(timeline), "overlays": n_cards} if m != "roughcut" else {}),
    }
    write_json(out_path.with_suffix(".json"), side, schema="render")

    print(f"\n{side['file']}: {fmt_tc(side['duration'])} ({got_frames} frames, {w}x{h} @ {fps:g} fps), "
          f"timeline revision {timeline.get('revision', '–')}")
    if got_frames != total_frames:
        print(f"  frame count {got_frames} differs from the timeline's {total_frames} — run video-qc")
    for wmsg in warnings:
        print(f"  warning: {wmsg}")
    if srt:
        print(f"  captions: {os.path.relpath(srt, ws.root)} as a switchable subtitle track")
    if n_cards:
        print(f"  {n_cards} on-screen cards drawn in")
    print("Next: run video-qc on it before showing it to the user.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
