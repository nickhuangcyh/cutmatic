# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "scenedetect>=0.6.4", "opencv-python-headless>=4.9", "pillow>=10"]
# ///
"""Split every clip into shots, grab keyframes and build labelled contact sheets.

    uv run scripts/scenes.py [--root DIR] [--media ID ...] [--max-shot 15] [--jobs N] [--force]

Reads `.edit/media/index.json` (run video-ingest first). For each video writes
`.edit/analysis/<id>/scenes.json`, `frames/*.jpg` and `sheet-NN.jpg`.
Works on proxies when they exist (fast, already rotated), else on the original.
"""

from __future__ import annotations

import argparse
import os
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace  # noqa: E402

THUMB_W = 320
FRAMES_PER_SHOT = 3          # at 15 %, 50 %, 85 % of the shot
SHOTS_PER_SHEET = 20         # 2 shots per row x 10 rows -> ~1920 x 2000 px
MIN_SHOT = 0.6               # seconds; shorter detections are merged into the previous shot


def detect(path: str, threshold: float) -> tuple[list[tuple[float, float]], float]:
    from scenedetect import AdaptiveDetector, SceneManager, open_video

    video = open_video(path)
    sm = SceneManager()
    sm.add_detector(AdaptiveDetector(adaptive_threshold=threshold, min_scene_len=int(MIN_SHOT * video.frame_rate)))
    sm.detect_scenes(video, show_progress=False)
    duration = video.duration.get_seconds()
    cuts = [(s.get_seconds(), e.get_seconds()) for s, e in sm.get_scene_list()]
    return (cuts or [(0.0, duration)]), duration


def split_long(shots: list[tuple[float, float]], max_shot: float) -> list[tuple[float, float, bool]]:
    """Long takes (walking shots, talking heads) become even sub-shots so they can be picked from."""
    out = []
    for s, e in shots:
        n = max(1, round((e - s) / max_shot)) if max_shot > 0 else 1
        step = (e - s) / n
        out += [(s + i * step, s + (i + 1) * step, n > 1) for i in range(n)]
    return out


def grab(path: str, times: list[float], dest: list[Path]) -> None:
    import cv2

    cap = cv2.VideoCapture(path)
    for t, d in zip(times, dest):
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, frame = cap.read()
        if not ok:
            continue
        h, w = frame.shape[:2]
        frame = cv2.resize(frame, (THUMB_W, max(2, int(h * THUMB_W / w))), interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(d), frame, [cv2.IMWRITE_JPEG_QUALITY, 82])
    cap.release()


def fmt(t: float) -> str:
    m, s = divmod(t, 60)
    return f"{int(m):02d}:{s:04.1f}"


