# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "numpy>=1.26", "opencv-python-headless>=4.9", "pillow>=10.1"]
# ///
"""Thumbnails from the finished film: candidate frames, then 1–3 designed variants.

    uv run scripts/thumbnail.py candidates [--count 12]     best frames of the film → contact sheet
    uv run scripts/thumbnail.py frame --at 41.2             add the frame at an output time
    uv run scripts/thumbnail.py frame --image photo.jpg     add a photo the user gives
    uv run scripts/thumbnail.py frame --clip ID --at 2.9    add a frame of any clip (seconds in that clip)
    uv run scripts/thumbnail.py burst --clip ID --from 9 --to 12.6 [--fps 6] [--face] [--pick 10.5]
                                                            every frame of a moment, labelled and ranked
    uv run scripts/thumbnail.py faces [--clip ID …] [--every 1]
                                                            the person's best moment of every second
                                                            in all the footage
    uv run scripts/thumbnail.py render [--lang en] [--only T1,T2]
                                                            draw .edit/plan/thumbnails.json's variants
    uv run scripts/thumbnail.py choose T2 [T1 T3]           the user's pick, in order (≤ 3)

All take `--root DIR` (the footage folder; default: here). Frames come from the final render
(or the preview), so they have the film's colours; candidates are the strongest described
shots (video-describe's highlight, faces from video-quality), each at its sharpest moment
clear of place cards and transitions. `frame --clip` and `burst` read any clip of
.edit/media/index.json, in the cut or not: the grid from its proxy, picks from the original. Output: `.edit/publish/thumbnails/` — candidates/,
T1.jpg … (1280×720, < 2 MB), preview.jpg (as YouTube shows them) and thumbnails.json.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
import thumbs as T  # noqa: E402
from editkit import avoid, channel, digest, ffmpeg, timemap  # noqa: E402
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace, short_id  # noqa: E402
from PIL import Image  # noqa: E402

THUMB_VERSION = 4                 # part of a variant's cache key; bump when drawing changes
SAMPLES = 6                       # frames tried per shot for the sharpest one
EDGE = 0.2                        # s kept clear of a cut
CARD_MARGIN = 0.3                 # s kept clear of a place card
FACE_MIN = 0.12                   # of the frame's height: smaller faces are no portrait
FACES_PER_SHEET = 48
FACE_TYPES = {"selfie", "closeup", "medium", "talking"}
FACE_MODEL = HERE.parent / "assets" / "models" / "face_detection_yunet_2023mar.onnx"
BURST_W = 640                     # burst frames are read from the proxy at this width
HDR_TO_709 = ("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,"
              "zscale=t=bt709:m=bt709:r=tv")   # as video-ingest tone-maps its proxies


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def tdir(ws: Workspace) -> Path:
    return ws.publish_dir / "thumbnails"


def plan_path(ws: Workspace) -> Path:
    return ws.edit / "plan" / "thumbnails.json"


def load_record(ws: Workspace) -> dict:
    p = tdir(ws) / "thumbnails.json"
    return read_json(p, "thumbnails") if p.exists() else {"version": 1, "candidates": [], "rendered": [], "chosen": []}


def save_record(ws: Workspace, rec: dict) -> None:
    write_json(tdir(ws) / "thumbnails.json", rec, "thumbnails")


# ------------------------------------------------------------------ the film's frames

def source(ws: Workspace, tl: dict) -> tuple[Path, str]:
    """The graded film to take frames from: the final, else the preview (current ones first)."""
    rev = tl.get("revision")
    found = []
    for mode in ("final", "preview"):
        side = ws.render_dir / f"{mode}.json"
        if side.exists():
            d = json.loads(side.read_text(encoding="utf-8"))
            f = ws.root / d.get("file", f".edit/render/{mode}.mp4")
            if f.exists():
                found.append((d.get("timeline_revision") == rev, mode, f))
    if not found:
        raise SystemExit("no preview or final render — thumbnails come from the finished picture; "
                         "render the preview first (video-render --preview)")
    found.sort(key=lambda x: (not x[0], x[1] != "final"))
    current, mode, f = found[0]
    if not current:
        print(f"warn  the {mode} render is older than the timeline — frames may not match the cut")
    return f, mode


def grab(video: Path, t: float, width: int | None = None, filters: list[str] | None = None) -> Image.Image:
    """One frame at `t` s (ffmpeg turns rotated phone clips upright on its own)."""
    chain = list(filters or []) + ([f"scale={width}:-2"] if width else [])
    vf = ["-vf", ",".join(chain)] if chain else []
    cmd = [ffmpeg.require("ffmpeg"), "-hide_banner", "-loglevel", "error", "-nostdin", "-ss", f"{t:.3f}",
           "-i", str(video), "-frames:v", "1", *vf, "-f", "image2pipe", "-vcodec", "png", "-"]
    out = subprocess.run(cmd, capture_output=True, check=False)
    if out.returncode != 0 or not out.stdout:
        raise RuntimeError(f"ffmpeg could not read a frame at {t:.2f} s: {out.stderr.decode(errors='replace')[-300:]}")
    return Image.open(BytesIO(out.stdout)).convert("RGB")


def blocked(tl: dict) -> list[tuple[float, float]]:
    """Output ranges a thumbnail frame must avoid: place cards on screen and transitions."""
    out = [(o["at"] - CARD_MARGIN, o["at"] + o["duration"] + CARD_MARGIN) for o in tl.get("overlays") or []]
    for c in tl.get("clips", []):
        tr = c.get("transition_in") or {}
        if c.get("track", "main") == "main" and tr.get("type", "cut") != "cut" and tr.get("duration"):
            out.append((c["at"] - 0.05, c["at"] + tr["duration"] + 0.05))
    return out


def subtract(ranges: list[tuple[float, float]], holes: list[tuple[float, float]]) -> list[tuple[float, float]]:
    out = []
    for a, b in ranges:
        parts = [(a, b)]
        for h0, h1 in holes:
            nxt = []
            for p0, p1 in parts:
                if h1 <= p0 or h0 >= p1:
                    nxt.append((p0, p1))
                    continue
                if h0 > p0:
                    nxt.append((p0, h0))
                if h1 < p1:
                    nxt.append((h1, p1))
            parts = nxt
        out += [(p0, p1) for p0, p1 in parts if p1 - p0 > 0.1]
    return out


def sample_times(ranges: list[tuple[float, float]], k: int) -> list[float]:
    """k times spread evenly over the ranges (each kept EDGE clear of its ends)."""
    rs = [(a + EDGE, b - EDGE) for a, b in ranges if b - a > 2 * EDGE + 0.05] or \
         [((a + b) / 2, (a + b) / 2 + 1e-3) for a, b in ranges]
    total = sum(b - a for a, b in rs)
    out = []
    for i in range(k):
        x = total * (i + 0.5) / k
        for a, b in rs:
            if x <= b - a:
                out.append(round(a + x, 3))
                break
            x -= b - a
    return sorted(set(out))


def pool(ws: Workspace, tl: dict) -> list[dict]:
    """Described shots with the output ranges where they can be grabbed, best first."""
    spans = timemap.picture_spans(tl)
    holes = blocked(tl)
    best: dict[str, dict] = {}
    for x in digest.clip_shots(ws, tl):
        vis = [(s["start"], s["end"]) for s in spans if s["clip"] == x["clip"]]
        ok = subtract(vis, holes)
        if not ok:
            continue
        score = x["highlight"] + (0.1 if x["faces"] else 0) + (0.05 if x["shot_type"] in FACE_TYPES else 0)
        item = {**x, "ranges": ok, "score": round(score, 3)}
        prev = best.get(x["shot"])
        if prev is None or sum(b - a for a, b in ok) > sum(b - a for a, b in prev["ranges"]):
            best[x["shot"]] = item
    return sorted(best.values(), key=lambda s: -s["score"])


def fallback_pool(tl: dict) -> list[dict]:
    """No descriptions: every scene's visible picture, in order."""
    spans = timemap.scene_spans(tl)
    holes = blocked(tl)
    return [{"shot": None, "clip": None, "scene": sid, "summary": "", "highlight": 0.0, "faces": 0,
             "shot_type": "", "ranges": subtract([(a, b)], holes), "score": 0.0}
            for sid, (a, b) in sorted(spans.items(), key=lambda kv: kv[1][0])]


