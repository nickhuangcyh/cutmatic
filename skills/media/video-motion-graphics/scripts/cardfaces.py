"""Does a card cover somebody's face? Checked on the rough cut, before any card is rendered.

The place card sits lower left, where a selfie often has its chin: two cards of a real film covered
the vlogger's mouth, and only a look at the finished preview showed it. The card's box is worked out
from its text and the template's `box` measures; faces are found with OpenCV's YuNet, locally."""

from __future__ import annotations

import json
import os
from pathlib import Path

from editkit.paths import Workspace

MODEL = Path(__file__).resolve().parent.parent / "assets" / "models" / "face_detection_yunet_2023mar.onnx"
STEP = 0.5          # s between the pictures looked at
LOOK_AHEAD = 12.0   # s after the card's start searched for a clear stretch
COVERED = 0.05      # share of a face under the card that is worth a warning: a corner of the chin
MIN_FACE = 0.10     # of the picture's height: people far away don't count


def text_ems(text: str) -> float:
    """Width in ems: CJK ~1, Latin letters and digits ~0.6, spaces ~0.3."""
    return sum(1.0 if ord(ch) > 0x2E80 else 0.3 if ch == " " else 0.6 for ch in text)


def card_box(tmpl: dict, card: dict, w: int, h: int) -> tuple[float, float, float, float] | None:
    """(x0, y0, x1, y1) of the card on a w×h picture; None for a template without `box` measures."""
    b = tmpl.get("box")
    if not b:
        return None
    sub = card.get("text_subtitle", card.get("subtitle", ""))
    s = w / 1920
    width = b["extra_width"] + max(text_ems(card["title"]) * b["title_em"], text_ems(sub) * b["subtitle_em"])
    height = b["extra_height"] + b["title_line"] + (b["subtitle_line"] if sub else 0)
    x0, y1 = b["left"] * s, h - b["bottom"] * s
    return x0, y1 - height * s, x0 + width * s, y1


def covered(box: tuple, face: tuple) -> float:
    """Share of the face (x, y, w, h) that lies under the box."""
    x, y, w, h = face
    ix = max(0.0, min(box[2], x + w) - max(box[0], x))
    iy = max(0.0, min(box[3], y + h) - max(box[1], y))
    return ix * iy / (w * h) if w * h else 0.0


def advice(card: dict, end: float, hidden: dict[float, float]) -> str | None:
    """The warning for one card, from {time: share of a face the card would hide}, with the first later
    start whose whole time on screen is clear. `end`: the end of the card's scene."""
    t0, t1 = card["at"], card["at"] + card["duration"]
    now = {t: v for t, v in hidden.items() if t0 - 1e-6 <= t <= t1 + 1e-6}
    if not now or max(now.values()) < COVERED:
        return None
    worst = max(now, key=now.get)
    out = f"{card['id']}: covers {now[worst]:.0%} of a face at {int(worst // 60)}:{worst % 60:04.1f}"
    for start in sorted(t for t in hidden if t > t0):
        stay = [v for t, v in hidden.items() if start - 1e-6 <= t <= start + card["duration"] + 1e-6]
        if start + card["duration"] <= min(end, max(hidden)) + 1e-6 and max(stay) < COVERED:
            return out + f" — the picture is clear {start - t0:.1f} s later (add that to its `at`)"
    return out + " — move it to a shot without a face, or shorten its text"


def picture(ws: Workspace, revision) -> Path | None:
    """A render of this cut to look at: the rough cut (no cards drawn on it), else the preview."""
    for name in ("roughcut", "preview"):
        side = ws.render_dir / f"{name}.json"
        if side.exists():
            r = json.loads(side.read_text(encoding="utf-8"))
            f = ws.root / (r.get("file") or f".edit/render/{name}.mp4")
            if r.get("timeline_revision") == revision and f.exists():
                return f
    return None


def warnings_for(ws: Workspace, revision, cards: list[dict], tmpls: dict, spans: dict) -> list[str]:
    """One warning per card over a face; a single note when it can't be checked."""
    todo = [c for c in cards if tmpls[c["template"]].get("box")]
    if not todo:
        return []
    video = picture(ws, revision)
    if video is None:
        return ["hint: no rough cut of this revision, so whether a card covers a face is not checked — look at the preview"]
    os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")
    try:
        import cv2
    except ImportError:
        cv2 = None
    if cv2 is None or not MODEL.exists() or not hasattr(cv2, "FaceDetectorYN"):
        return ["hint: no face detector here (OpenCV), so whether a card covers a face is not checked — look at the preview"]
    cap = cv2.VideoCapture(str(video))
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    if not (w and h):
        return [f"hint: {video.name} can't be read, so whether a card covers a face is not checked"]
    det = cv2.FaceDetectorYN.create(str(MODEL), "", (w, h), score_threshold=0.7)
    out = []
    for c in todo:
        box = card_box(tmpls[c["template"]], c, w, h)
        end = spans[c["scene"]][1]
        stop = max(c["at"] + c["duration"], min(end, c["at"] + LOOK_AHEAD))
        hidden = {}
        for k in range(int((stop - c["at"]) / STEP) + 1):
            t = c["at"] + k * STEP
            cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
            ok, frame = cap.read()
            if not ok:
                break
            _, found = det.detect(frame)
            faces = [tuple(float(v) for v in f[:4]) for f in (found if found is not None else [])]
            hidden[t] = max((covered(box, f) for f in faces if f[3] >= MIN_FACE * h), default=0.0)
        if (warn := advice(c, end, hidden)):
            out.append(warn)
    cap.release()
    return out
