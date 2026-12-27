# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22"]
# ///
"""Catalogue every footage file in a folder and make edit-friendly proxies.

    uv run scripts/ingest.py [--root DIR] [--no-proxy] [--jobs N] [--force]

Writes `.edit/media/index.json` (schema: references/schemas/media-index.schema.json)
and `.edit/proxies/<id>.mp4`. Never modifies the original files. Re-running is
cheap: files whose size and mtime are unchanged keep their entry and proxy; a changed
file (a voiceover recorded again under the same name) gets a new one.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit import ffmpeg, probe  # noqa: E402
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace, iter_footage, kind_of, media_id_for, pick_media  # noqa: E402

STD_FPS = [23.976, 24, 25, 29.97, 30, 48, 50, 59.94, 60, 100, 119.88, 120, 240]
PROXY_MAX_FPS = 30
LOG_MAX_SAT = 0.02      # median normalised SATAVG below which an image may be log
LOG_MAX_SPREAD = 0.30   # median (YHIGH - YLOW) / max below which an image may be log
NIGHT_MAX_LOW = 0.14    # shadows this close to video black (0.063) …
NIGHT_MIN_PEAK = 0.93   # … with lamps past legal white (0.919) in the same frame: log holds back both ends
ISO6709 = re.compile(r"([+-]\d+(?:\.\d+)?)([+-]\d+(?:\.\d+)?)([+-]\d+(?:\.\d+)?)?")
NAME_TIME = re.compile(r"(20\d{2})[-_]?(\d{2})[-_]?(\d{2})[-_ T]?(\d{2})[-_.]?(\d{2})[-_.]?(\d{2})")


# ---------------------------------------------------------------- metadata

def tags_of(info: dict) -> dict[str, str]:
    """Merge format + stream tags, lower-cased keys. Some muxers join duplicates with ';'."""
    merged: dict[str, str] = {}
    for src in [info.get("format", {})] + info.get("streams", []):
        for k, v in (src.get("tags") or {}).items():
            merged.setdefault(k.lower(), str(v).split(";")[0].strip())
    return merged


def creation_time(path: Path, tags: dict) -> tuple[str | None, str]:
    # Apple writes local time with offset here — the most trustworthy value.
    for key in ("com.apple.quicktime.creationdate", "creation_time", "date"):
        val = tags.get(key)
        if val:
            try:
                dt = datetime.fromisoformat(val.replace("Z", "+00:00"))
                if dt.year > 2000:  # 1904/1970 epoch values mean "unset"
                    return dt.isoformat(), "metadata"
            except ValueError:
                pass
    m = NAME_TIME.search(path.stem)
    if m:
        try:
            return datetime(*map(int, m.groups())).isoformat(), "filename"
        except ValueError:
            pass
    try:
        return datetime.fromtimestamp(path.stat().st_mtime, tz=UTC).isoformat(), "mtime"
    except OSError:
        return None, "unknown"


def gps(tags: dict) -> dict | None:
    for key in ("com.apple.quicktime.location.iso6709", "location", "location-eng"):
        m = ISO6709.match(tags.get(key, ""))
        if m:
            lat, lon = float(m.group(1)), float(m.group(2))
            if abs(lat) <= 90 and abs(lon) <= 180 and (lat, lon) != (0.0, 0.0):
                return {"lat": lat, "lon": lon, "alt": float(m.group(3)) if m.group(3) else None}
    return None


def device(path: Path, info: dict, tags: dict) -> str | None:
    make, model = tags.get("com.apple.quicktime.make"), tags.get("com.apple.quicktime.model")
    if make or model:
        return " ".join(x for x in (make, model) if x)
    for s in info.get("streams", []):
        h = (s.get("tags") or {}).get("handler_name", "")
        if "DJI" in h.upper():
            return h.strip()
    enc = tags.get("encoder", "")
    if "DJI" in enc.upper():
        return enc
    if path.name.upper().startswith("DJI_"):
        return "DJI (from filename)"
    return None


def nearest_fps(fps: float | None) -> float | None:
    if not fps:
        return None
    return min(STD_FPS, key=lambda s: abs(s - fps))


def rotation(stream: dict) -> int:
    for sd in stream.get("side_data_list", []) or []:
        if "rotation" in sd:
            return int(sd["rotation"]) % 360
    try:
        return int((stream.get("tags") or {}).get("rotate", 0)) % 360
    except ValueError:
        return 0


def bit_depth(stream: dict) -> int | None:
    raw = stream.get("bits_per_raw_sample")
    if raw and str(raw).isdigit():
        return int(raw)
    pf = stream.get("pix_fmt") or ""
    m = re.search(r"p(\d{2})(le|be)?$", pf)
    return int(m.group(1)) if m else (8 if pf else None)


# ---------------------------------------------------------------- colour

def frame_stats(path: Path, duration: float, depth: int) -> list[dict]:
    """signalstats on 3 frames (20/50/80 %): mean saturation and luma spread, normalised 0..1."""
    out = []
    maxv = float(2 ** depth - 1)
    for frac in (0.2, 0.5, 0.8):
        hw = ["-hwaccel", "videotoolbox"] if sys.platform == "darwin" else []
        vals: dict[str, str] = {}
        # Keyframe-only decoding is ~10x faster on long 4K HEVC; short clips may have a single
        # keyframe at t=0, so fall back to a normal decode when it yields nothing.
        for fast in (["-skip_frame", "nokey"], []):
            r = subprocess.run(
                [ffmpeg.require(), "-hide_banner", "-nostdin", *hw, *fast,
                 "-ss", f"{duration * frac:.3f}", "-i", str(path),
                 "-frames:v", "1", "-vf", "scale=480:-2,signalstats,metadata=mode=print:file=-", "-f", "null", "-"],
                capture_output=True, text=True,
            )
            vals = dict(re.findall(r"lavfi\.signalstats\.(\w+)=([\d.]+)", r.stdout))
            if "SATAVG" in vals:
                break
        if "SATAVG" in vals:
            # scale=480 keeps bit depth for 10-bit input; stats are in the frame's own range
            scale_max = maxv if float(vals.get("YMAX", 0)) > 255 else 255.0
            out.append({"sat": float(vals["SATAVG"]) / scale_max,
                        "spread": (float(vals["YHIGH"]) - float(vals["YLOW"])) / scale_max,
                        "low": float(vals["YLOW"]) / scale_max, "peak": float(vals.get("YMAX", 0)) / scale_max})
    return out


def guess_color(stream: dict, dev: str | None, path: Path, duration: float) -> dict:
    prim, trc, mat = stream.get("color_primaries"), stream.get("color_transfer"), stream.get("color_space")
    depth = bit_depth(stream)
    base = {"primaries": prim, "transfer": trc, "matrix": mat, "bit_depth": depth}
    if trc == "arib-std-b67":
        return {**base, "guess": "hlg", "confidence": 0.95, "evidence": "transfer tag arib-std-b67 (HLG)"}
    if trc == "smpte2084":
        return {**base, "guess": "pq", "confidence": 0.95, "evidence": "transfer tag smpte2084 (PQ/HDR10)"}
    stats = frame_stats(path, duration, depth or 8) if duration > 0 else []
    if not stats:
        return {**base, "guess": "unknown", "confidence": 0.0, "evidence": "could not sample frames"}
    sat = sorted(s["sat"] for s in stats)[len(stats) // 2]
    spread = sorted(s["spread"] for s in stats)[len(stats) // 2]
    ev = f"median saturation {sat:.3f}, luma spread {spread:.2f}, {depth or '?'}-bit"
    # Calibrated on DJI Osmo Pocket 4 4K10-bit Rec.709 footage: natural scenes go as low as
    # sat 0.03 / spread 0.34, so image statistics alone cannot separate log from normal.
    # Only call it log when it is extremely flat, and always at a confidence that asks for a look.
    flat = sat < LOG_MAX_SAT and spread < LOG_MAX_SPREAD
    if flat:
        # the extremes over the frames: a lamp may be in the picture only part of the time
        low, peak = min(s["low"] for s in stats), max(s["peak"] for s in stats)
        if low <= NIGHT_MAX_LOW and peak >= NIGHT_MIN_PEAK:
            return {**base, "guess": "rec709", "confidence": 0.55,
                    "evidence": ev + f"; probably a dark scene, not log: shadows at {low:.2f} and "
                                     f"lights at {peak:.2f} of full range — confirm visually"}
    is_dji = bool(dev and "DJI" in dev.upper())
    if flat and (depth or 8) >= 10:
        return {**base, "guess": "dlogm" if is_dji else "log_other", "confidence": 0.5,
                "evidence": ev + "; very flat 10-bit image may be log — confirm visually"}
    if flat:
        return {**base, "guess": "unknown", "confidence": 0.3,
                "evidence": ev + "; flat but 8-bit — could be log, fog, night or a low-contrast scene"}
    # 10-bit sources could still be log shot in a flat scene; keep them below "certain".
    conf = 0.9 if trc in ("bt709", None, "unknown") and (depth or 8) == 8 else 0.7
    return {**base, "guess": "rec709", "confidence": conf, "evidence": ev}


# ---------------------------------------------------------------- proxy

def encoder_args() -> list[str]:
    enc = subprocess.run([ffmpeg.require(), "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    if "h264_videotoolbox" in enc:
        return ["-c:v", "h264_videotoolbox", "-b:v", "5M", "-allow_sw", "1"]
    return ["-c:v", "libx264", "-preset", "veryfast", "-crf", "24"]


def make_proxy(src: Path, dst: Path, entry: dict, enc: list[str], height: int) -> str | None:
    fps = min(nearest_fps(entry.get("fps")) or 30, PROXY_MAX_FPS)
    short = f"'if(gt(iw,ih),-2,{height})':'if(gt(iw,ih),{height},-2)'"
    vf = []
    if entry["color"]["guess"] in ("hlg", "pq") and not ffmpeg.missing_filters(["zscale", "tonemap"]):
        vf.append("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,"
                  "zscale=t=bt709:m=bt709:r=tv")
    vf += [f"scale={short}:flags=bilinear", f"fps={fps}", "format=yuv420p"]
    hw = ["-hwaccel", "videotoolbox"] if sys.platform == "darwin" else []
    args = [*hw, "-i", str(src), "-map", "0:v:0", "-map", "0:a:0?", "-vf", ",".join(vf), *enc,
            "-g", str(int(fps // 2) or 15), "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart", "-map_metadata", "-1", str(dst.with_suffix(".part.mp4"))]
    dst.parent.mkdir(parents=True, exist_ok=True)
    r = ffmpeg.run(args, check=False)
    if r.returncode != 0:
        dst.with_suffix(".part.mp4").unlink(missing_ok=True)
        return f"proxy failed: {r.stderr.strip()[-300:]}"
    dst.with_suffix(".part.mp4").replace(dst)
    return None


# ---------------------------------------------------------------- main

def describe_file(path: Path, root: Path, mid: str) -> dict:
    kind = kind_of(path)
    info = probe.ffprobe(str(path))
    tags = tags_of(info)
    v, a = probe.first_stream(info, "video"), probe.first_stream(info, "audio")
    st = path.stat()
    entry: dict = {
        "id": mid, "path": path.relative_to(root).as_posix(), "kind": kind,
        "size_bytes": st.st_size, "fingerprint": f"{st.st_size}:{st.st_mtime_ns}",
        "duration": round(float(info.get("format", {}).get("duration") or 0.0), 3), "warnings": [],
    }
    ct, ct_src = creation_time(path, tags)
    entry.update(creation_time=ct, creation_time_source=ct_src, gps=gps(tags), device=device(path, info, tags))
    if ct_src == "mtime":
        entry["warnings"].append("no capture time in metadata or file name; using file modified time")
    if a:
        entry["audio"] = {"codec": a.get("codec_name"), "channels": a.get("channels"),
                          "sample_rate": int(a.get("sample_rate") or 0)}
    else:
        entry["audio"] = None
    if kind == "audio" or not v:
        entry["kind"] = "audio"
        entry["proxy"] = None
        return entry
    rot = rotation(v)
    w, h = int(v.get("width") or 0), int(v.get("height") or 0)
    rfr, afr = probe.rate(v.get("r_frame_rate")), probe.rate(v.get("avg_frame_rate"))
    fps = afr or rfr
    vfr = bool(rfr and afr and abs(rfr - afr) / rfr > 0.01)
    entry.update(width=w, height=h, rotation=rot,
                 display_width=h if rot in (90, 270) else w, display_height=w if rot in (90, 270) else h,
                 fps=round(fps, 3) if fps else None, vfr=vfr, codec=v.get("codec_name"), pix_fmt=v.get("pix_fmt"))
    entry["color"] = guess_color(v, entry["device"], path, entry["duration"])
    if vfr:
        entry["warnings"].append(f"variable frame rate ({rfr:.2f} nominal vs {afr:.2f} average); proxy is converted to CFR")
    if not a:
        entry["warnings"].append("no audio track")
    if entry["color"]["confidence"] < 0.6:
        entry["warnings"].append(f"colour space uncertain ({entry['color']['guess']}): {entry['color']['evidence']}")
    return entry


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", help="footage folder (default: nearest folder with .edit/, else cwd)")
    ap.add_argument("--no-proxy", action="store_true", help="catalogue only, skip proxy encoding")
    ap.add_argument("--proxy-height", type=int, default=720, help="short side of proxies in pixels (default 720)")
    ap.add_argument("--jobs", type=int, default=2, help="parallel proxy encodes (default 2)")
    ap.add_argument("--force", action="store_true", help="re-probe and re-encode everything")
    ap.add_argument("--json", action="store_true", help="print the summary as JSON")
    ap.add_argument("--assume-color", choices=["rec709", "hlg", "pq", "dlogm", "log_other"],
                    help="the user says how this footage was shot; overrides the guess with confidence 1.0")
    ap.add_argument("--for-device", default="",
                    help="with --assume-color: only clips whose device contains this text (e.g. 'Pocket')")
    ap.add_argument("--media", nargs="+", help="with --assume-color: only these clips (id, short id or file name)")
    args = ap.parse_args()
    if args.media and not args.assume_color:
        ap.error("--media goes with --assume-color; without it ingest always covers the whole folder")

    ws = Workspace(args.root)
    root = ws.root
    files = list(iter_footage(root, kinds=("video", "audio")))
    if not files:
        print(f"No footage found under {root}. Supported: .mp4 .mov .m4v .mkv .mts .avi (+ audio .wav .m4a .mp3 …)")
        return 1

    old = {}
    if ws.media_index.exists() and not args.force:
        old = {m["path"]: m for m in read_json(ws.media_index).get("media", [])}

    # Assign ids first (deterministic order), then probe new/changed files in parallel.
    taken: set[str] = set()
    plan: list[tuple[Path, str, dict | None]] = []
    for f in files:
        prev = old.get(f.relative_to(root).as_posix())
        st = f.stat()
        if prev and prev.get("fingerprint") == f"{st.st_size}:{st.st_mtime_ns}" and prev["id"] not in taken:
            plan.append((f, prev["id"], prev))
            taken.add(prev["id"])
        else:
            mid = media_id_for(f, taken)
            taken.add(mid)
            plan.append((f, mid, None))

    def probe_one(item):
        f, mid, prev = item
        if prev:
            return prev
        try:
            return describe_file(f, root, mid)
        except subprocess.CalledProcessError as e:
            print(f"  skipped {f.name} (ffprobe could not read it): {e.stderr.strip()[-200:] if e.stderr else e}",
                  file=sys.stderr)
            return None

    changed = {mid for _, mid, prev in plan if prev is None}
    # a new or changed file never keeps the proxy of the file that had its id before
    # (--force makes every proxy again below; with --no-proxy it must not delete good ones)
    for mid in () if args.force else changed:
        (ws.proxies / f"{mid}.mp4").unlink(missing_ok=True)
    new_count = len(changed)
    if new_count:
        print(f"probing {new_count} new or changed file(s)…", file=sys.stderr)
    with ThreadPoolExecutor(max_workers=max(2, min(8, os.cpu_count() or 4))) as pool:
        entries = [e for e in pool.map(probe_one, plan) if e]

    if not args.no_proxy:
        enc = encoder_args()
        todo = []
        for e in entries:
            if e["kind"] != "video":
                continue
            dst = ws.proxies / f"{e['id']}.mp4"
            e["proxy"] = dst.relative_to(root).as_posix()
            if args.force or not dst.exists():
                todo.append((root / e["path"], dst, e))
        if todo:
            print(f"encoding {len(todo)} proxies ({args.jobs} at a time)…", file=sys.stderr)
            with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
                for (_src, _dst, e), err in zip(todo, pool.map(lambda t: make_proxy(*t, enc, args.proxy_height), todo)):
                    if err:
                        e["proxy"] = None
                        e["warnings"].append(err)
                    print(f"  proxy {'FAILED' if err else 'ok'}: {e['id']}", file=sys.stderr)

    if args.assume_color:
        n = 0
        for e in pick_media(entries, args.media):
            if e["kind"] == "video" and args.for_device.lower() in (e.get("device") or "").lower():
                e["color"].update(guess=args.assume_color, confidence=1.0, evidence="stated by user")
                e["warnings"] = [w for w in e["warnings"] if not w.startswith("colour space uncertain")]
                n += 1
        print(f"colour mode set to {args.assume_color} for {n} clip(s) (stated by user)", file=sys.stderr)

    entries.sort(key=lambda e: (e.get("creation_time") or "", e["path"]))
    write_json(ws.media_index, {"version": 1, "root": str(root), "media": entries}, schema="media-index")
    summary = summarize(entries, want_proxy=not args.no_proxy)
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print_summary(summary, ws)
    return 0


def summarize(entries: list[dict], want_proxy: bool = True) -> dict:
    vids = [e for e in entries if e["kind"] == "video"]
    by = lambda key: {k: sum(1 for e in vids if key(e) == k) for k in sorted({key(e) for e in vids}, key=str)}  # noqa: E731
    # Only trust capture times that came from the camera; file mtimes are copy times.
    trusted = [e for e in entries if e.get("creation_time_source") in ("metadata", "filename")]
    times = sorted(e["creation_time"] for e in trusted)
    sources = {"utc" if e["creation_time_source"] == "metadata" and e["creation_time"].endswith("+00:00")
               else "local-no-offset" if e["creation_time_source"] == "filename" else "local-offset" for e in trusted}
    return {
        "files": len(entries), "videos": len(vids), "audio_files": len(entries) - len(vids),
        "total_minutes": round(sum(e["duration"] for e in vids) / 60, 1),
        "first": times[0] if times else None, "last": times[-1] if times else None,
        "days": len({t[:10] for t in times}),
        "unknown_time": [e["id"] for e in entries if e not in trusted],
        "mixed_clocks": len(sources) > 1 and "local-no-offset" in sources and "utc" in sources,
        "by_device": by(lambda e: e.get("device") or "unknown"),
        "by_color": by(lambda e: e["color"]["guess"]),
        "with_gps": sum(1 for e in entries if e.get("gps")),
        "proxies_missing": [e["id"] for e in vids if not e.get("proxy")] if want_proxy else [],
        "warnings": {e["id"]: e["warnings"] for e in entries if e["warnings"]},
    }


def print_summary(s: dict, ws: Workspace) -> None:
    print(f"\nIndexed {s['videos']} videos ({s['total_minutes']} min) + {s['audio_files']} audio files "
          f"across {s['days']} shooting day(s) → {ws.media_index.relative_to(ws.root)}")
    if s["unknown_time"]:
        print(f"  no capture time ({len(s['unknown_time'])}, not counted in days): " + ", ".join(s["unknown_time"]))
    if s["mixed_clocks"]:
        print("  clock mismatch: some times are UTC (from metadata) and some are camera-local (from file names);"
              " clips may look hours apart when they were shot together — ask the user before trusting the order")
    print("  devices: " + ", ".join(f"{k} ×{v}" for k, v in s["by_device"].items()))
    print("  colour:  " + ", ".join(f"{k} ×{v}" for k, v in s["by_color"].items()))
    print(f"  GPS:     {s['with_gps']} file(s)")
    if s["proxies_missing"]:
        print("  no proxy: " + ", ".join(s["proxies_missing"]))
    if s["warnings"]:
        print(f"  warnings ({len(s['warnings'])} files):")
        for mid, ws_ in list(s["warnings"].items())[:20]:
            for w in ws_:
                print(f"    {mid}: {w}")


if __name__ == "__main__":
    sys.exit(main())