def next_id(rec: dict, prefix: str) -> str:
    """A fresh id: never one used before in this folder, so a plan, a mask or an AI version that
    names an old frame can't silently point at a different picture."""
    n = [int(c["id"][1:]) for c in rec["candidates"] if c["id"].startswith(prefix) and c["id"][1:].isdigit()]
    n.append(int(rec.get("last_ids", {}).get(prefix, 0)))
    nxt = max(n) + 1
    rec.setdefault("last_ids", {})[prefix] = nxt
    return f"{prefix}{nxt:02d}"


def save_candidate(ws: Workspace, rec: dict, img: Image.Image, entry: dict) -> dict:
    d = tdir(ws) / "candidates"
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{entry['id']}.jpg"
    img.save(f, "JPEG", quality=95)
    entry = {**entry, "file": str(f.relative_to(ws.root)), "width": img.width, "height": img.height}
    rec["candidates"] = [c for c in rec["candidates"] if c["id"] != entry["id"]] + [entry]
    return entry


def write_sheet(ws: Workspace, rec: dict) -> Path:
    font = T.font_for("zh")
    items = []
    for c in rec["candidates"]:
        img = Image.open(ws.root / c["file"])
        at = f" {digest.fmt_time(c['at'])}" if c.get("at") is not None else ""
        tag = f" ★{c['highlight']:.2f}" if c.get("highlight") else ""
        face = " face" if c.get("faces") else ""
        origin = {"image": " photo", "ai": f" AI←{c.get('from', '')}",
                  "clip": f" {short_id(c.get('clip', ''))} @{c.get('clip_at', 0):.2f}s"}.get(c.get("origin", "film"), "")
        items.append((img, f"{c['id']}{at}{tag}{face}{origin}"))
    p = tdir(ws) / "candidates.jpg"
    T.contact_sheet(items, font).save(p, "JPEG", quality=88)
    return p


