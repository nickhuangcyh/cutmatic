# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "numpy>=1.26", "opencv-python-headless>=4.9", "pillow>=10"]
# ///
"""Pixelate faces (and hand-drawn boxes: plates, name tags, screens) in chosen clips.

    uv run scripts/redact.py find   CLIP ... [--threshold 0.45] [--low-threshold 0.2] [--low-region 0,0,1,0.34]
                                             [--mode track|union] [--max-width 0.14] [--max-track-width 0.10] ...
    uv run scripts/redact.py edit   keep|drop|add|undo|reset|list --clip CLIP [...]
    uv run scripts/redact.py review CLIP ... [--rendered] [--at SECONDS] [--frames 12]
    uv run scripts/redact.py render CLIP ... [--full] [--blocks 7]
    uv run scripts/redact.py status [CLIP ...] [--json]
    uv run scripts/redact.py clear  CLIP ... [--delete]

CLIP is a media id (DJI_20261120195706_0192_D), its short form (DJI_0192), a unique part
of it (0192) or a timeline clip id from the rough cut (c062). The whole source clip is
redacted, so the copy can replace the original everywhere it is used.

Files, all in `.edit/redacted/`: `<id>.faces.json` (raw detections, a cache),
`<id>.boxes.json` (tracks, the user's edits and the per-frame boxes, in proxy pixels),
`<id>.proxy.mp4` / `<id>.MP4` (the redacted copies), `<id>.sheet.jpg` / `<id>.check.jpg`
(contact sheets to look at). The copy is registered in `.edit/media/index.json` as
`redacted: {path, proxy, boxes, what, at}`; video-render then takes the picture from it.
"""

from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import math
import subprocess
import sys
import time
from datetime import UTC, datetime
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit import ffmpeg  # noqa: E402
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace, short_id  # noqa: E402

SKILL_DIR = Path(__file__).resolve().parent.parent
MODEL = SKILL_DIR / "assets" / "models" / "face_detection_yunet_2023mar.onnx"
LOG_COLOURS = {"hlg", "pq", "dlogm", "log_other"}
AUDIO_COPY_OK = {"aac", "mp3", "alac", "ac3", "eac3", "opus"}

DEFAULTS = {
    "mode": "track",           # track: link + interpolate; union: envelope of raw detections ±window
    "threshold": 0.45,         # YuNet score for a face anywhere in the frame
    "low_threshold": 0.2,      # a second, looser score accepted only inside low_region
    "low_region": [0.0, 0.0, 1.0, 0.34],  # x, y, w, h as 0-1 fractions; None = no low pass
    "max_gap": 30,             # frames a track may go undetected and still continue
    "hold": 15,                # frames the first/last box is held before/after a track
    "min_detections": None,    # None = 4 in track mode, 2 in union mode
    "max_width": 0.14,         # drop single boxes wider than this share of the frame width
    "max_track_width": 0.10,   # drop tracks whose mean face width is wider than this
    "pad": 0.45,               # padding each side, as a share of the face box (x1.2 vertically)
    "union_window": 8,         # union mode: frames either side
    "step": 1,                 # detect every Nth frame
}


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


# ------------------------------------------------------------------ boxes (pure)

def parse_box(text: str, w: int, h: int) -> list[float]:
    """'x,y,w,h' in proxy pixels, or all four as 0-1 fractions of the frame."""
    vals = [float(v) for v in text.replace(" ", "").split(",")]
    if len(vals) != 4 or vals[2] <= 0 or vals[3] <= 0:
        raise ValueError(f"box must be x,y,w,h with positive size: {text!r}")
    if all(0 <= v <= 1 for v in vals):
        vals = [vals[0] * w, vals[1] * h, vals[2] * w, vals[3] * h]
    return [round(v, 1) for v in vals]


def select_detections(frames: list, w: int, h: int, threshold: float, low_threshold: float | None,
                      region: list[float] | None) -> list[list[list[float]]]:
    """Keep a detection if it scores >= threshold, or >= low_threshold with its centre in region.

    The low pass finds small, far or profile faces; limited to a region (by default the upper
    third, where heads are) it does not pixelate food and signs lower in the frame."""
    out = []
    for dets in frames:
        keep = []
        for d in dets:
            score = d[4] if len(d) > 4 else 1.0
            if score >= threshold:
                keep.append(list(d[:5]))
            elif low_threshold is not None and region and score >= low_threshold:
                cx, cy = (d[0] + d[2] / 2) / w, (d[1] + d[3] / 2) / h
                rx, ry, rw, rh = region
                if rx <= cx <= rx + rw and ry <= cy <= ry + rh:
                    keep.append(list(d[:5]))
        out.append(keep)
    return out


def link_tracks(frames: list, max_gap: int = 30) -> list[dict[int, list[float]]]:
    """Link per-frame detections into tracks ({frame: [x, y, w, h]}).

    A detection continues a track if its centre is closer than max(w) x 2.5 + 4 px per frame of
    gap to the track's last box, its width is within x0.5-x2 of it and the gap is <= max_gap.
    Closest pairs are linked first."""
    tracks: list[dict[int, list[float]]] = []
    last: list[int] = []
    active: list[int] = []
    for i, dets in enumerate(frames):
        if not dets:
            continue
        active = [t for t in active if i - last[t] <= max_gap]
        cands = []
        for di, d in enumerate(dets):
            cx, cy = d[0] + d[2] / 2, d[1] + d[3] / 2
            for ti in active:
                gap = i - last[ti]
                if gap <= 0:
                    continue
                b = tracks[ti][last[ti]]
                dist = math.hypot(b[0] + b[2] / 2 - cx, b[1] + b[3] / 2 - cy)
                # near enough, and of a similar size: a face does not double in a few frames,
                # and linking a small face to a big false box interpolates huge boxes between them
                if dist < max(b[2], d[2]) * 2.5 + 4 * gap and 0.5 <= d[2] / max(b[2], 1e-6) <= 2.0:
                    cands.append((dist, di, ti))
        used_d, used_t = set(), set()
        for _dist, di, ti in sorted(cands):
            if di in used_d or ti in used_t:
                continue
            tracks[ti][i] = [float(v) for v in dets[di][:4]]
            last[ti] = i
            used_d.add(di)
            used_t.add(ti)
        for di, d in enumerate(dets):
            if di not in used_d:
                tracks.append({i: [float(v) for v in d[:4]]})
                last.append(i)
                active.append(len(tracks) - 1)
    return tracks


def filter_tracks(tracks: list[dict], frame_w: int, min_detections: int, max_track_width: float | None) -> list[dict]:
    """Drop short tracks (flickers) and tracks whose mean width is too large (false boxes)."""
    out = []
    for t in tracks:
        if len(t) < min_detections:
            continue
        mean_w = sum(b[2] for b in t.values()) / len(t)
        if max_track_width and mean_w > max_track_width * frame_w:
            continue
        out.append(t)
    return out


