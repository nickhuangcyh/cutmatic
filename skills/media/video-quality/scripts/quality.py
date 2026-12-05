# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "opencv-python-headless>=4.9", "numpy>=1.26"]
# ///
"""Score every shot for technical usability: sharpness, stability, exposure, faces.

    uv run scripts/quality.py [--root DIR] [--media ID ...] [--min-score 0.45] [--jobs N] [--force]

Reads `.edit/analysis/<id>/scenes.json` (run video-scenes first) and the proxies,
writes `.edit/analysis/<id>/quality.json`. This is a pre-filter: it removes shots
that are obviously unusable (blurry, shaking, black, blown out) so the expensive
semantic look (video-describe) only spends effort on candidates. It never judges
whether a shot is *interesting*.
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace  # noqa: E402

BURSTS_PER_SEC = 1.5     # sample points per second of shot
MAX_BURSTS = 24
BURST_LEN = 5            # consecutive frames read at each sample point (for shake)
ANALYSIS_W = 480
SHARP_LOG_LO = 1.6       # log10(Laplacian variance) that scores 0  (var ~40)
SHARP_LOG_HI = 2.9       # log10(Laplacian variance) that scores 1  (var ~800)
SHAKE_HALF = 0.6         # shake (% of frame width, RMS) at which stability = 0.5
WEIGHTS = {"sharpness": 0.4, "stability": 0.35, "exposure": 0.25}


def lap_var(gray, grid: int = 4) -> float:
    """Focus measure that ignores how much texture the scene has.

    Laplacian variance of the whole frame punishes skies, water and fog. Instead,
    split into grid x grid tiles and take the 85th-percentile tile: if any part of the
    picture is crisp the shot is in focus; defocus and motion blur soften every tile.
    """
    import cv2
    import numpy as np
    # Contrast-normalise first (1st-99th percentile -> 0..255), so flat log footage and hazy
    # scenes are judged on focus, not on how much contrast the picture has.
    lo, hi = np.percentile(gray, (1, 99))
    norm = (gray.astype(np.float64) - lo) * (255.0 / max(hi - lo, 8.0))
    lap = cv2.Laplacian(np.clip(norm, 0, 255), cv2.CV_64F)
    h, w = lap.shape
    tiles = [lap[r * h // grid:(r + 1) * h // grid, c * w // grid:(c + 1) * w // grid].var()
             for r in range(grid) for c in range(grid)]
    return float(np.percentile(tiles, 85))


def sharpness_score(var: float) -> float:
    # log scale on a 480 px frame. Calibrated on Osmo Pocket 4 4K proxies: in-focus foliage
    # and trail shots sit at 300-3000+; soft/motion-blurred frames drop below ~80.
    return float(min(1.0, max(0.0, (math.log10(max(var, 1e-3)) - SHARP_LOG_LO) / (SHARP_LOG_HI - SHARP_LOG_LO))))


def exposure_score(gray, log_input: bool) -> tuple[float, float, list[str]]:
    import numpy as np
    mean = float(gray.mean()) / 255
    clip_lo = float((gray < 8).mean())
    clip_hi = float((gray > 247).mean())
    reasons, score = [], 1.0
    if mean < 0.06:
        return 0.0, mean, ["black or nearly black"]
    lo, hi = (0.25, 0.75) if log_input else (0.15, 0.85)
    if mean < lo:
        score -= min(0.6, (lo - mean) * 3)
        reasons.append("underexposed")
    if mean > hi:
        score -= min(0.6, (mean - hi) * 3)
        reasons.append("overexposed")
    if clip_hi > 0.15:
        score -= min(0.4, clip_hi * 2)
        reasons.append("blown highlights")
    if clip_lo > 0.25:
        score -= min(0.3, clip_lo)
        reasons.append("crushed shadows")
    return float(np.clip(score, 0, 1)), mean, reasons


def burst_shake(frames) -> float:
    """High-frequency shake in a burst of consecutive frames, as % of frame width.

    Walking, panning and turning are smooth over ~0.15 s, so a linear fit to the
    per-frame translation removes them; what is left is jitter (hand shake, footsteps
    without stabilisation). Measuring on consecutive frames is the point — sampling
    frames far apart confuses legitimate camera movement with shake.
    """
    import cv2
    import numpy as np
    if len(frames) < 4:
        return 0.0
    win = cv2.createHanningWindow(frames[0].shape[::-1], cv2.CV_32F)
    pos = [(0.0, 0.0)]
    for a, b in zip(frames, frames[1:]):
        (dx, dy), _ = cv2.phaseCorrelate(a, b, win)
        pos.append((pos[-1][0] + dx, pos[-1][1] + dy))
    p = np.array(pos)
    t = np.arange(len(p))
    resid = []
    for k in range(2):
        coef = np.polyfit(t, p[:, k], 2)  # quadratic keeps accelerating pans out of the residual
        resid.append(p[:, k] - np.polyval(coef, t))
    rms = float(np.sqrt(np.mean(np.square(resid))))
    return 100.0 * rms / frames[0].shape[1]


def analyse_shot(cap, start: float, end: float, log_input: bool, face_cascade) -> dict:
    import cv2
    import numpy as np

    dur = max(end - start, 1e-3)
    n = int(min(MAX_BURSTS, max(2, dur * BURSTS_PER_SEC)))
    times = [start + dur * (i + 0.5) / n for i in range(n)]
    sharp_raw, sharp, expo, means, shakes, faces = [], [], [], [], [], 0
    reasons: set[str] = set()
    for i, t in enumerate(times):
        cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, t - 0.05) * 1000)
        burst = []
        for _ in range(BURST_LEN):
            ok, frame = cap.read()
            if not ok:
                break
            h, w = frame.shape[:2]
            frame = cv2.resize(frame, (ANALYSIS_W, int(h * ANALYSIS_W / w)), interpolation=cv2.INTER_AREA)
            burst.append(frame)
        if not burst:
            continue
        mid = burst[len(burst) // 2]
        gray = cv2.cvtColor(mid, cv2.COLOR_BGR2GRAY)
        v = lap_var(gray)
        sharp_raw.append(v)
        sharp.append(sharpness_score(v))
        e, m, r = exposure_score(gray, log_input)
        expo.append(e)
        means.append(m)
        reasons.update(r)
        shakes.append(burst_shake([np.float32(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)) for f in burst]))
        if face_cascade is not None and i % 3 == 0:
            face_cascade.setInputSize((mid.shape[1], mid.shape[0]))
            _, found = face_cascade.detect(mid)
            faces = max(faces, 0 if found is None else len(found))
    if not sharp:
        return {"score": 0.0, "usable": False, "reasons": ["could not read frames"], "per_frame": []}
    shake = float(np.median(shakes)) if shakes else 0.0
    stability = 1.0 / (1.0 + (shake / SHAKE_HALF) ** 2)
    per_frame = [WEIGHTS["sharpness"] * a + WEIGHTS["exposure"] * b
                 + WEIGHTS["stability"] * (1.0 / (1.0 + (sh / SHAKE_HALF) ** 2))
                 for a, b, sh in zip(sharp, expo, shakes)]
    return {
        "sharpness": round(float(np.median(sharp)), 3), "sharpness_raw": round(float(np.median(sharp_raw)), 1),
        "stability": round(stability, 3), "shake_pct": round(shake, 3),
        "exposure": round(float(np.median(expo)), 3), "faces": int(faces),
        "brightness": round(float(np.median(means)), 3),
        "reasons": sorted(reasons), "per_frame": per_frame, "times": times[:len(per_frame)],
    }


def best_window(times: list[float], scores: list[float], min_len: float) -> list[float] | None:
    """Highest-scoring contiguous run of samples at least `min_len` seconds long."""
    if len(times) < 2:
        return None
    step = times[1] - times[0]
    k = max(1, round(min_len / step))
    if k >= len(scores):
        return [round(times[0] - step / 2, 3), round(times[-1] + step / 2, 3)]
    best_i = max(range(len(scores) - k + 1), key=lambda i: sum(scores[i:i + k]))
    return [round(times[best_i] - step / 2, 3), round(times[best_i + k - 1] + step / 2, 3)]


def process(media: dict, root: str, min_score: float, min_len: float) -> tuple[str, int, int, str | None]:
    import cv2

    ws = Workspace(Path(root))
    scenes_p = ws.analysis(media["id"]) / "scenes.json"
    scenes = read_json(scenes_p)
    path = str(Path(root) / (media.get("proxy") or media["path"]))
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        return media["id"], 0, 0, f"cannot open {path}"
    model = Path(__file__).resolve().parent.parent / "assets" / "models" / "face_detection_yunet_2023mar.onnx"
    cascade = (cv2.FaceDetectorYN.create(str(model), "", (ANALYSIS_W, 270), score_threshold=0.7)
               if model.exists() and hasattr(cv2, "FaceDetectorYN") else None)
    log_input = media.get("color", {}).get("guess") in ("dlogm", "log_other", "hlg", "pq")
    shots, usable = [], 0
    for shot in scenes["shots"]:
        r = analyse_shot(cap, shot["start"], shot["end"], log_input, cascade)
        dur = shot["end"] - shot["start"]
        score = (WEIGHTS["sharpness"] * r.get("sharpness", 0) + WEIGHTS["stability"] * r.get("stability", 0)
                 + WEIGHTS["exposure"] * r.get("exposure", 0))
        reasons = list(r["reasons"])
        if r.get("sharpness", 1) < 0.25:
            reasons.append("blurry / out of focus")
        if r.get("stability", 1) < 0.3:
            reasons.append("shaky")
        if dur < 1.0:
            reasons.append("too short (< 1 s)")
        # Severe blur or shake rejects on its own; a weighted average would let a perfectly
        # exposed but violently shaking shot through.
        hard = {"black or nearly black", "blurry / out of focus", "shaky"} & set(reasons)
        ok = score >= min_score and dur >= 1.0 and not hard
        usable += ok
        shots.append({
            "shot": shot["id"], "score": round(score, 3), "usable": ok,
            **{k: r[k] for k in ("sharpness", "sharpness_raw", "stability", "shake_pct", "exposure", "faces", "brightness") if k in r},
            "best_range": best_window(r.get("times", []), r.get("per_frame", []), min_len) if dur > min_len * 1.5 else None,
            "reasons": sorted(set(reasons)),
        })
    cap.release()
    write_json(ws.analysis(media["id"]) / "quality.json", {
        "version": 1, "media": media["id"], "source": media.get("proxy") or media["path"],
        "scenes_fingerprint": scenes_p.stat().st_mtime_ns,
        "thresholds": {"min_score": min_score, "min_shot_len": 1.0, "best_range_len": min_len,
                       **{f"w_{k}": v for k, v in WEIGHTS.items()}},
        "shots": shots}, schema="quality")
    return media["id"], len(shots), usable, None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root")
    ap.add_argument("--media", nargs="*")
    ap.add_argument("--min-score", type=float, default=0.45, help="usable threshold, 0..1 (default 0.45)")
    ap.add_argument("--min-len", type=float, default=2.0, help="length of best_range window in seconds (default 2)")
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
    missing = [m["id"] for m in media if not (ws.analysis(m["id"]) / "scenes.json").exists()]
    if missing:
        print(f"No scenes.json for {len(missing)} clip(s) ({', '.join(missing[:5])}…) — run video-scenes first.")
        media = [m for m in media if m["id"] not in missing]
    todo = []
    for m in media:
        q = ws.analysis(m["id"]) / "quality.json"
        sc = ws.analysis(m["id"]) / "scenes.json"
        if q.exists() and not args.force and read_json(q).get("scenes_fingerprint") == sc.stat().st_mtime_ns:
            continue
        todo.append(m)
    print(f"{len(media) - len(todo)} up to date, scoring {len(todo)} clip(s)…", file=sys.stderr)
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        futs = [pool.submit(process, m, str(ws.root), args.min_score, args.min_len) for m in todo]
        for f in as_completed(futs):
            mid, n, u, err = f.result()
            print(f"  {mid}: {'FAILED ' + err if err else f'{u}/{n} shots usable'}", file=sys.stderr)

    # Summary over everything, not just this run.
    tot = use = 0
    secs_all = secs_use = 0.0
    reasons: dict[str, int] = {}
    for m in media:
        q = ws.analysis(m["id"]) / "quality.json"
        if not q.exists():
            continue
        sc = {s["id"]: s for s in read_json(ws.analysis(m["id"]) / "scenes.json")["shots"]}
        for s in read_json(q)["shots"]:
            d = sc[s["shot"]]["end"] - sc[s["shot"]]["start"]
            tot += 1
            secs_all += d
            if s["usable"]:
                use += 1
                secs_use += d
            for r in s["reasons"]:
                reasons[r] = reasons.get(r, 0) + 1
    print(f"\n{use}/{tot} shots usable ({secs_use / 60:.1f} of {secs_all / 60:.1f} min).")
    if reasons:
        print("  most common problems: " + ", ".join(f"{k} ×{v}" for k, v in sorted(reasons.items(), key=lambda x: -x[1])[:6]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