def cmd_candidates(ws: Workspace, a) -> int:
    tl = digest.timeline(ws)
    video, mode = source(ws, tl)
    items = pool(ws, tl)
    if not items:
        print("warn  no described shots (video-describe) — sampling every scene instead")
        items = fallback_pool(tl)
    rec = load_record(ws)
    # automatic film frames are picked again; photos, AI versions, clip frames and frames the user picked are kept
    keep = [c for c in rec["candidates"] if (c.get("origin") in ("image", "ai", "clip") or c.get("picked"))
            and (ws.root / c["file"]).exists()]
    gone = [c for c in rec["candidates"] if c not in keep]
    for c in gone:
        for f in (ws.root / c["file"], tdir(ws) / "masks" / f"{c['id']}.png",
                  tdir(ws) / "masks" / f"{c['id']}-cutout.png"):
            f.unlink(missing_ok=True)
    rec["candidates"] = keep
    for c in keep:
        if c.get("picked") and c.get("timeline_revision") not in (None, tl.get("revision")):
            print(f"warn  kept {c['id']} (picked at {digest.fmt_time(c['at'])} in revision {c['timeline_revision']}) "
                  "— check it is still in the film")
    stale = sorted({v.get("frame") for v in (read_json(plan_path(ws)).get("variants", [])
                                            if plan_path(ws).exists() else [])} & {c["id"] for c in gone})
    if stale:
        print(f"warn  the plan uses {', '.join(stale)}, which are replaced — choose new frames for those variants")
    picked = 0
    for x in items:
        if picked >= a.count:
            break
        best = None
        for t in sample_times(x["ranges"], SAMPLES):
            try:
                small = T.sharpness(grab(video, t, 640))
            except RuntimeError as e:
                print(f"warn  {e}")
                continue
            if best is None or small > best[1]:
                best = (t, small)
        if best is None:
            continue
        img = grab(video, best[0])
        if T.brightness(img) < 0.06:
            continue
        picked += 1
        save_candidate(ws, rec, img, {
            "id": next_id(rec, "F"), "origin": "film", "at": best[0], "timeline_revision": tl.get("revision"), "shot": x.get("shot"), "scene": x.get("scene"),
            "summary": x.get("summary", ""), "highlight": x.get("highlight", 0.0), "faces": x.get("faces", 0),
            "sharpness": round(best[1], 1)})
    rec["candidates"].sort(key=lambda c: (c.get("origin") != "film", c["id"]))
    rec.update({"timeline_revision": tl.get("revision"), "source": {"file": str(video.relative_to(ws.root)), "mode": mode}})
    tdir(ws).mkdir(parents=True, exist_ok=True)
    save_record(ws, rec)
    sheet = write_sheet(ws, rec)
    print(f"{picked} candidate frames from {video.relative_to(ws.root)} → {sheet.relative_to(ws.root)} (look at it)")
    for c in rec["candidates"]:
        at = digest.fmt_time(c["at"]) if c.get("at") is not None else "—"
        if c.get("origin") == "clip":
            at = f"{short_id(c.get('clip', ''))} {c.get('clip_at', 0):.2f}s"
        print(f"  {c['id']}  {at:>6}  {c.get('scene') or '':<4} ★{c.get('highlight', 0):.2f} faces {c.get('faces', 0)}  "
              f"{c.get('summary', '')}")
    return 0


def cmd_frame(ws: Workspace, a) -> int:
    rec = load_record(ws)
    if a.clip:
        if a.at is None or a.image:
            raise SystemExit("frame --clip needs --at (seconds in that clip), not --image")
        m = media_entry(ws, a.clip)
        for n in color_notes(m):
            print(f"warn  {n}")
        e = add_clip_frame(ws, rec, m, a.at, a.note)
    elif a.at is None and not a.image:
        raise SystemExit("frame needs --at, --image or --clip with --at")
    elif a.image:
        src = Path(a.image).expanduser()
        if not src.exists():
            raise SystemExit(f"{src} not found")
        img = Image.open(src).convert("RGB")
        e = save_candidate(ws, rec, img, {"id": next_id(rec, "P"), "origin": "image", "summary": src.name})
    else:
        tl = digest.timeline(ws)
        video, _ = source(ws, tl)
        hit = timemap.output_to_source(tl, a.at)
        scene = hit[0].get("scene") if hit else None
        for o in tl.get("overlays") or []:
            if o["at"] <= a.at < o["at"] + o["duration"]:
                print(f"warn  place card {o.get('id', '')} is on screen at {a.at:g} s — it will be in the frame")
        e = save_candidate(ws, rec, grab(video, a.at), {"id": next_id(rec, "F"), "origin": "film", "at": a.at,
                                                        "scene": scene, "summary": a.note or "", "picked": True,
                                                        "timeline_revision": tl.get("revision")})
    save_record(ws, rec)
    write_sheet(ws, rec)
    print(f"added {e['id']} ({e['width']}×{e['height']}) → {e['file']}")
    return 0


# ------------------------------------------------------------------ any clip, frame by frame

def media_entry(ws: Workspace, name: str) -> dict:
    """The clip of .edit/media/index.json named by its id or file name (with or without extension)."""
    if not ws.media_index.exists():
        raise SystemExit("no .edit/media/index.json — run video-ingest first")
    media = read_json(ws.media_index, "media-index")["media"]
    key = Path(name).name.lower()
    hits = [m for m in media if key in {m["id"].lower(), Path(m["path"]).name.lower(), Path(m["path"]).stem.lower()}
            or Path(key).stem == Path(m["path"]).stem.lower()]
    hits = hits or [m for m in media if short_id(m["id"]).lower() in (key, Path(key).stem)]    # DJI_0124
    if len(hits) > 1:
        raise SystemExit(f"'{name}' matches {', '.join(m['id'] for m in hits[:5])} — give the full media id")
    if not hits:
        raise SystemExit(f"no clip '{name}' in .edit/media/index.json")
    if hits[0].get("kind", "video") != "video":
        raise SystemExit(f"{hits[0]['id']} is {hits[0].get('kind')}, not a video clip")
    return hits[0]