def name_tracks(tracks: list[dict]) -> list[dict]:
    """Stable ids T1, T2 … ordered by first frame, then left to right."""
    def first(t):
        f = min(t)
        return (f, t[f][0])
    out = []
    for n, t in enumerate(sorted(tracks, key=first), 1):
        keys = [[f, *[round(v, 1) for v in t[f]]] for f in sorted(t)]
        out.append({"id": f"T{n}", "first": keys[0][0], "last": keys[-1][0], "detections": len(keys),
                    "mean_w": round(sum(k[3] for k in keys) / len(keys), 1), "keys": keys})
    return out


def interpolate(keys: list[list[float]], n: int, hold: int) -> dict[int, list[float]]:
    """Per-frame boxes of a track: linear between detections, the first/last box held `hold` frames."""
    out: dict[int, list[float]] = {}
    for a, b in zip(keys, keys[1:]):
        fa, fb = int(a[0]), int(b[0])
        for f in range(fa, fb + 1):
            u = (f - fa) / (fb - fa) if fb > fa else 0.0
            out[f] = [a[m] * (1 - u) + b[m] * u for m in range(1, 5)]
    f0, fl = int(keys[0][0]), int(keys[-1][0])
    out.setdefault(f0, list(keys[0][1:5]))
    for f in range(max(0, f0 - hold), f0):
        out[f] = list(keys[0][1:5])
    for f in range(fl + 1, min(n, fl + hold + 1)):
        out[f] = list(keys[-1][1:5])
    return {f: b for f, b in out.items() if 0 <= f < n}


def union_track(keys: list[list[float]], n: int, window: int) -> dict[int, list[float]]:
    """Per-frame envelope of the track's raw detections within ±window frames.

    Better than interpolation for small faces that drop in and out of detection: every frame
    near a detection is covered, and no box is invented between detections far apart."""
    frames = [int(k[0]) for k in keys]
    out: dict[int, list[float]] = {}
    for f in range(max(0, frames[0] - window), min(n, frames[-1] + window + 1)):
        lo = bisect.bisect_left(frames, f - window)
        hi = bisect.bisect_right(frames, f + window)
        if lo >= hi:
            continue
        x0 = min(keys[k][1] for k in range(lo, hi))
        y0 = min(keys[k][2] for k in range(lo, hi))
        x1 = max(keys[k][1] + keys[k][3] for k in range(lo, hi))
        y1 = max(keys[k][2] + keys[k][4] for k in range(lo, hi))
        out[f] = [x0, y0, x1 - x0, y1 - y0]
    return out


def pad_box(b: list[float], pad: float, w: int, h: int) -> list[float] | None:
    """Grow a face box to cover hair and chin (vertical padding x1.2), clamped to the frame."""
    x0, y0 = b[0] - b[2] * pad, b[1] - b[3] * pad * 1.2
    x1, y1 = b[0] + b[2] * (1 + pad), b[1] + b[3] * (1 + pad * 1.2)
    return clamp_box([x0, y0, x1 - x0, y1 - y0], w, h)


def clamp_box(b: list[float], w: int, h: int) -> list[float] | None:
    x0, y0 = max(0.0, b[0]), max(0.0, b[1])
    x1, y1 = min(float(w), b[0] + b[2]), min(float(h), b[1] + b[3])
    if x1 - x0 < 1 or y1 - y0 < 1:
        return None
    return [round(x0, 1), round(y0, 1), round(x1 - x0, 1), round(y1 - y0, 1)]


def settings_of(doc: dict) -> dict:
    s = dict(DEFAULTS)
    s.update(doc.get("settings") or {})
    if s["min_detections"] is None:
        s["min_detections"] = 2 if s["mode"] == "union" else 4
    return s


def frame_of(t: float | None, fps: float, default: int) -> int:
    return default if t is None else int(round(t * fps))


def compose(doc: dict) -> list[list[tuple[list[float], str, str]]]:
    """Every frame's boxes as (box, label, status); status is hide, keep or drop.

    Only `hide` boxes are pixelated. Kept and dropped tracks are returned too so the review
    sheet can show them."""
    s = settings_of(doc)
    n, w, h, fps = doc["frames"], doc["w"], doc["h"], doc["fps"]
    edits = doc.get("edits") or []
    kept = {e["track"] for e in edits if e["op"] == "keep"}
    track_drops: dict[str, list[tuple[int, int]]] = {}
    range_drops: list[tuple[int, int]] = []
    for e in edits:
        if e["op"] != "drop":
            continue
        rng = (frame_of(e.get("from"), fps, 0), frame_of(e.get("to"), fps, n - 1))
        if e.get("track"):
            track_drops.setdefault(e["track"], []).append(rng)
        else:
            range_drops.append(rng)

    def status(label: str, f: int, auto: bool) -> str:
        if label in kept:
            return "keep"
        if any(a <= f <= b for a, b in track_drops.get(label, [])):
            return "drop"
        if auto and any(a <= f <= b for a, b in range_drops):
            return "drop"
        return "hide"

    out: list[list[tuple[list[float], str, str]]] = [[] for _ in range(n)]
    max_w = (s["max_width"] or 0) * w
    for t in doc.get("tracks") or []:
        per = (union_track(t["keys"], n, s["union_window"]) if s["mode"] == "union"
               else interpolate(t["keys"], n, s["hold"]))
        for f, b in sorted(per.items()):
            if max_w and b[2] > max_w:
                continue
            pb = pad_box(b, s["pad"], w, h)
            if pb:
                out[f].append((pb, t["id"], status(t["id"], f, True)))
    for e in edits:
        if e["op"] != "add":
            continue
        f0, f1 = frame_of(e.get("from"), fps, 0), frame_of(e.get("to"), fps, n - 1)
        f0, f1 = max(0, f0), min(n - 1, f1)
        end = e.get("box_end") or e["box"]
        for f in range(f0, f1 + 1):
            u = (f - f0) / (f1 - f0) if f1 > f0 else 0.0
            b = clamp_box([e["box"][m] * (1 - u) + end[m] * u for m in range(4)], w, h)
            if b:
                out[f].append((b, e["id"], status(e["id"], f, False)))
    return out


def hidden_boxes(composed: list) -> list[list[list[float]]]:
    return [[b for b, _label, st in fr if st == "hide"] for fr in composed]


def boxes_hash(boxes: list) -> str:
    return hashlib.sha1(json.dumps(boxes, separators=(",", ":")).encode()).hexdigest()[:12]


