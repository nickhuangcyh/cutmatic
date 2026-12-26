"""The `photo` full-frame asset: the user's own still (a hiking-app stats screenshot, a summit
photo from a friend) as a shot of its own.

The photo is fitted inside the frame with a small margin over a blurred, darkened copy of
itself that fills the 16:9 frame, then pushed in slowly (so video-qc's freeze check, which
calls 2 s of an unchanging picture frozen, does not fire) after a short fade-in from black.
Frames are drawn with Pillow (EXIF orientation, ICC → sRGB) and piped to ffmpeg as H.264
without sound, at the timeline's size and frame rate.
"""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter, ImageOps, UnidentifiedImageError

PHOTO_VERSION = 1           # part of the fingerprint; bump when the look changes
MARGIN = 0.08               # of the canvas height, around the photo (still ~4% at the end of a 1.10 push)
BG_BRIGHTNESS = 0.45        # the blurred background, darkened so the photo stands out
PUSH_PER_S = 0.01           # zoom gained per second of a push-in …
PUSH_RANGE = (1.03, 1.10)   # … kept between these end zooms
FADE_IN = 0.5               # s, from black
FREEZE_MIN = 2.0            # video-qc's freezedetect duration
BLACK_PIX = 0.10            # video-qc's blackdetect pixel threshold
BLACK_PIC = 0.98            # … and share of black pixels
MOTIONS = ("push", "none")
HEIF = {".heic", ".heif", ".avif"}


def file_hash(path: Path) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fingerprint(image: Path, image_sha1: str, params: dict, w: int, h: int, fps: str) -> str:
    """Changes when the photo (content, size, mtime), the params or the output size change."""
    st = image.stat()
    parts = [PHOTO_VERSION, image_sha1, st.st_size, int(st.st_mtime), params["seconds"], params["motion"],
             w, h, fps]
    return hashlib.sha1(json.dumps(parts).encode()).hexdigest()[:10]


def end_zoom(seconds: float, motion: str) -> float:
    if motion == "none":
        return 1.0
    lo, hi = PUSH_RANGE
    return max(lo, min(hi, 1.0 + PUSH_PER_S * seconds))


def load(path: Path, work: Path) -> Image.Image:
    """The photo upright (EXIF orientation applied) in sRGB. HEIC is converted first (sips on
    macOS, else ffmpeg) because Pillow cannot read it on its own."""
    try:
        img = Image.open(path)
        img.load()
    except UnidentifiedImageError:
        if path.suffix.lower() not in HEIF:
            raise
        work.mkdir(parents=True, exist_ok=True)
        conv = work / "photo.png"
        if sys.platform == "darwin" and shutil.which("sips"):
            cmd = ["sips", "-s", "format", "png", str(path), "--out", str(conv)]
        else:
            from editkit import ffmpeg
            cmd = [ffmpeg.require("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", "-i", str(path),
                   "-frames:v", "1", str(conv)]
        if subprocess.run(cmd, capture_output=True).returncode != 0 or not conv.exists():
            raise ValueError(f"cannot read {path.name}: convert it to JPEG first") from None
        img = Image.open(conv)
        img.load()
    img = ImageOps.exif_transpose(img)
    icc = img.info.get("icc_profile")
    if icc:
        try:
            from PIL import ImageCms
            img = ImageCms.profileToProfile(img.convert("RGB") if img.mode not in ("RGB", "RGBA") else img,
                                            ImageCms.ImageCmsProfile(io.BytesIO(icc)),
                                            ImageCms.createProfile("sRGB"))
        except Exception:  # noqa: BLE001 — a broken profile: show the pixels as they are
            pass
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        flat = Image.new("RGB", img.size, (34, 34, 34))
        flat.paste(img, mask=img.getchannel("A"))
        return flat
    return img.convert("RGB")


def compose(img: Image.Image, cw: int, ch: int) -> Image.Image:
    """The still at canvas size: blurred, darkened cover-fill background, the photo fitted
    inside with a margin and a soft shadow."""
    iw, ih = img.size
    cover = max(cw / iw, ch / ih)
    small = img.resize((max(1, round(iw * cover / 8)), max(1, round(ih * cover / 8))), Image.BILINEAR)
    sw, sh = small.size
    left, top = (sw - cw / 8) / 2, (sh - ch / 8) / 2
    bg = small.crop((round(left), round(top), round(left + cw / 8), round(top + ch / 8)))
    bg = bg.filter(ImageFilter.GaussianBlur(max(2, cw / 8 / 30)))
    bg = ImageEnhance.Brightness(bg).enhance(BG_BRIGHTNESS).resize((cw, ch), Image.BICUBIC)
    bg = bg.filter(ImageFilter.GaussianBlur(4))                  # no blockiness from the upscale

    m = round(MARGIN * ch)
    fit = min((cw - 2 * m) / iw, (ch - 2 * m) / ih)
    pw, ph = max(1, round(iw * fit)), max(1, round(ih * fit))
    fg = img.resize((pw, ph), Image.LANCZOS)
    x, y = (cw - pw) // 2, (ch - ph) // 2

    shadow = Image.new("L", (cw, ch), 0)
    off, r = max(2, ch // 120), max(4, ch // 50)
    shadow.paste(150, (x + off, y + off, x + pw + off, y + ph + off))
    shadow = shadow.filter(ImageFilter.GaussianBlur(r))
    bg.paste(Image.new("RGB", (cw, ch), (0, 0, 0)), mask=shadow)
    bg.paste(fg, (x, y))
    return bg


def looks_black(frame: Image.Image) -> bool:
    """Would video-qc's blackdetect call this picture black?"""
    hist = frame.convert("L").histogram()
    dark = sum(hist[: int(BLACK_PIX * 255)])
    return dark >= BLACK_PIC * frame.width * frame.height


def frames(still: Image.Image, w: int, h: int, n: int, zoom: float):
    """n frames of a linear push-in from the whole canvas to 1/zoom of it, around the centre.
    Linear, not eased: an eased end would sit still long enough to read as frozen."""
    cw, ch = still.size
    for i in range(n):
        z = 1.0 + (zoom - 1.0) * (i / max(1, n - 1))
        bw, bh = cw / z, ch / z
        box = ((cw - bw) / 2, (ch - bh) / 2, (cw + bw) / 2, (ch + bh) / 2)
        yield still.resize((w, h), Image.BICUBIC, box=box)


def render(image: Path, out: Path, w: int, h: int, fps: float, fps_str: str, seconds: float, motion: str,
           work: Path, ffmpeg_bin: str) -> tuple[int, bool]:
    """Write the clip to `out` (via a .part file): (frames, whether video-qc would call it black)."""
    zoom = end_zoom(seconds, motion)
    img = load(image, work)
    still = compose(img, round(w * zoom), round(h * zoom))
    black = looks_black(still)
    n = max(1, round(seconds * fps))
    tmp = out.with_name(out.stem + ".part.mp4")
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [ffmpeg_bin, "-hide_banner", "-loglevel", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", fps_str, "-i", "-",
           "-vf", f"fade=t=in:st=0:d={FADE_IN:g},scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
           "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
           "-movflags", "+faststart", str(tmp)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for f in frames(still, w, h, n, zoom):
            proc.stdin.write(f.tobytes())
        proc.stdin.close()
    except BrokenPipeError:
        pass
    err = proc.stderr.read().decode(errors="replace")
    if proc.wait() != 0:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"{out.name}: encoding failed: {err.strip()[-400:]}")
    tmp.replace(out)
    return n, black