def color_notes(m: dict) -> list[str]:
    """What the clip's colour means for a frame taken straight from the original."""
    guess = (m.get("color") or {}).get("guess", "rec709")
    if guess in ("hlg", "pq"):
        if ffmpeg.missing_filters(["zscale", "tonemap"]):
            return [f"{m['id']} is HDR ({guess.upper()}) and this ffmpeg has no zscale — the frame will look washed out"]
        return [f"{m['id']} is HDR ({guess.upper()}) — tone-mapped to Rec.709 like its proxy; compare with the film"]
    if guess in ("dlogm", "log_other"):
        return [f"{m['id']} looks like log footage ({guess}) — the frame is ungraded and flat; grade it before "
                "using it, or take the frame from the render (frame --at) if it is in the cut"]
    return []


def clip_filters(m: dict) -> list[str]:
    guess = (m.get("color") or {}).get("guess")
    return [HDR_TO_709] if guess in ("hlg", "pq") and not ffmpeg.missing_filters(["zscale", "tonemap"]) else []


def clip_time(m: dict, t: float) -> float:
    dur = float(m.get("duration") or 0)
    if t < 0 or (dur and t > dur):
        raise SystemExit(f"{m['id']} is {dur:.2f} s long — {t:g} s is outside it")
    return t


def add_clip_frame(ws: Workspace, rec: dict, m: dict, t: float, note: str | None = None) -> dict:
    """A full-size frame of the original clip at `t` s (in the clip) as candidate C01 …"""
    t = clip_time(m, t)
    img = grab(ws.root / m["path"], t, filters=clip_filters(m))
    return save_candidate(ws, rec, img, {
        "id": next_id(rec, "C"), "origin": "clip", "at": None, "clip": m["id"], "clip_at": round(t, 3),
        "summary": note or f"{m['id']} at {t:.2f} s", "sharpness": round(T.sharpness(img), 1)})


def burst_frames(video: Path, t0: float, t1: float, fps: float, filters: list[str]) -> list[tuple[float, Image.Image]]:
    """Every 1/fps s from t0 to t1, BURST_W wide, in one ffmpeg pass."""
    import tempfile
    n = int((t1 - t0) * fps + 1e-6) + 1
    with tempfile.TemporaryDirectory() as tmp:
        vf = ",".join([*filters, f"fps={fps}", f"scale={BURST_W}:-2"])
        ffmpeg.run(["-ss", f"{t0:.3f}", "-i", str(video), "-t", f"{t1 - t0 + 1 / fps:.3f}", "-vf", vf,
                    "-frames:v", str(n), str(Path(tmp) / "f%04d.png")])
        files = sorted(Path(tmp).glob("f*.png"))
        return [(round(t0 + i / fps, 3), Image.open(f).convert("RGB")) for i, f in enumerate(files)]


def face_detector():
    """OpenCV's YuNet (the model video-quality uses), or None when OpenCV or the model is missing."""
    import os
    os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")
    try:
        import cv2
    except ImportError:
        return None
    if not FACE_MODEL.exists() or not hasattr(cv2, "FaceDetectorYN"):
        return None
    return cv2.FaceDetectorYN.create(str(FACE_MODEL), "", (320, 320), score_threshold=0.7)


def largest_face(det, img: Image.Image) -> tuple[int, int, int, int] | None:
    import cv2
    import numpy as np
    a = cv2.cvtColor(np.asarray(img), cv2.COLOR_RGB2BGR)
    det.setInputSize((a.shape[1], a.shape[0]))
    _, found = det.detect(a)
    if found is None or not len(found):
        return None
    x, y, w, h = max(found, key=lambda f: f[2] * f[3])[:4]
    return int(x), int(y), int(w), int(h)


def faces_in(det, img: Image.Image, min_h: int = 48) -> list[tuple[int, int, int, int]]:
    """Every face in the picture at least `min_h` px tall (x, y, w, h): people far away don't count."""
    import cv2
    import numpy as np
    a = cv2.cvtColor(np.asarray(img), cv2.COLOR_RGB2BGR)
    det.setInputSize((a.shape[1], a.shape[0]))
    _, found = det.detect(a)
    boxes = [tuple(int(v) for v in f[:4]) for f in (found if found is not None else [])]
    return [b for b in boxes if b[3] >= min_h]


def face_window(box: tuple[int, int, int, int], size: tuple[int, int], grow: float = 1.8) -> tuple[int, int, int, int]:
    """A square around the face, `grow` times its size, inside the picture."""
    x, y, w, h = box
    side = int(max(w, h) * grow)
    cx, cy = x + w / 2, y + h / 2
    left = int(min(max(cx - side / 2, 0), max(size[0] - side, 0)))
    top = int(min(max(cy - side / 2, 0), max(size[1] - side, 0)))
    return left, top, min(left + side, size[0]), min(top + side, size[1])