def track_ref(track: dict, samples: int = 24) -> dict:
    keys = track["keys"]
    step = max(1, len(keys) // samples)
    return {"first": track["first"], "last": track["last"], "keys": keys[::step][:samples]}


def remap_track(ref: dict, tracks: list[dict]) -> str | None:
    """Which new track is the old one, after `find` ran again with other settings.

    Counts the old track's sampled boxes that a new track has near the same frame (±3) and
    place; the best track wins if it matches at least 30 % of them."""
    best, best_n = None, 0
    for t in tracks:
        frames = [k[0] for k in t["keys"]]
        n = 0
        for rk in ref["keys"]:
            i = bisect.bisect_left(frames, rk[0] - 3)
            while i < len(frames) and frames[i] <= rk[0] + 3:
                k = t["keys"][i]
                d = math.hypot(k[1] + k[3] / 2 - rk[1] - rk[3] / 2, k[2] + k[4] / 2 - rk[2] - rk[4] / 2)
                if d < max(k[3], rk[3]):
                    n += 1
                    break
                i += 1
        if n > best_n:
            best, best_n = t["id"], n
    return best if best_n >= max(1, 0.3 * len(ref["keys"])) else None


def build_tracks(raw: dict, s: dict) -> tuple[list[dict], int]:
    """Raw detections (faces.json) -> named tracks, with the settings in s. Returns (tracks, raw count)."""
    w, h = raw["w"], raw["h"]
    low = s["low_threshold"] if s["low_region"] else None
    dets = select_detections(raw["frames"], w, h, s["threshold"], low, s["low_region"])
    linked = link_tracks(dets, s["max_gap"])
    kept = filter_tracks(linked, w, s["min_detections"], s["max_track_width"])
    return name_tracks(kept), len(linked)


# ------------------------------------------------------------------ mosaic (pure)

def pixelate(img, x0: int, y0: int, x1: int, y1: int, block: int) -> None:
    """Replace each block x block cell of img[y0:y1, x0:x1] by its mean colour, in place."""
    import numpy as np
    reg = img[y0:y1, x0:x1]
    h, w = reg.shape[:2]
    if h < 1 or w < 1:
        return
    ys, xs = np.arange(0, h, block), np.arange(0, w, block)
    sums = np.add.reduceat(np.add.reduceat(reg.astype(np.float32), ys, axis=0), xs, axis=1)
    hs, ws = np.diff(np.append(ys, h)), np.diff(np.append(xs, w))
    mean = sums / (hs[:, None] * ws[None, :]).astype(np.float32)[..., None]
    reg[:] = np.repeat(np.repeat(np.rint(mean), hs, axis=0), ws, axis=1).astype(img.dtype)


def mosaic_frame(img, boxes: list[list[float]], sx: float = 1.0, sy: float = 1.0, blocks: int = 7) -> None:
    """Pixelate every box (given in box-space pixels, scaled by sx, sy) of an HxWx3 frame in place.

    Block size is the box width / `blocks` (at least 6 px), so a face is always about
    `blocks` cells across whatever the resolution."""
    hh, ww = img.shape[:2]
    for x, y, bw, bh in boxes:
        x0, y0 = max(0, int(x * sx)), max(0, int(y * sy))
        x1, y1 = min(ww, int(math.ceil((x + bw) * sx))), min(hh, int(math.ceil((y + bh) * sy)))
        if x1 - x0 < 2 or y1 - y0 < 2:
            continue
        pixelate(img, x0, y0, x1, y1, max(6, (x1 - x0) // max(1, blocks)))


def box_frame(j: int, out_fps: float, box_fps: float, n: int) -> int:
    """Which box frame covers output frame j (the proxy may have a lower frame rate)."""
    if abs(out_fps - box_fps) < 1e-6:
        return min(j, n - 1)
    return min(int(j * box_fps / out_fps + 1e-6), n - 1)


# ------------------------------------------------------------------ workspace

def load_index(ws: Workspace) -> dict:
    if not ws.media_index.exists():
        raise SystemExit("No .edit/media/index.json — run video-ingest first.")
    return read_json(ws.media_index)


def load_timeline(ws: Workspace) -> dict | None:
    return read_json(ws.timeline) if ws.timeline.exists() else None


def resolve_clip(ref: str, index: dict, timeline: dict | None) -> str:
    """Media id from a media id, timeline clip id, short id (DJI_0192), file name or unique part of an id."""
    ids = [m["id"] for m in index["media"] if m.get("kind", "video") == "video"]
    if ref in ids:
        return ref
    for c in (timeline or {}).get("clips", []):
        if c["id"] == ref:
            return c["media"]
    by_name = [m["id"] for m in index["media"] if Path(m["path"]).name == ref or Path(m["path"]).stem == ref]
    if len(by_name) == 1:
        return by_name[0]
    short = [i for i in ids if short_id(i) == ref]
    if len(short) == 1:
        return short[0]
    part = [i for i in ids if ref.lower() in i.lower()]
    if len(part) == 1:
        return part[0]
    if len(short) > 1 or len(part) > 1:
        raise SystemExit(f"{ref}: matches several clips: {', '.join((short or part)[:8])} — use the full id")
    raise SystemExit(f"{ref}: not a media id or timeline clip id")


def uses_in_cut(mid: str, timeline: dict | None) -> list[dict]:
    return [{"clip": c["id"], "in": c["in"], "out": c["out"], "track": c.get("track", "main")}
            for c in (timeline or {}).get("clips", []) if c["media"] == mid]


def entry_of(index: dict, mid: str) -> dict:
    return next(m for m in index["media"] if m["id"] == mid)


def file_fp(p: Path) -> str | None:
    if not p.exists():
        return None
    st = p.stat()
    return f"{st.st_size}:{st.st_mtime_ns}"


def rel(ws: Workspace, p: Path) -> str:
    return p.resolve().relative_to(ws.root.resolve()).as_posix()


class Paths:
    def __init__(self, ws: Workspace, mid: str):
        d = ws.edit / "redacted"
        self.dir, self.mid = d, mid
        self.faces = d / f"{mid}.faces.json"
        self.boxes = d / f"{mid}.boxes.json"
        self.proxy = d / f"{mid}.proxy.mp4"
        self.full = d / f"{mid}.MP4"
        self.sheet = d / f"{mid}.sheet.jpg"
        self.check = d / f"{mid}.check.jpg"

    def all(self) -> list[Path]:
        return [self.faces, self.boxes, self.proxy, self.full, self.sheet, self.check,
                *self.dir.glob(f"{self.mid}.at-*.jpg")]


def probe_video(path: Path, count: bool = True) -> dict:
    """Display size, exact frame rate, frame count, duration and audio codec of a video file."""
    exe = ffmpeg.require("ffprobe")
    info = json.loads(subprocess.run(
        [exe, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
        capture_output=True, text=True, check=True).stdout)
    v = next(s for s in info["streams"] if s.get("codec_type") == "video")
    a = next((s for s in info["streams"] if s.get("codec_type") == "audio"), None)
    rate = v.get("r_frame_rate") or v.get("avg_frame_rate") or "30/1"
    w, h = int(v["width"]), int(v["height"])
    rot = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = int(sd["rotation"])
    rot = int((v.get("tags") or {}).get("rotate", rot))
    if abs(rot) % 180 == 90:
        w, h = h, w
    frames = int(v.get("nb_frames") or 0)
    if count or not frames:
        out = subprocess.run([exe, "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                              "stream=nb_read_packets", "-of", "csv=p=0", str(path)],
                             capture_output=True, text=True, check=True).stdout.strip().strip(",")
        frames = int(out or frames or 0)
    return {"w": w, "h": h, "rate": rate, "fps": float(Fraction(rate)), "frames": frames,
            "duration": float(info["format"].get("duration") or 0), "audio": a.get("codec_name") if a else None,
            "bit_rate": int(v.get("bit_rate") or info["format"].get("bit_rate") or 0)}


def new_doc(ws: Workspace, mid: str, entry: dict) -> dict:
    if not entry.get("proxy") or not (ws.root / entry["proxy"]).exists():
        raise SystemExit(f"{mid}: no proxy — run video-ingest (with proxies) first; boxes are drawn on the proxy.")
    proxy = ws.root / entry["proxy"]
    p = probe_video(proxy)
    return {"version": 1, "media": mid, "source": entry["proxy"], "source_fp": file_fp(proxy),
            "media_fingerprint": entry.get("fingerprint"), "w": p["w"], "h": p["h"], "fps": p["fps"],
            "rate": p["rate"], "frames": p["frames"], "what": "faces", "settings": None, "found": None,
            "tracks": [], "edits": [], "boxes": [], "boxes_hash": None, "renders": {}, "updated_at": now()}


def load_doc(ws: Workspace, mid: str, entry: dict, create: bool = True) -> dict | None:
    p = Paths(ws, mid)
    if p.boxes.exists():
        return read_json(p.boxes)
    return new_doc(ws, mid, entry) if create else None


def save_doc(ws: Workspace, doc: dict) -> dict:
    """Recompute the per-frame boxes from tracks + edits and write `<id>.boxes.json`."""
    composed = compose(doc)
    boxes = hidden_boxes(composed)
    doc["boxes"] = boxes
    doc["boxes_hash"] = boxes_hash(boxes)
    auto = {t["id"] for t in doc.get("tracks") or []}
    kinds = ["faces"] if any(st == "hide" and lb in auto for fr in composed for _b, lb, st in fr) else []
    kinds += sorted({e.get("label", "manual") for e in doc["edits"] if e["op"] == "add"})
    doc["what"] = ", ".join(dict.fromkeys(kinds)) or "nothing"
    doc["updated_at"] = now()
    write_json(Paths(ws, doc["media"]).boxes, doc)
    return doc


def coverage(doc: dict) -> float:
    n = len(doc["boxes"]) or 1
    return sum(1 for b in doc["boxes"] if b) / n


# ------------------------------------------------------------------ detection

def detect_faces(proxy: Path, min_score: float, step: int = 1, label: str = "") -> dict:
    """Run YuNet on every `step`-th frame of the proxy; keep detections scoring >= min_score."""
    try:
        import cv2
    except ImportError as e:
        raise SystemExit("OpenCV is missing — run with `uv run scripts/redact.py` (it installs it).") from e
    if not hasattr(cv2, "FaceDetectorYN"):
        raise SystemExit("This OpenCV has no FaceDetectorYN (needs >= 4.8).")
    if not MODEL.exists():
        raise SystemExit(f"Face model missing: {MODEL}")
    cap = cv2.VideoCapture(str(proxy))
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    det = cv2.FaceDetectorYN.create(str(MODEL), "", (w, h), score_threshold=min_score, nms_threshold=0.3, top_k=5000)
    frames, i, t0, shown = [], 0, time.time(), -1
    while True:
        ok, img = cap.read()
        if not ok:
            break
        found = []
        if i % step == 0:
            _, faces = det.detect(img)
            for r in faces if faces is not None else []:
                found.append([round(float(v), 1) for v in r[:4]] + [round(float(r[-1]), 3)])
        frames.append(found)
        i += 1
        pct = 100 * i // total
        if pct // 10 > shown:
            shown = pct // 10
            print(f"  detect {label}: {pct}% ({i}/{total} frames, {i / max(time.time() - t0, 1e-3):.0f} fps)",
                  file=sys.stderr, flush=True)
    cap.release()
    return {"w": w, "h": h, "min_score": min_score, "step": step, "model": MODEL.name, "frames": frames, "at": now()}


# ------------------------------------------------------------------ render

_ENC: set[str] | None = None


def encoders() -> set[str]:
    global _ENC
    if _ENC is None:
        out = subprocess.run([ffmpeg.require("ffmpeg"), "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
        _ENC = {ln.split()[1] for ln in out.splitlines() if len(ln.split()) > 1 and ln.startswith(" V")}
    return _ENC


def fps_arg(fps: float) -> str:
    for base in (24, 30, 60, 120):
        if abs(fps - base * 1000 / 1001) < 0.01:
            return f"{base * 1000}/1001"
    return f"{fps:g}"


def full_encoders(bitrate: int) -> list[list[str]]:
    """Encoder choices for the full-size copy, best first."""
    have, out = encoders(), []
    if "hevc_videotoolbox" in have:
        out.append(["-c:v", "hevc_videotoolbox", "-b:v", str(bitrate), "-tag:v", "hvc1"])
    if "libx265" in have:
        out.append(["-c:v", "libx265", "-crf", "20", "-preset", "medium", "-tag:v", "hvc1"])
    out.append(["-c:v", "libx264", "-crf", "18", "-preset", "medium"])
    return out


def mosaic_file(src: Path, dst: Path, boxes: list, box_w: int, box_h: int, box_fps: float, out: dict,
                enc: list[str], blocks: int, label: str, decode_rate: str | None = None) -> int:
    """Decode src to RGB, pixelate the boxes frame by frame, encode to dst; copy the sound.

    Frame count and rate stay exactly those of the source so the copy can replace it in the
    timeline. Writes to a temporary file and renames it, so a cancelled render never leaves a
    broken copy where video-render looks for it."""
    import numpy as np
    exe = ffmpeg.require("ffmpeg")
    w, h, rate = out["w"], out["h"], out["rate"]
    tmp = dst.with_name(f".{dst.name}.part.mp4")
    dec_cmd = [exe, "-hide_banner", "-loglevel", "error", "-nostdin", "-i", str(src), "-map", "0:v:0",
               "-vf", f"scale={w}:{h}:in_color_matrix=bt709:flags=accurate_rnd+full_chroma_int,format=rgb24"]
    dec_cmd += ["-fps_mode", "cfr", "-r", decode_rate] if decode_rate else ["-fps_mode", "passthrough"]
    dec_cmd += ["-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    audio = ["-c:a", "copy"] if (out.get("audio") or "") in AUDIO_COPY_OK else ["-c:a", "aac", "-b:a", "320k"]
    enc_cmd = [exe, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", decode_rate or rate, "-i", "-",
               "-i", str(src), "-map", "0:v", "-map", "1:a:0?", *audio,
               "-vf", "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p",
               *enc, "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
               "-movflags", "+faststart", "-f", "mp4", str(tmp)]
    dec = subprocess.Popen(dec_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    encp = subprocess.Popen(enc_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    size, j, n, t0, shown = w * h * 3, 0, len(boxes), time.time(), -1
    sx, sy = w / box_w, h / box_h
    out_fps = float(Fraction(decode_rate or rate))
    total = out.get("frames") or 1
    try:
        while True:
            buf = dec.stdout.read(size)
            if len(buf) < size:
                break
            img = np.frombuffer(buf, np.uint8).reshape(h, w, 3).copy()
            if n:
                mosaic_frame(img, boxes[box_frame(j, out_fps, box_fps, n)], sx, sy, blocks)
            encp.stdin.write(img.tobytes())
            j += 1
            pct = 100 * j // total
            if pct // 10 > shown:
                shown = pct // 10
                print(f"  render {label}: {min(pct, 100)}% ({j}/{total} frames, "
                      f"{j / max(time.time() - t0, 1e-3):.1f} fps)", file=sys.stderr, flush=True)
        encp.stdin.close()
    except BrokenPipeError:
        pass
    rc = encp.wait()
    dec.stdout.close()
    dec.wait()
    if rc != 0 or j == 0:
        tmp.unlink(missing_ok=True)
        err = (encp.stderr.read() or b"").decode(errors="replace")[-400:]
        derr = (dec.stderr.read() or b"").decode(errors="replace")[-200:]
        raise RuntimeError(f"encode failed ({' '.join(enc[:2])}): {err.strip() or derr.strip()}")
    tmp.replace(dst)
    return j


# ------------------------------------------------------------------ review sheets

def read_frames(path: Path, indices: list[int], w: int, h: int) -> dict[int, object]:
    """Decode the given frame numbers of a CFR video at w x h as RGB numpy arrays."""
    import numpy as np
    if not indices:
        return {}
    idx = sorted(set(indices))
    expr = "+".join(f"eq(n,{i})" for i in idx)
    cmd = [ffmpeg.require("ffmpeg"), "-hide_banner", "-loglevel", "error", "-nostdin", "-i", str(path),
           "-vf", f"select='{expr}',scale={w}:{h}", "-fps_mode", "passthrough",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    size = w * h * 3
    return {i: np.frombuffer(raw[k * size:(k + 1) * size], np.uint8).reshape(h, w, 3)
            for k, i in enumerate(idx) if (k + 1) * size <= len(raw)}


def sample_frames(composed: list, count: int, prefer_boxes: bool) -> list[int]:
    """Evenly spaced frames plus one frame from the middle of every labelled track or box."""
    n = len(composed)
    picks: dict[str, list[int]] = {}
    for f, fr in enumerate(composed):
        for _b, label, _st in fr:
            picks.setdefault(label, []).append(f)
    chosen = {fs[len(fs) // 2] for fs in picks.values()}
    pool = [f for f in range(n) if composed[f]] if prefer_boxes and any(composed) else list(range(n))
    k = max(0, count - len(chosen))
    if k and pool:
        chosen |= {pool[min(len(pool) - 1, int((i + 0.5) * len(pool) / k))] for i in range(k)}
    return sorted(chosen)[: max(count, min(len(picks), 32))]


def _font(size: int):
    from PIL import ImageFont
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


COLOURS = {"hide": (255, 59, 48), "keep": (52, 199, 89), "drop": (150, 150, 150)}


def draw_sheet(frames: dict, composed: list, fps: float, w: int, h: int, out: Path, title: str,
               crops: bool = False, draw_boxes: bool = True) -> Path:
    """Tiles of sampled frames (4 across). Boxes drawn with their track id; with crops=True each
    tile also shows the hidden boxes enlarged, to check that the faces really are unreadable."""
    from PIL import Image, ImageDraw
    cell_w = 480
    sc = min(cell_w / w, 360 / h)          # portrait clips get a narrower tile, not a giant one
    tile_w, tile_h = int(round(w * sc)), int(round(h * sc))
    crop_h = 120 if crops else 0
    band = 22
    cols = 4 if tile_w > 300 else 6
    items = sorted(frames)
    rows = max(1, math.ceil(len(items) / cols))
    sheet = Image.new("RGB", (cols * cell_w if tile_w > 300 else cols * max(tile_w + 8, 2 * crop_h + 8),
                              30 + rows * (tile_h + band + crop_h)), (20, 20, 20))
    if tile_w <= 300:
        cell_w = max(tile_w + 8, 2 * crop_h + 8)
    d = ImageDraw.Draw(sheet)
    font, small = _font(16), _font(13)
    d.text((8, 6), title, fill=(255, 255, 255), font=font)
    for k, f in enumerate(items):
        x0, y0 = (k % cols) * cell_w, 30 + (k // cols) * (tile_h + band + crop_h)
        full = Image.fromarray(frames[f])
        sheet.paste(full.resize((tile_w, tile_h)), (x0, y0 + band))
        d.text((x0 + 6, y0 + 3), f"{f / fps:7.2f}s  f{f}", fill=(230, 230, 230), font=small)
        if draw_boxes:
            for (bx, by, bw, bh), label, st in composed[f]:
                c = COLOURS[st]
                r = [x0 + bx * sc, y0 + band + by * sc, x0 + (bx + bw) * sc, y0 + band + (by + bh) * sc]
                d.rectangle(r, outline=c, width=2)
                tag = label if st == "hide" else f"{label} {st}"
                d.text((r[0] + 2, max(y0 + band, r[1] - 15)), tag, fill=c, font=small)
        if crops:
            cx = x0
            for (bx, by, bw, bh), label, st in composed[f]:
                if st != "hide" or cx + crop_h > x0 + cell_w:
                    continue
                m = 0.3
                box = (max(0, int(bx - bw * m)), max(0, int(by - bh * m)),
                       min(w, int(bx + bw * (1 + m))), min(h, int(by + bh * (1 + m))))
                if box[2] - box[0] < 2 or box[3] - box[1] < 2:
                    continue
                sheet.paste(full.crop(box).resize((crop_h, crop_h)), (cx, y0 + band + tile_h))
                d.text((cx + 3, y0 + band + tile_h + 2), label, fill=(255, 255, 0), font=small)
                cx += crop_h + 4
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=85)
    return out


def grid_frame(img, composed_f: list, out: Path, title: str) -> Path:
    """One full-size frame with a 10 % grid, to read off box positions as 0-1 fractions."""
    from PIL import Image, ImageDraw
    im = Image.fromarray(img)
    w, h = im.size
    d = ImageDraw.Draw(im)
    font = _font(14)
    for i in range(1, 10):
        x, y = w * i / 10, h * i / 10
        d.line([(x, 0), (x, h)], fill=(255, 255, 0), width=1)
        d.line([(0, y), (w, y)], fill=(255, 255, 0), width=1)
        d.text((x + 2, 2), f"{i / 10:.1f}", fill=(255, 255, 0), font=font)
        d.text((2, y + 2), f"{i / 10:.1f}", fill=(255, 255, 0), font=font)
    for (bx, by, bw, bh), label, st in composed_f:
        d.rectangle([bx, by, bx + bw, by + bh], outline=COLOURS[st], width=2)
        d.text((bx + 2, by + 2), label if st == "hide" else f"{label} {st}", fill=COLOURS[st], font=font)
    d.text((8, h - 20), title, fill=(255, 255, 255), font=font)
    im.save(out, quality=90)
    return out


# ------------------------------------------------------------------ commands

def describe_uses(mid: str, timeline: dict | None) -> str:
    uses = uses_in_cut(mid, timeline)
    if not uses:
        return "not in the current cut"
    return "in the cut: " + ", ".join(f"{u['clip']} {u['in']:.1f}–{u['out']:.1f} s" for u in uses)


def write_review(ws: Workspace, doc: dict, rendered: bool = False, count: int = 12) -> Path:
    p = Paths(ws, doc["media"])
    composed = compose(doc)
    if rendered:
        if not p.proxy.exists():
            raise SystemExit(f"{doc['media']}: no redacted proxy yet — run `render` first.")
        src, out = p.proxy, p.check
        title = f"{short_id(doc['media'])} - redacted proxy: every hidden area (enlarged below each frame) must be unreadable"
    else:
        src, out = ws.root / doc["source"], p.sheet
        title = (f"{short_id(doc['media'])} - red: pixelated, green: kept, grey: dropped "
                 f"(ids for edit keep/drop)")
    picks = sample_frames(composed, count, prefer_boxes=rendered)
    frames = read_frames(src, picks, doc["w"], doc["h"])
    return draw_sheet(frames, composed, doc["fps"], doc["w"], doc["h"], out, title, crops=rendered,
                      draw_boxes=not rendered)


def cmd_find(ws: Workspace, args) -> int:
    index, timeline = load_index(ws), load_timeline(ws)
    for ref in args.clips:
        mid = resolve_clip(ref, index, timeline)
        entry = entry_of(index, mid)
        doc = load_doc(ws, mid, entry)
        p = Paths(ws, mid)
        chosen = {**(doc.get("settings") or {}),
                  **{k: v for k, v in vars(args).items() if k in DEFAULTS and v is not None}}
        if args.no_low:
            chosen["low_region"] = None
        s = settings_of({"settings": chosen})
        need = min(s["threshold"], s["low_threshold"]) if s["low_region"] else s["threshold"]
        proxy = ws.root / doc["source"]
        raw = read_json(p.faces) if p.faces.exists() else None
        if (args.redetect or raw is None or raw.get("source_fp") != file_fp(proxy)
                or raw.get("min_score", 1) > need + 1e-9 or raw.get("step") != s["step"]):
            print(f"{short_id(mid)}: detecting faces on {doc['source']} (score >= {need})…", file=sys.stderr)
            raw = detect_faces(proxy, need, s["step"], short_id(mid))
            raw["source_fp"] = file_fp(proxy)
            write_json(p.faces, raw)
        tracks, n_linked = build_tracks(raw, s)
        notes = []
        for e in list(doc["edits"]):
            if e["op"] in ("keep", "drop") and str(e.get("track", "")).startswith("T") and e.get("ref"):
                new_id = remap_track(e["ref"], tracks)
                if new_id is None:
                    doc["edits"].remove(e)
                    notes.append(f"{e['op']} {e['track']}: that face is no longer found; edit removed")
                elif new_id != e["track"]:
                    notes.append(f"{e['op']} {e['track']} -> now {new_id}")
                    e["track"] = new_id
                if new_id:
                    e["ref"] = track_ref(next(t for t in tracks if t["id"] == new_id))
        doc.update({"settings": chosen, "tracks": tracks, "source_fp": file_fp(proxy),
                    "media_fingerprint": entry.get("fingerprint"),
                    "found": {"at": now(), "model": raw.get("model"), "raw_tracks": n_linked}})
        doc = save_doc(ws, doc)
        sheet = write_review(ws, doc, count=args.frames)
        print(f"{short_id(mid)} ({mid}): {doc['frames']} frames, {len(tracks)} face tracks kept of {n_linked} found, "
              f"boxes on {coverage(doc):.0%} of frames; {describe_uses(mid, timeline)}")
        for t in tracks if len(tracks) <= 20 else sorted(tracks, key=lambda t: -t["detections"])[:20]:
            print(f"  {t['id']:>4}  {t['first'] / doc['fps']:6.1f}–{t['last'] / doc['fps']:6.1f} s  "
                  f"{t['detections']:4d} detections  face width {t['mean_w'] / doc['w']:.0%}")
        if len(tracks) > 20:
            print(f"  … and {len(tracks) - 20} shorter tracks (all of them are on the sheet and in boxes.json)")
        for nline in notes:
            print(f"  note: {nline}")
        if not tracks:
            print("  no faces found. Look at the sheet: if there are people, lower --threshold, move "
                  "--low-region to them, or add boxes by hand (edit add). Do not tell the user faces are hidden.")
        print(f"  sheet: {rel(ws, sheet)}  ← look at it before saying the faces are covered")
    return 0


def cmd_edit(ws: Workspace, args) -> int:
    index, timeline = load_index(ws), load_timeline(ws)
    mid = resolve_clip(args.clip, index, timeline)
    doc = load_doc(ws, mid, entry_of(index, mid))
    edits = doc["edits"]
    ids = {t["id"]: t for t in doc.get("tracks") or []}
    manual = {e["id"] for e in edits if e["op"] == "add"}
    if args.op in ("keep", "drop") and args.track and args.track not in ids and args.track not in manual:
        raise SystemExit(f"{args.track}: no such track (tracks: {', '.join(list(ids) + sorted(manual)) or 'none'})")
    if args.op == "keep":
        if not args.track:
            raise SystemExit("edit keep needs --track (the id on the sheet)")
        edits.append({"op": "keep", "track": args.track, **({"ref": track_ref(ids[args.track])} if args.track in ids else {})})
    elif args.op == "drop":
        if not args.track and args.start is None and args.end is None:
            raise SystemExit("edit drop needs --track and/or --from/--to")
        e = {"op": "drop", "track": args.track, "from": args.start, "to": args.end}
        if args.track in ids:
            e["ref"] = track_ref(ids[args.track])
        edits.append(e)
    elif args.op == "add":
        if not args.box:
            raise SystemExit("edit add needs --box x,y,w,h (proxy pixels or 0-1 fractions)")
        n = len(manual) + 1
        while f"M{n}" in manual:
            n += 1
        e = {"op": "add", "id": f"M{n}", "from": args.start, "to": args.end,
             "box": parse_box(args.box, doc["w"], doc["h"]),
             "box_end": parse_box(args.box_end, doc["w"], doc["h"]) if args.box_end else None,
             "label": args.label}
        edits.append(e)
    elif args.op == "undo":
        if not edits:
            raise SystemExit("no edits to undo")
        print(f"undid: {json.dumps({k: v for k, v in edits.pop().items() if k != 'ref'}, ensure_ascii=False)}")
    elif args.op == "reset":
        edits.clear()
    if args.op != "list":
        doc = save_doc(ws, doc)
    for i, e in enumerate(doc["edits"], 1):
        print(f"  {i}. " + " ".join(f"{k}={v}" for k, v in e.items() if k != "ref" and v is not None))
    if not doc["edits"]:
        print("  (no edits)")
    print(f"{short_id(mid)}: boxes on {coverage(doc):.0%} of frames — run `review` to look, `render` to apply")
    return 0


def cmd_review(ws: Workspace, args) -> int:
    index, timeline = load_index(ws), load_timeline(ws)
    for ref in args.clips:
        mid = resolve_clip(ref, index, timeline)
        doc = load_doc(ws, mid, entry_of(index, mid), create=args.at is not None)
        if doc is None:
            raise SystemExit(f"{mid}: nothing found yet — run `find` (or `edit add`) first")
        if args.at is not None:
            f = min(doc["frames"] - 1, max(0, int(round(args.at * doc["fps"]))))
            src = Paths(ws, mid).proxy if args.rendered else ws.root / doc["source"]
            img = read_frames(src, [f], doc["w"], doc["h"]).get(f)
            if img is None:
                raise SystemExit(f"could not read frame {f}")
            out = Paths(ws, mid).dir / f"{mid}.at-{args.at:g}.jpg"
            out.parent.mkdir(parents=True, exist_ok=True)
            composed = compose(doc) if doc["frames"] else [[]]
            grid_frame(img, composed[f] if not args.rendered else [], out,
                       f"{short_id(mid)} {args.at:g}s f{f} - grid lines every 0.1 of the frame")
            print(f"{rel(ws, out)}  ({doc['w']}x{doc['h']} proxy pixels; boxes can be given as 0-1 fractions)")
            continue
        out = write_review(ws, doc, rendered=args.rendered, count=args.frames)
        print(rel(ws, out))
    return 0


def render_state(ws: Workspace, doc: dict, entry: dict) -> dict:
    p = Paths(ws, doc["media"])
    r = doc.get("renders") or {}

    def state(kind: str, path: Path) -> str:
        rec = r.get(kind)
        if not path.exists() or not rec:
            return "missing"
        if rec.get("boxes_hash") != doc["boxes_hash"] or file_fp(path) != rec.get("file_fp"):
            return "stale"
        return "fresh"
    src_changed = bool(doc.get("media_fingerprint")) and entry.get("fingerprint") != doc.get("media_fingerprint")
    proxy_changed = file_fp(ws.root / doc["source"]) != doc.get("source_fp")
    return {"proxy": state("proxy", p.proxy), "full": state("full", p.full),
            "source_changed": src_changed or proxy_changed}


def register(ws: Workspace, mid: str, doc: dict) -> dict:
    """Point the media index at the copy: the full copy if it is up to date, else the 720p one."""
    index = read_json(ws.media_index)
    entry = entry_of(index, mid)
    p = Paths(ws, mid)
    st = render_state(ws, doc, entry)
    path = p.full if st["full"] == "fresh" else p.proxy
    entry["redacted"] = {"path": rel(ws, path), "proxy": rel(ws, p.proxy), "boxes": rel(ws, p.boxes),
                         "what": doc.get("what") or "faces", "at": now()}
    write_json(ws.media_index, index, schema="media-index")
    return entry["redacted"]


def cmd_render(ws: Workspace, args) -> int:
    index, timeline = load_index(ws), load_timeline(ws)
    rc = 0
    for ref in args.clips:
        mid = resolve_clip(ref, index, timeline)
        entry = entry_of(index, mid)
        doc = load_doc(ws, mid, entry, create=False)
        if doc is None:
            raise SystemExit(f"{mid}: nothing to render — run `find` or `edit add` first")
        p = Paths(ws, mid)
        st = render_state(ws, doc, entry)
        if st["source_changed"]:
            print(f"{short_id(mid)}: the footage or its proxy changed since the boxes were made — run `find` again",
                  file=sys.stderr)
            rc = 1
            continue
        if not any(doc["boxes"]) and not args.force:
            print(f"{short_id(mid)}: no boxes to pixelate — nothing rendered (use `edit add` or --force)")
            continue
        renders = doc.setdefault("renders", {})
        if st["proxy"] != "fresh" or args.force:
            src = ws.root / doc["source"]
            info = probe_video(src, count=False)
            info.update(w=doc["w"], h=doc["h"], frames=doc["frames"])
            n = mosaic_file(src, p.proxy, doc["boxes"], doc["w"], doc["h"], doc["fps"], info,
                            ["-c:v", "libx264", "-crf", "18", "-preset", "fast", "-g", "30"], args.blocks,
                            f"{short_id(mid)} proxy")
            renders["proxy"] = {"boxes_hash": doc["boxes_hash"], "file_fp": file_fp(p.proxy), "frames": n,
                                "blocks": args.blocks, "at": now()}
            print(f"{short_id(mid)}: {rel(ws, p.proxy)} ({n} frames)")
        if args.full:
            colour = (entry.get("color") or {}).get("guess", "rec709")
            if colour in LOG_COLOURS:
                print(f"{short_id(mid)}: {colour} footage — no full-size copy is made: video-render uses the "
                      "(already converted) proxy for log/HDR clips, so the redacted proxy is what it shows.")
            elif st["full"] != "fresh" or args.force:
                src = ws.root / entry["path"]
                info = probe_video(src, count=False)
                info["w"] = entry.get("display_width") or info["w"]
                info["h"] = entry.get("display_height") or info["h"]
                info["frames"] = int(round((entry.get("duration") or info["duration"]) * (entry.get("fps") or info["fps"])))
                decode_rate = fps_arg(entry["fps"]) if entry.get("vfr") and entry.get("fps") else None
                bitrate = args.bitrate or max(info["bit_rate"], 10_000_000) or 60_000_000
                last = None
                for enc in full_encoders(int(bitrate)):
                    try:
                        n = mosaic_file(src, p.full, doc["boxes"], doc["w"], doc["h"], doc["fps"], info, enc,
                                        args.blocks, f"{short_id(mid)} full", decode_rate)
                        break
                    except RuntimeError as e:
                        last = e
                        print(f"  {e} — trying the next encoder", file=sys.stderr)
                else:
                    raise SystemExit(f"{mid}: full-size render failed: {last}")
                renders["full"] = {"boxes_hash": doc["boxes_hash"], "file_fp": file_fp(p.full), "frames": n,
                                   "encoder": enc[1], "blocks": args.blocks, "at": now()}
                print(f"{short_id(mid)}: {rel(ws, p.full)} ({n} frames, {enc[1]})")
        write_json(p.boxes, doc)
        red = register(ws, mid, doc)
        if red["path"] == red["proxy"]:
            print(f"  registered the 720p copy: rough cuts use it; preview/final renders would show this clip at "
                  f"720p until `render {ref} --full` is run (after the user approves).")
        else:
            print(f"  registered {red['path']}")
        print(f"  {describe_uses(mid, timeline)} — re-render the rough cut (video-render) to see it; "
              f"check sheet: `review {ref} --rendered`")
    return rc


def cmd_status(ws: Workspace, args) -> int:
    index, timeline = load_index(ws), load_timeline(ws)
    if args.clips:
        mids = [resolve_clip(r, index, timeline) for r in args.clips]
    else:
        mids = sorted({m["id"] for m in index["media"] if m.get("redacted")}
                      | {f.name.removesuffix(".boxes.json") for f in (ws.edit / "redacted").glob("*.boxes.json")})
    rows = []
    for mid in mids:
        try:
            entry = entry_of(index, mid)
        except StopIteration:
            rows.append({"media": mid, "problem": "not in the media index any more"})
            continue
        doc = load_doc(ws, mid, entry, create=False)
        red = entry.get("redacted")
        row = {"media": mid, "short": short_id(mid), "registered": (red or {}).get("path"), "uses": uses_in_cut(mid, timeline)}
        if doc:
            st = render_state(ws, doc, entry)
            kept = [e["track"] for e in doc["edits"] if e["op"] == "keep"]
            row.update(tracks=len(doc.get("tracks") or []), kept=kept,
                       manual=sum(1 for e in doc["edits"] if e["op"] == "add"),
                       coverage=round(coverage(doc), 3), what=doc.get("what"), **st)
            if red and st["full"] != "fresh" and red.get("path") == rel(ws, Paths(ws, mid).full):
                row["problem"] = "registered full copy is out of date — run render again"
            elif st["source_changed"]:
                row["problem"] = "footage changed since the boxes were made — run find again"
            elif st["proxy"] != "fresh":
                row["problem"] = f"redacted proxy {st['proxy']} — run render"
            elif not red:
                row["problem"] = "rendered but not registered (media index rebuilt?) — run render again"
        else:
            row["problem"] = "registered, but its boxes file is gone"
        rows.append(row)
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0
    if not rows:
        print("No redacted clips.")
    for r in rows:
        line = f"{r.get('short', r['media'])}: "
        if "tracks" in r:
            line += (f"{r['tracks']} tracks ({len(r['kept'])} kept visible), {r['manual']} manual boxes, "
                     f"boxes on {r['coverage']:.0%} of frames; proxy {r['proxy']}, full {r['full']}")
        line += f"; uses: {', '.join(u['clip'] for u in r.get('uses', [])) or 'none'}"
        if r.get("problem"):
            line += f"\n    ! {r['problem']}"
        print(line)
    return 0


def cmd_clear(ws: Workspace, args) -> int:
    index, timeline = load_index(ws), load_timeline(ws)
    for ref in args.clips:
        mid = resolve_clip(ref, index, timeline)
        index = read_json(ws.media_index)
        entry = entry_of(index, mid)
        if entry.pop("redacted", None) is not None:
            write_json(ws.media_index, index, schema="media-index")
            print(f"{short_id(mid)}: unregistered — renders use the original again")
        if args.delete:
            for f in Paths(ws, mid).all():
                f.unlink(missing_ok=True)
            print(f"{short_id(mid)}: deleted its files in .edit/redacted/")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", help="footage folder (default: the nearest folder with .edit/)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    f = sub.add_parser("find", help="detect faces, link them into tracks, write boxes + a contact sheet")
    f.add_argument("clips", nargs="+")
    f.add_argument("--mode", choices=["track", "union"])
    f.add_argument("--threshold", type=float, help="face score anywhere in the frame (default 0.45)")
    f.add_argument("--low-threshold", type=float, help="looser score inside --low-region (default 0.2)")
    f.add_argument("--low-region", type=lambda v: [float(x) for x in v.split(",")],
                   help="x,y,w,h fractions where the looser score applies (default 0,0,1,0.34: upper third)")
    f.add_argument("--no-low", action="store_true", help="no low-threshold pass")
    f.add_argument("--max-width", type=float, help="drop boxes wider than this share of the frame (default 0.14; 0 = off)")
    f.add_argument("--max-track-width", type=float, help="drop tracks with a mean width above this (default 0.10; 0 = off)")
    f.add_argument("--min-detections", type=int, help="shortest track kept (default 4; 2 in union mode)")
    f.add_argument("--max-gap", type=int, help="frames a face may be missed inside one track (default 30)")
    f.add_argument("--hold", type=int, help="frames to hold the first/last box (default 15)")
    f.add_argument("--pad", type=float, help="padding each side as a share of the face (default 0.45)")
    f.add_argument("--union-window", type=int, help="union mode: frames either side (default 8)")
    f.add_argument("--step", type=int, help="detect every Nth frame (default 1)")
    f.add_argument("--redetect", action="store_true", help="ignore cached detections")
    f.add_argument("--frames", type=int, default=12, help="frames on the contact sheet")

    e = sub.add_parser("edit", help="keep a face, drop a false box, or add a box by hand")
    e.add_argument("op", choices=["keep", "drop", "add", "undo", "reset", "list"])
    e.add_argument("--clip", required=True)
    e.add_argument("--track", help="track id from the sheet (T3) or a manual box id (M1)")
    e.add_argument("--from", dest="start", type=float, help="source seconds (default: clip start)")
    e.add_argument("--to", dest="end", type=float, help="source seconds (default: clip end)")
    e.add_argument("--box", help="x,y,w,h in proxy pixels or 0-1 fractions")
    e.add_argument("--box-end", help="box at --to, for something that moves (linear in between)")
    e.add_argument("--label", default="manual", help="what the box hides: face, plate, name tag, screen…")

    r = sub.add_parser("review", help="contact sheet (before render) or check sheet (--rendered)")
    r.add_argument("clips", nargs="+")
    r.add_argument("--rendered", action="store_true", help="from the redacted proxy, with enlarged crops of each box")
    r.add_argument("--at", type=float, help="one full frame at this source second, with a 0.1 grid")
    r.add_argument("--frames", type=int, default=12)

    rn = sub.add_parser("render", help="write the redacted 720p copy (and with --full the full-size one)")
    rn.add_argument("clips", nargs="+")
    rn.add_argument("--full", action="store_true", help="also the full-resolution copy (slow for 4K: run in background)")
    rn.add_argument("--proxy-only", action="store_true", help="only the 720p copy (the default)")
    rn.add_argument("--blocks", type=int, default=7, help="mosaic cells across a box (fewer = coarser, default 7)")
    rn.add_argument("--bitrate", type=int, help="full copy bit rate for hardware HEVC (default: the source's)")
    rn.add_argument("--force", action="store_true", help="render even if up to date or empty")

    s = sub.add_parser("status", help="redacted clips and whether their copies are up to date")
    s.add_argument("clips", nargs="*")
    s.add_argument("--json", action="store_true")

    c = sub.add_parser("clear", help="stop using the redacted copy")
    c.add_argument("clips", nargs="+")
    c.add_argument("--delete", action="store_true", help="also delete boxes, sheets and copies")

    args = ap.parse_args(argv)
    ws = Workspace(args.root)
    return {"find": cmd_find, "edit": cmd_edit, "review": cmd_review, "render": cmd_render,
            "status": cmd_status, "clear": cmd_clear}[args.cmd](ws, args)


if __name__ == "__main__":
    sys.exit(main())