def build_sheets(media_id: str, shots: list[dict], out_dir: Path, root: Path) -> list[dict]:
    from PIL import Image, ImageDraw, ImageFont

    try:
        font = ImageFont.load_default(size=22)
    except TypeError:  # Pillow < 10.1
        font = ImageFont.load_default()
    sheets = []
    for n, i in enumerate(range(0, len(shots), SHOTS_PER_SHEET), 1):
        chunk = shots[i:i + SHOTS_PER_SHEET]
        thumbs = [[Image.open(root / k["path"]) for k in s["keyframes"] if (root / k["path"]).exists()] for s in chunk]
        th = max((im.height for row in thumbs for im in row), default=180)
        label_h, cell_w = 30, THUMB_W * FRAMES_PER_SHOT + 12
        rows = (len(chunk) + 1) // 2
        sheet = Image.new("RGB", (cell_w * 2, rows * (th + label_h)), (24, 24, 24))
        draw = ImageDraw.Draw(sheet)
        for j, (shot, ims) in enumerate(zip(chunk, thumbs)):
            x0, y0 = (j % 2) * cell_w, (j // 2) * (th + label_h)
            label = f"{shot['id'].split(':')[-1]}  {fmt(shot['start'])} - {fmt(shot['end'])}"
            draw.text((x0 + 6, y0 + 4), label, fill=(255, 220, 0), font=font)
            for k, im in enumerate(ims):
                sheet.paste(im, (x0 + k * THUMB_W, y0 + label_h))
        p = out_dir / f"sheet-{n:02d}.jpg"
        sheet.save(p, quality=85)
        sheets.append({"path": p.relative_to(root).as_posix(), "shots": [s["id"] for s in chunk]})
    return sheets


def process(media: dict, root: str, edit: str, threshold: float, max_shot: float) -> tuple[str, int, str | None]:
    root_p = Path(root)
    ws = Workspace(root_p)
    src = media.get("proxy") or media["path"]
    path = str(root_p / src)
    out_dir = ws.analysis(media["id"])
    frames = out_dir / "frames"
    frames.mkdir(parents=True, exist_ok=True)
    try:
        raw, duration = detect(path, threshold)
    except Exception as e:  # noqa: BLE001 — report and continue with other clips
        return media["id"], 0, f"detection failed: {e}"
    shots = []
    for n, (s, e, split) in enumerate(split_long(raw, max_shot), 1):
        sid = f"{media['id']}:s{n:03d}"
        times = [s + (e - s) * f for f in (0.15, 0.5, 0.85)][:FRAMES_PER_SHOT]
        dests = [frames / f"s{n:03d}-{k}.jpg" for k in range(len(times))]
        shots.append({"id": sid, "start": round(s, 3), "end": round(e, 3), "split_from_long_take": split,
                      "keyframes": [{"t": round(t, 3), "path": d.relative_to(root_p).as_posix()} for t, d in zip(times, dests)]})
    grab(path, [k["t"] for s in shots for k in s["keyframes"]], [root_p / k["path"] for s in shots for k in s["keyframes"]])
    sheets = build_sheets(media["id"], shots, out_dir, root_p)
    write_json(out_dir / "scenes.json", {
        "version": 1, "media": media["id"], "detector": f"pyscenedetect-adaptive(threshold={threshold}), max_shot={max_shot}s",
        "source": src, "source_fingerprint": media.get("fingerprint"), "duration": round(duration, 3),
        "shots": shots, "sheets": sheets}, schema="scenes")
    return media["id"], len(shots), None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root")
    ap.add_argument("--media", nargs="*", help="only these media ids")
    ap.add_argument("--threshold", type=float, default=3.0, help="AdaptiveDetector threshold; lower = more cuts (default 3.0)")
    ap.add_argument("--max-shot", type=float, default=15.0, help="split takes longer than this into sub-shots (s); 0 = never")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    ws = Workspace(args.root)
    if not ws.media_index.exists():
        print("No .edit/media/index.json — run video-ingest first.")
        return 1
    media = [m for m in read_json(ws.media_index)["media"] if m["kind"] == "video"]
    if args.media:
        media = [m for m in media if m["id"] in set(args.media)]
    todo = []
    for m in media:
        out = ws.analysis(m["id"]) / "scenes.json"
        if out.exists() and not args.force:
            prev = read_json(out)
            if prev.get("source_fingerprint") == m.get("fingerprint") and prev.get("source") == (m.get("proxy") or m["path"]):
                continue
        todo.append(m)
    print(f"{len(media) - len(todo)} up to date, detecting shots in {len(todo)} clip(s)…", file=sys.stderr)
    total, failed = 0, []
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        futs = [pool.submit(process, m, str(ws.root), str(ws.edit), args.threshold, args.max_shot) for m in todo]
        for f in as_completed(futs):
            mid, n, err = f.result()
            total += n
            if err:
                failed.append(f"{mid}: {err}")
            print(f"  {mid}: {'FAILED ' + err if err else f'{n} shots'}", file=sys.stderr)
    all_shots = sum(len(read_json(ws.analysis(m["id"]) / "scenes.json")["shots"])
                    for m in media if (ws.analysis(m["id"]) / "scenes.json").exists())
    print(f"\n{all_shots} shots across {len(media)} clips. Contact sheets: .edit/analysis/<id>/sheet-NN.jpg")
    for f in failed:
        print(f"  failed {f}")
    return 1 if failed and len(failed) == len(todo) else 0


if __name__ == "__main__":
    sys.exit(main())