def cmd_burst(ws: Workspace, a) -> int:
    m = media_entry(ws, a.clip)
    t0, t1 = clip_time(m, a.start), clip_time(m, min(a.end, float(m.get("duration") or a.end)))
    if t1 <= t0 or a.fps <= 0:
        raise SystemExit("burst needs --from before --to and a positive --fps")
    if (t1 - t0) * a.fps > 120:
        raise SystemExit(f"{(t1 - t0) * a.fps:.0f} frames — keep a burst to a few seconds (≤ 120 frames)")
    for n in color_notes(m):
        print(f"warn  {n}")
    proxy = ws.root / m["proxy"] if m.get("proxy") and (ws.root / m["proxy"]).exists() else None
    video = proxy or ws.root / m["path"]
    frames = burst_frames(video, t0, t1, a.fps, [] if proxy else clip_filters(m))
    if not frames:
        raise SystemExit(f"ffmpeg read no frames of {m['id']} between {t0:g} and {t1:g} s")
    rows = [{"t": t, "img": img, "sharp": T.sharpness(img), "face": None, "face_sharp": None} for t, img in frames]
    det = face_detector() if a.face else None
    if a.face and det is None:
        print("warn  no face detector here (OpenCV with FaceDetectorYN) — no face crops")
    if det is not None:
        for r in rows:
            box = largest_face(det, r["img"])
            if box:
                r["face"] = face_window(box, r["img"].size)                  # the crop shown
                r["face_sharp"] = T.sharpness(r["img"].crop(face_window(box, r["img"].size, 1.0)))
    faces = [r for r in rows if r["face"]]
    # both count: the whole frame (a hand moving blurs it) and the face (eyes, mouth)
    top = max(r["sharp"] for r in rows) or 1
    top_face = max((r["face_sharp"] for r in faces), default=0) or 1
    for r in rows:
        r["score"] = r["sharp"] / top if not faces else (r["sharp"] / top + (r["face_sharp"] or 0) / top_face) / 2
    ranked = sorted(rows, key=lambda r: -r["score"])
    for i, r in enumerate(ranked, 1):
        r["rank"] = i
    font = T.font_for("zh")
    stem = f"burst-{m['id']}-{t0:g}-{t1:g}"
    out = tdir(ws)
    out.mkdir(parents=True, exist_ok=True)
    grid = out / f"{stem}.jpg"
    T.grid([(r["img"], f"{r['t']:.2f}s #{r['rank']}") for r in rows], font).save(grid, "JPEG", quality=88)
    src = "proxy" if proxy else "original"
    print(f"{len(rows)} frames of {m['id']} from {t0:g} to {t1:g} s ({src}) → {grid.relative_to(ws.root)} (look at it)")
    if faces:
        fgrid = out / f"{stem}-faces.jpg"
        tiles = [(r["img"].crop(r["face"]).resize((240, 240), Image.LANCZOS), f"{r['t']:.2f}s #{r['rank']}")
                 for r in rows if r["face"]]
        T.grid(tiles, font, cols=8, tile_w=240).save(fgrid, "JPEG", quality=88)
        print(f"face in {len(faces)}/{len(rows)} frames → {fgrid.relative_to(ws.root)} (eyes open, mouth, expression)")
    elif det is not None:
        print("no face found in these frames")
    print("  rank   time   frame" + ("    face" if faces else ""))
    for r in ranked:
        fs = f"  {r['face_sharp']:6.1f}" if r["face_sharp"] is not None else ("       —" if faces else "")
        print(f"  {r['rank']:>4}  {r['t']:5.2f}  {r['sharp']:6.1f}{fs}")
    if a.pick:
        rec = load_record(ws)
        for t in a.pick:
            e = add_clip_frame(ws, rec, m, t, a.note)
            print(f"added {e['id']} ({e['width']}×{e['height']}, {m['id']} at {t:g} s) → {e['file']}")
        save_record(ws, rec)
        write_sheet(ws, rec)
    else:
        print(f"sharpest first; pick by what reads best, then: thumbnail.py burst ... --pick SECONDS "
              f"(or frame --clip {m['id']} --at SECONDS)")
    return 0


# ------------------------------------------------------------------ the person, across all the footage

def frontal(face) -> float:
    """1 when the nose sits midway between the eyes, 0 in profile (YuNet's landmarks)."""
    right_eye, left_eye, nose = float(face[4]), float(face[6]), float(face[8])
    span = abs(left_eye - right_eye)
    return max(0.0, 1 - 2 * abs(nose - (left_eye + right_eye) / 2) / span) if span > 1 else 0.0


def best_moments(rows: list[dict], every: float, most: int) -> list[dict]:
    """The best row of each `every` seconds (longer steps when that gives more than `most`), in time
    order. Spread over the clip on purpose: a smile is often at its end and not the sharpest frame."""
    if not rows:
        return []
    t0 = min(r["t"] for r in rows)
    step = max(every, (max(r["t"] for r in rows) - t0 + 1e-3) / most)
    best: dict[int, dict] = {}
    for r in rows:
        k = int((r["t"] - t0) / step)
        if k not in best or r["score"] > best[k]["score"]:
            best[k] = r
    return [best[k] for k in sorted(best)]


def clip_faces(ws: Workspace, m: dict, fps: float, every: float, most: int) -> list[dict]:
    """One clip's clearest, most frontal moment per `every` s of its largest face: [{clip, t, score, img}]."""
    import cv2
    import numpy as np
    det = face_detector()                                   # one per clip: a detector is not thread-safe
    proxy = ws.root / m["proxy"] if m.get("proxy") and (ws.root / m["proxy"]).exists() else None
    rows = []
    for t, img in burst_frames(proxy or ws.root / m["path"], 0, max(0.0, float(m["duration"]) - 1 / fps), fps,
                               [] if proxy else clip_filters(m)):
        a = cv2.cvtColor(np.asarray(img), cv2.COLOR_RGB2BGR)
        det.setInputSize((a.shape[1], a.shape[0]))
        _, found = det.detect(a)
        if found is None or not len(found):
            continue
        f = max(found, key=lambda f: f[2] * f[3])
        box = tuple(int(v) for v in f[:4])
        if box[3] < FACE_MIN * img.height:
            continue
        rows.append({"clip": m["id"], "t": t, "sharp": T.sharpness(img.crop(face_window(box, img.size, 1.0))),
                     "frontal": frontal(f), "img": img.crop(face_window(box, img.size, 2.0)).resize((240, 240), Image.LANCZOS)})
    top = max((r["sharp"] for r in rows), default=0) or 1
    for r in rows:
        r["score"] = r["sharp"] / top * (0.4 + 0.6 * r["frontal"])
    return best_moments(rows, every, most)


def cmd_faces(ws: Workspace, a) -> int:
    from concurrent.futures import ThreadPoolExecutor
    if face_detector() is None:
        print("no face detector here (OpenCV with FaceDetectorYN) — use burst on the talking clips instead")
        return 1
    if not ws.media_index.exists():
        raise SystemExit("no .edit/media/index.json — run video-ingest first")
    if a.clip:
        media = [media_entry(ws, c) for c in a.clip]
    else:
        media = [m for m in read_json(ws.media_index, "media-index")["media"] if m.get("kind", "video") == "video"
                 and Path(m["path"]).parts[:1] != ("voiceover",) and has_face(ws, m["id"])]
    if not media:
        print("no clip with a face in it (video-quality counts them)")
        return 1
    with ThreadPoolExecutor(max_workers=4) as pool:
        per_clip = list(pool.map(lambda m: clip_faces(ws, m, a.fps, a.every, a.most), media))
    shown = [r for rows in per_clip for r in rows]
    out = tdir(ws)
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("faces-*.jpg"):
        old.unlink()
    font = T.font_for("zh")
    for k in range(0, len(shown), FACES_PER_SHEET):
        f = out / f"faces-{k // FACES_PER_SHEET + 1}.jpg"
        T.grid([(r["img"], f"{short_id(r['clip'])} {r['t']:.1f}s") for r in shown[k:k + FACES_PER_SHEET]],
               font, cols=8, tile_w=240).save(f, "JPEG", quality=88)
        print(f.relative_to(ws.root))
    print(f"{len(shown)} moments from {sum(1 for r in per_clip if r)} of {len(media)} clips, in shooting order. "
          "Look at every sheet: the clearest, most frontal frame of each second is picked here; the smile, open "
          "eyes and flattering light are yours to see.")
    print("Then: burst --clip CLIP --from … --to … --face for the best two or three, --pick the frames, and show "
          "the user the same design with each face side by side.")
    return 0


def has_face(ws: Workspace, mid: str) -> bool:
    """video-quality found a face in one of the clip's shots (True when the clip was not scored)."""
    q = ws.analysis(mid) / "quality.json"
    return not q.exists() or any(s.get("faces") for s in read_json(q).get("shots", []))


# ------------------------------------------------------------------ render

TEXT_KEYS = ("text", "subtext", "badge", "pill", "label")


def check_plan(plan: dict, rec: dict, lang: str | None, only: set[str] | None = None,
               notes: list[str] | None = None) -> tuple[list[dict], list[str]]:
    """The variants to draw (localized texts in place of the original's when `lang` is given) and
    the problems that stop the render. `only` limits both to those ids; `notes` collects warnings."""
    cands = {c["id"]: c for c in rec["candidates"]}
    errors, out, seen = [], [], set()
    notes = notes if notes is not None else []
    loc = (plan.get("localized") or {}).get(lang, {}) if lang else {}
    if lang and not loc:
        errors.append(f"no localized.{lang} texts in the plan (video-localize writes them)")
    for v in plan.get("variants", []):
        vid = v.get("id", "")
        if only and vid not in only:
            continue
        if vid in seen:
            errors.append(f"{vid}: two variants with this id")
        seen.add(vid)
        if v.get("frame") not in cands:
            errors.append(f"{vid}: frame {v.get('frame')} is not a candidate (have {', '.join(cands) or 'none'})")
        if v.get("person") and v["person"].get("frame") not in cands:
            errors.append(f"{vid}: person.frame {v['person'].get('frame')} is not a candidate — add it with frame or burst --pick")
        t = v.get("template", "bold")
        if t not in T.TEMPLATES:
            errors.append(f"{vid}: no template '{t}' ({', '.join(T.TEMPLATES)})")
        if lang:
            if vid not in loc and t != "clean":
                errors.append(f"{vid}: no {lang} text in localized.{lang}")
                continue
            tr = {k: val for k, val in (loc.get(vid) or {}).items() if k in TEXT_KEYS}
            left = [k for k in TEXT_KEYS if T.has_text(v.get(k)) and not T.has_text(tr.get(k))]
            if left and t != "clean":
                notes.append(f"{vid}: no {lang} {' / '.join(left)} in localized.{lang} — left out, not drawn in the "
                             "original language (add it there to keep it)")
            v = {**{k: val for k, val in v.items() if k not in TEXT_KEYS}, **tr}
        need = T.needs(t)
        if need == "text" and not T.has_text(v.get("text")):
            errors.append(f"{vid}: no text — template '{t}' draws a headline"
                          + (" (a subtext alone isn't drawn)" if T.has_text(v.get("subtext")) else "")
                          + "; add text, or use 'badge' for a badge alone, or 'clean' for no text")
        elif need and not (T.has_text(v.get("text")) or T.has_text(v.get("badge")) or T.has_text(v.get("subtext"))):
            errors.append(f"{vid}: no text (use template 'clean' for a picture without text)")
        pos = v.get("position", "auto")
        if t in T.POSITIONS and pos not in T.POSITIONS[t]:
            errors.append(f"{vid}: template '{t}' has no '{pos}' position ({', '.join(T.POSITIONS[t])})")
        for k in ("accent", "pill_color"):
            if v.get(k):
                try:
                    T.hex_rgb(v[k])
                except ValueError as e:
                    errors.append(f"{vid}: {k} {e}")
        out.append(v)
    if only and not out and not errors:
        errors.append(f"no variant {', '.join(sorted(only))} in the plan")
    if len(out) > T.MAX_VARIANTS:
        errors.append(f"{len(out)} variants — draw at most {T.MAX_VARIANTS}; drop the weakest ideas")
    elif len(out) > 3 and not only:
        notes.append(f"{len(out)} variants — fine to compare, but `choose` takes at most 3 (YouTube's Test & Compare)")
    return out, errors


def series_labels(ws: Workspace, plan: dict, variants: list[dict], lang: str | None, errors: list[str]) -> None:
    """Fill `label` of the variants with `series: true` from the channel's series (in `lang`), unless the
    plan (or its localized texts) gives one."""
    want = [v for v in variants if v.get("series") and not T.has_text(v.get("label"))]
    if not want:
        return
    _, ch = channel.load(ws)
    s, n = channel.series_of(ws)
    text = channel.series_label(s, n, lang or (ch or {}).get("language"))
    if not text:
        errors.append("series: true but no label — link the video to its series and episode "
                      "(youtube-metadata: metadata.py series use ID --n N; the series needs a label in channel.json)"
                      if not s or not s.get("label") or n is None else
                      f"series: true but channel.json series {s['id']} has no label for {lang}")
        return
    for v in want:
        v["label"] = text


def variant_key(v: dict, frame_file: Path, mask: Path | None, font: Path | None, brand: dict,
                person: tuple[Path, Path] | None = None) -> str:
    h = hashlib.sha256()
    h.update(json.dumps({"v": v, "font": str(font), "brand": brand, "ver": THUMB_VERSION}, sort_keys=True,
                        ensure_ascii=False).encode())
    h.update(frame_file.read_bytes())
    for f in (mask, *(person or ())):
        if f:
            h.update(f.read_bytes())
    return h.hexdigest()[:16]


def film_title(ws: Workspace, lang: str | None) -> str:
    if ws.metadata.exists():
        m = read_json(ws.metadata)
        c = m.get("compiled") or {}
        if lang:
            return ((c.get("localizations") or {}).get(lang) or {}).get("title") or \
                   ((m.get("localizations") or {}).get(lang) or {}).get("title", "")
        return c.get("title") or m.get("title", "")
    return digest.outline_title(ws)


def cmd_render(ws: Workspace, a) -> int:
    if not plan_path(ws).exists():
        print("no .edit/plan/thumbnails.json — write the variants first (SKILL.md step 3)")
        return 1
    plan = read_json(plan_path(ws), "thumbnail-plan")
    rec = load_record(ws)
    notes: list[str] = []
    only = {x.strip() for x in a.only.split(",") if x.strip()} if a.only else None
    variants, errors = check_plan(plan, rec, a.lang, only, notes)
    series_labels(ws, plan, variants, a.lang, errors)
    _, ch = channel.load(ws)
    brand = (ch or {}).get("brand") or {}
    for c in (brand.get("colors") or [])[:1]:
        try:
            T.hex_rgb(c)
        except ValueError as e:
            errors.append(f"channel.json brand.colors: {e}")
    lang = a.lang or (ch or {}).get("language") or "zh-TW"
    texts = {v["id"]: " ".join(T.has_text(v.get(k)) for k in TEXT_KEYS) for v in variants}
    # one font for every variant of this language, chosen for the characters they really use
    # (Simplified Chinese in a Traditional-only font loses characters)
    font = T.font_for(lang, brand.get("font", ""), " ".join(texts.values()))
    for v in variants:
        gone = T.missing_glyphs(font, texts[v["id"]])
        if gone:
            errors.append(f"{v['id']}: {'no font found' if font is None else font.name + ' has no glyphs'} for "
                          f"'{gone[:12]}' — install a Noto Sans font for {lang} (Noto Sans SC for Simplified "
                          "Chinese, fonts.google.com) or set EDITKIT_THUMB_FONT")
    # project.json avoid_terms: never on a thumbnail, in any language (the plan's translations too)
    shown = {f"{v['id']}{'.' + a.lang if a.lang else ''} {k}": T.plain(T.has_text(v.get(k)))
             for v in variants for k in TEXT_KEYS}
    shown |= {f"localized.{code}.{vid} {k}": T.plain(T.has_text(t))
              for code, vs in (plan.get("localized") or {}).items() for vid, texts in (vs or {}).items()
              for k, t in (texts or {}).items() if k in TEXT_KEYS}
    errors += avoid.describe(avoid.find(shown, avoid.load(ws.root)))
    for e in errors:
        print(f"ERROR {e}")
    if errors:
        return 1
    for n in notes:
        print(f"warn  {n}")
    cands = {c["id"]: c for c in rec["candidates"]}
    suffix = f".{a.lang}" if a.lang else ""
    tl = digest.timeline(ws)
    made, total_warn = [], 0
    det = None
    for v in variants:
        c = cands[v["frame"]]
        frame_file = ws.root / c["file"]
        mask_file = tdir(ws) / "masks" / f"{v['frame']}.png"
        if v.get("cutout") and not mask_file.exists():
            print(f"ERROR {v['id']}: cutout needs a mask — run: uv run scripts/cutout.py {v['frame']}")
            return 1
        mask = mask_file if v.get("cutout") else None
        person = None
        if v.get("person"):
            pid = v["person"]["frame"]
            person = (ws.root / cands[pid]["file"], tdir(ws) / "masks" / f"{pid}.png")
            if not person[1].exists():
                print(f"ERROR {v['id']}: the person needs a mask — run: uv run scripts/cutout.py {pid}")
                return 1
        key = variant_key(v, frame_file, mask, font, brand, person)
        out = tdir(ws) / f"{v['id']}{suffix}.jpg"
        old = next((r for r in rec["rendered"] if r["id"] == v["id"] and r.get("lang") == a.lang), None)
        if old and old.get("key") == key and out.exists():
            img = Image.open(out).convert("RGB")
            warns = old.get("warnings", [])
        else:
            try:
                img, layout = T.render(Image.open(frame_file), v, font, brand, Image.open(mask) if mask else None,
                                       (Image.open(person[0]), Image.open(person[1])) if person else None)
            except ValueError as e:
                print(f"ERROR {v['id']}: {e}")
                return 1
            warns = T.checks(layout, " ".join(filter(None, [v.get("text"), v.get("badge")])), lang)
            if v.get("template", "bold") != "clean":
                det = det if det is not None else (face_detector() or False)
                if det:
                    warns += T.face_overlaps(layout, faces_in(det, layout["picture"]))
            out.write_bytes(T.jpeg_under(img))
            entry = {"id": v["id"], "lang": a.lang, "file": str(out.relative_to(ws.root)), "frame": v["frame"],
                     "template": v.get("template", "bold"), "text": v.get("text", ""), "subtext": v.get("subtext", ""),
                     "ai": c.get("origin") == "ai", "key": key, "warnings": warns, "made_at": now(),
                     "bytes": out.stat().st_size}
            rec["rendered"] = [r for r in rec["rendered"] if not (r["id"] == v["id"] and r.get("lang") == a.lang)] + [entry]
        made.append((v["id"], img))
        total_warn += len(warns)
        print(f"{v['id']}{suffix}: {out.relative_to(ws.root)} ({out.stat().st_size // 1024} KB) — "
              f"{v.get('template', 'bold')} on {v['frame']}: {v.get('text', '')!r}")
        for w in warns:
            print(f"  warn  {w}")
    if made:
        sheet = T.preview(made, film_title(ws, a.lang) or "(title)", (ch or {}).get("name", "") or "channel",
                          digest.fmt_time(tl["settings"]["duration"]), font)
        p = tdir(ws) / f"preview{suffix}.jpg"
        sheet.save(p, "JPEG", quality=90)
        print(f"\npreview as YouTube shows it: {p.relative_to(ws.root)} — look at it, then show the user"
              + (f" ({total_warn} warning(s) above)" if total_warn else ""))
    save_record(ws, rec)
    return 0


def cmd_choose(ws: Workspace, a) -> int:
    rec = load_record(ws)
    have = {r["id"] for r in rec["rendered"] if not r.get("lang") and (ws.root / r["file"]).exists()}
    miss = [i for i in a.ids if i not in have]
    if miss:
        print(f"not rendered: {', '.join(miss)} (have {', '.join(sorted(have)) or 'none'})")
        return 1
    ids = list(dict.fromkeys(a.ids))
    if len(ids) > 3:
        print("YouTube's Test & Compare takes at most 3 thumbnails")
        return 1
    rec["chosen"] = ids
    rec["chosen_at"] = now()
    save_record(ws, rec)
    print(f"chosen: {', '.join(rec['chosen'])} — {rec['chosen'][0]} is the one set by youtube-publish; "
          + ("the others go into Test & Compare in YouTube Studio" if len(rec["chosen"]) > 1 else "only one"))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("candidates")
    s.add_argument("--count", type=int, default=12)
    s = sub.add_parser("frame")
    g = s.add_mutually_exclusive_group()
    g.add_argument("--at", type=float, help="output seconds (or seconds in --clip)")
    g.add_argument("--image", help="a photo to use as a candidate")
    s.add_argument("--clip", help="media id or file name of any clip: --at is then seconds in that clip")
    s.add_argument("--note", help="what the frame shows (for the sheet)")
    s = sub.add_parser("burst")
    s.add_argument("--clip", required=True, help="media id or file name")
    s.add_argument("--from", dest="start", type=float, required=True, help="seconds in the clip")
    s.add_argument("--to", dest="end", type=float, required=True)
    s.add_argument("--fps", type=float, default=6)
    s.add_argument("--face", action="store_true", help="also a grid of face crops, ranked by face sharpness")
    s.add_argument("--pick", type=float, action="append", help="add the frame at these clip seconds as candidates")
    s.add_argument("--note", help="what the picked frame shows (for the sheet)")
    s = sub.add_parser("faces", help="contact sheets of the person's best moments in all the footage")
    s.add_argument("--clip", nargs="+", help="only these clips (default: every clip with a face)")
    s.add_argument("--every", type=float, default=1, help="one face per this many seconds (default 1)")
    s.add_argument("--most", type=int, default=16, help="faces per clip at most (default 16)")
    s.add_argument("--fps", type=float, default=3)
    s = sub.add_parser("render")
    s.add_argument("--lang", help="draw the localized texts of this language (video-localize)")
    s.add_argument("--only")
    s = sub.add_parser("choose")
    s.add_argument("ids", nargs="+")
    a = ap.parse_args()
    ws = Workspace(a.root) if a.root else Workspace()
    try:
        return {"candidates": cmd_candidates, "frame": cmd_frame, "burst": cmd_burst, "faces": cmd_faces, "render": cmd_render,
                "choose": cmd_choose}[a.cmd](ws, a)
    except (FileNotFoundError, RuntimeError, ValueError) as e:      # ValueError: a file that fails its schema
        print(e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
