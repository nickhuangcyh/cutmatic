"""Thumbnail drawing (pure, Pillow + numpy): crop a frame to 16:9, lay out big outlined text in
one of the templates, put a cut-out subject in front of it, and judge legibility at the
sizes YouTube really shows. No ffmpeg and no files of the workspace here — thumbnail.py
does the I/O."""

from __future__ import annotations

import io
import os
import re
import unicodedata
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H = 1280, 720                      # YouTube's recommended thumbnail size
MAX_BYTES = 2 * 1024 * 1024           # YouTube's limit for a custom thumbnail
TEMPLATES = ("bold", "band", "badge", "clean")
POSITIONS = {"bold": ("auto", "left", "right", "center"), "band": ("auto", "top", "bottom"),
             "badge": ("auto", "left", "right"), "clean": ("auto", "left", "right", "center", "top", "bottom")}
DEFAULT_ACCENT = "#FFD400"
SIDEBAR_W = 168                       # the smallest place a thumbnail appears (watch-page sidebar)
MIN_GLYPH_SIDEBAR = 11                # px tall at SIDEBAR_W, below this the text can't be read
BADGE_ZONE = (W - 210, H - 95, W, H)  # where YouTube draws the duration (and the watched bar)
FONT_DIRS = ["~/Library/Fonts", "/Library/Fonts", "/System/Library/Fonts", "/System/Library/Fonts/Supplemental",
             "~/.local/share/fonts", "~/.fonts", "/usr/share/fonts", "/usr/local/share/fonts", "C:/Windows/Fonts"]
HEAVY = ("black", "heavy", "extrabold", "bold", "semibold", "medium")
FALLBACK = {
    "zh": ["NotoSansTC", "NotoSansCJK", "PingFang", "STHeiti", "Hiragino Sans GB", "msjh"],
    # macOS's heavy Japanese and Korean faces first: a Chinese font draws kanji the Chinese way
    "ja": ["ヒラギノ角ゴシック W9", "ヒラギノ角ゴシック W8", "Hiragino Sans W9", "Hiragino Sans W8", "NotoSansJP",
           "NotoSansCJK", "Hiragino Kaku", "YuGothic", "Hiragino Sans", "PingFang"],
    "ko": ["AppleSDGothicNeo", "NotoSansKR", "NotoSansCJK", "AppleGothic", "malgun"],
    "th": ["NotoSansThai", "Thonburi", "Ayuthaya", "Sukhumvit", "Tahoma"],
    "hi": ["NotoSansDevanagari", "KohinoorDevanagari", "DevanagariMT", "Mangal"],
    "ar": ["NotoSansArabic", "NotoKufiArabic", "GeezaPro", "Tahoma", "Arial"],
    "he": ["NotoSansHebrew", "ArialHB", "Arial"],
    "latin": ["Montserrat", "Inter", "Roboto", "Helvetica", "Arial", "DejaVuSans"],
}
MARK = re.compile(r"\[([^\]]+)\]")     # [word] is drawn in the accent colour


# ------------------------------------------------------------------ fonts

@cache
def _font_files() -> list[Path]:
    out = []
    for d in FONT_DIRS:
        root = Path(d).expanduser()
        if root.is_dir():
            out += [p for p in root.rglob("*") if p.suffix.lower() in (".ttf", ".otf", ".ttc")]
    return out


def _weight_rank(p: Path) -> int:
    low = p.stem.lower().replace("-", "").replace("_", "").replace(" ", "")
    return next((i for i, w in enumerate(HEAVY) if w in low), len(HEAVY))


def _key(name: str) -> str:
    # macOS stores some font file names decomposed (NFD): ヒラギノ must match ヒラギノ
    return unicodedata.normalize("NFC", name).lower().replace(" ", "").replace("-", "").replace("_", "")


def find_font(names: list[str]) -> Path | None:
    """The heaviest installed font whose file name contains one of `names` (in order of preference)."""
    files = _font_files()
    for n in names:
        key = _key(n)
        hits = [p for p in files if key in _key(p.stem)]
        if hits:
            return sorted(hits, key=lambda p: (_weight_rank(p), len(p.name)))[0]
    return None


@cache
def face_index(path: Path) -> int:
    """The face to use in a font collection (.ttc): the heaviest of its family, e.g. Apple SD Gothic
    Neo Heavy is face 16 of AppleSDGothicNeo.ttc. 0 for a single font."""
    if path.suffix.lower() != ".ttc":
        return 0
    best, rank = 0, len(HEAVY) + 1
    for i in range(64):
        try:
            family, style = ImageFont.truetype(str(path), 12, index=i).getname()
        except OSError:
            break
        if (family or "").startswith("."):                # hidden system UI faces
            continue
        r = next((k for k, w in enumerate(HEAVY) if w in _key(style or "")), len(HEAVY))
        if r < rank:
            best, rank = i, r
    return best


# characters a font must have to write the language (others: Latin)
SAMPLE = {"zh": "國字", "ja": "あ字", "ko": "한글", "th": "ภาษา", "hi": "हिन्दी", "ar": "عربي", "he": "עברית",
          "ru": "Жя", "uk": "Їє", "bg": "Жя", "el": "Ωλ", "vi": "ếư"}


def covers(path: Path, text: str) -> bool:
    """Whether the font has real glyphs for `text` (not the empty box it draws for missing ones)."""
    try:
        f = ImageFont.truetype(str(path), 40, index=face_index(path))
    except OSError:
        return False
    missing = f.getmask("\U0010FFFD")
    blank = (missing.size, bytes(missing))
    for ch in set(text):
        if ch.isspace() or not ch.isprintable():
            continue
        m = f.getmask(ch)
        if (m.size, bytes(m)) == blank or m.size[0] == 0:
            return False
    return True


def missing_glyphs(path: Path | None, text: str) -> str:
    """The characters of `text` the font can't draw ('' when it draws them all)."""
    chars = sorted({ch for ch in plain(text) if not ch.isspace() and ch.isprintable()})
    if path is None:
        return "".join(ch for ch in chars if ord(ch) > 0x7E)
    return "".join(ch for ch in chars if not covers(path, ch))


def font_for(lang: str, brand_font: str = "") -> Path | None:
    """Brand font first (if it covers the language), else a heavy font for the language. None when
    nothing installed can write the language: a Latin-only font would draw empty boxes."""
    base = (lang or "zh").split("-")[0].lower()
    env = os.environ.get("EDITKIT_THUMB_FONT")
    if env and Path(env).is_file():
        return Path(env)
    names = ([brand_font] if brand_font else []) + FALLBACK.get(base, []) + FALLBACK["zh"] + FALLBACK["latin"]
    sample = SAMPLE.get(base, "Ag")
    for n in names:
        f = find_font([n])
        if f and covers(f, sample):
            return f
    return None


def _bytes(name) -> bytes:
    """An axis name as plain bytes (Pillow gives str, bytes or UTF-16 bytes, by version)."""
    return (name.encode() if isinstance(name, str) else bytes(name or b"")).replace(b"\x00", b"")


def load_font(path: Path | None, size: int) -> ImageFont.FreeTypeFont:
    if path is None:
        return ImageFont.load_default(size=size)
    f = ImageFont.truetype(str(path), size=size, index=face_index(path))
    try:                                                  # a variable font (NotoSansTC[wght]) starts Thin
        axes = f.get_variation_axes()
        f.set_variation_by_axes([a["maximum"] if b"eight" in _bytes(a.get("name")) else a["default"] for a in axes])
    except (OSError, ValueError, AttributeError):         # not a variable font
        pass
    return f


# ------------------------------------------------------------------ frames

def sharpness(img: Image.Image) -> float:
    """Variance of the Laplacian on a 640-wide grey copy: higher is sharper."""
    g = img.convert("L")
    if g.width > 640:
        g = g.resize((640, round(g.height * 640 / g.width)))
    a = np.asarray(g, dtype=np.float32)
    lap = -4 * a[1:-1, 1:-1] + a[:-2, 1:-1] + a[2:, 1:-1] + a[1:-1, :-2] + a[1:-1, 2:]
    return float(lap.var())


def brightness(img: Image.Image) -> float:
    return float(np.asarray(img.convert("L"), dtype=np.float32).mean() / 255)


def crop16x9(img: Image.Image, crop: dict | None = None) -> Image.Image:
    """Cut a 16:9 window (centre `x`, `y` as fractions, `zoom` ≥ 1) and scale it to 1280×720."""
    crop = crop or {}
    zoom = max(1.0, float(crop.get("zoom", 1.0)))
    iw, ih = img.size
    if iw / ih > 16 / 9:
        cw, ch = ih * 16 / 9, ih
    else:
        cw, ch = iw, iw * 9 / 16
    cw, ch = cw / zoom, ch / zoom
    cx, cy = float(crop.get("x", 0.5)) * iw, float(crop.get("y", 0.5)) * ih
    left = min(max(cx - cw / 2, 0), iw - cw)
    top = min(max(cy - ch / 2, 0), ih - ch)
    return img.crop((round(left), round(top), round(left + cw), round(top + ch))).resize((W, H), Image.LANCZOS)


def enhance(img: Image.Image, amount: float = 1.0) -> Image.Image:
    """The light pop thumbnails get: a little contrast, colour and sharpness."""
    if amount <= 0:
        return img
    img = ImageEnhance.Contrast(img).enhance(1 + 0.08 * amount)
    img = ImageEnhance.Color(img).enhance(1 + 0.15 * amount)
    return ImageEnhance.Sharpness(img).enhance(1 + 0.3 * amount)


def busy_side(img: Image.Image) -> str:
    """'left' or 'right': the side with more detail (edges) — text goes on the other one."""
    g = np.asarray(img.convert("L").resize((320, 180)), dtype=np.float32)
    edges = np.abs(np.diff(g, axis=1))[:-1, :] + np.abs(np.diff(g, axis=0))[:, :-1]
    third = edges.shape[1] // 3
    return "left" if edges[:, :third].mean() > edges[:, -third:].mean() else "right"


# ------------------------------------------------------------------ text

def hex_rgb(c: str) -> tuple[int, int, int]:
    """'#FFD400', '#fd0', 'red', 'rgb(255,0,0)' → (r, g, b); ValueError naming the value otherwise."""
    try:
        return ImageColor.getrgb(str(c).strip())[:3]
    except ValueError:
        raise ValueError(f"'{c}' is not a colour — use #RRGGBB, e.g. #FFD400") from None


def luminance(rgb: tuple[int, int, int]) -> float:
    r, g, b = (v / 255 for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def runs(line: str) -> list[tuple[str, bool]]:
    """'一小時[登頂]' -> [('一小時', False), ('登頂', True)]."""
    out, pos = [], 0
    for m in MARK.finditer(line):
        if m.start() > pos:
            out.append((line[pos:m.start()], False))
        out.append((m.group(1), True))
        pos = m.end()
    if pos < len(line):
        out.append((line[pos:], False))
    return out


def plain(line: str) -> str:
    return MARK.sub(r"\1", line)


def split_lines(text: str) -> list[str]:
    parts = re.split(r"\s*/\s*|\n", text.strip())
    return [p for p in parts if p]


def has_text(s) -> str:
    """The text stripped, or '' when nothing would be drawn (blank, or only ' / ' line breaks)."""
    s = (s or "").strip() if isinstance(s, str) else ""
    return s if split_lines(plain(s)) else ""


def needs(template: str) -> str:
    """What a template draws, for the plan check."""
    return {"bold": "text", "band": "text", "badge": "text or badge"}.get(template, "")


def is_cjk(s: str) -> bool:
    return any("\u3040" <= ch <= "\u9fff" or "\uac00" <= ch <= "\ud7af" for ch in s)


def wrap_two(line: str) -> list[str]:
    """Break one long line into two near the middle (at a space for Latin text). Accent marks are
    kept whole: a [word] is never split."""
    p = plain(line)
    if is_cjk(p):
        cuts = [i for i in range(1, len(line)) if line[:i].count("[") == line[:i].count("]")]
        mid = len(line) / 2
    else:
        cuts = [i for i, ch in enumerate(line) if ch == " " and line[:i].count("[") == line[:i].count("]")]
        mid = len(line) / 2
    if not cuts:
        return [line]
    i = min(cuts, key=lambda k: abs(k - mid))
    return [line[:i].strip(), line[i:].strip()]


@dataclass
class TextBox:
    lines: list[str]
    size: int
    font_path: Path | None
    stroke: int
    line_h: int
    width: int
    height: int


def fit(text: str, font_path: Path | None, max_w: int, max_h: int, start: int = 230, floor: int = 60,
        stroke_ratio: float = 0.09) -> TextBox:
    """The biggest size at which the lines fit in max_w × max_h (wrapping a single long line once)."""
    candidates = [split_lines(text)]
    if not candidates[0]:
        raise ValueError("no text to draw")
    if len(candidates[0]) == 1:
        two = wrap_two(candidates[0][0])
        if len(two) == 2:
            candidates.append(two)
    best = None
    for lines in candidates:
        size = start
        while size >= floor:
            f = load_font(font_path, size)
            stroke = max(2, round(size * stroke_ratio))
            line_h = round(size * 1.12)
            w = max(f.getlength(plain(ln)) for ln in lines) + 2 * stroke
            h = line_h * len(lines) + 2 * stroke
            if w <= max_w and h <= max_h:
                break
            size -= 4
        size = max(size, floor)
        f = load_font(font_path, size)
        stroke = max(2, round(size * stroke_ratio))
        box = TextBox(lines, size, font_path, stroke, round(size * 1.12),
                      round(max(f.getlength(plain(ln)) for ln in lines) + 2 * stroke),
                      round(size * 1.12) * len(lines) + 2 * stroke)
        if best is None or box.size > best.size + 8:     # wrap only when it makes the text clearly bigger
            best = box
    return best


def draw_box(img: Image.Image, box: TextBox, x: int, y: int, fill: str, accent: str, stroke_fill: str = "#000000",
             align: str = "left", shadow: bool = True) -> tuple[int, int, int, int]:
    """Draw the text with outline (and a soft drop shadow); returns its bounding box."""
    f = load_font(box.font_path, box.size)
    if shadow:
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(sh)
        off = max(3, box.size // 18)
        _draw_lines(d, f, box, x + off, y + off, {"fill": (0, 0, 0, 170), "accent": (0, 0, 0, 170)},
                    (0, 0, 0, 170), align)
        sh = sh.filter(ImageFilter.GaussianBlur(max(2, box.size // 22)))
        img.alpha_composite(sh)
    d = ImageDraw.Draw(img)
    _draw_lines(d, f, box, x, y, {"fill": fill, "accent": accent}, stroke_fill, align)
    return x, y, x + box.width, y + box.height


def _draw_lines(d, f, box: TextBox, x, y, colours, stroke_fill, align):
    for i, ln in enumerate(box.lines):
        lw = f.getlength(plain(ln))
        cx = x + box.stroke + (box.width - 2 * box.stroke - lw) * (0.5 if align == "center" else 1.0 if align == "right" else 0)
        cy = y + box.stroke + i * box.line_h
        for part, acc in runs(ln):
            d.text((cx, cy), part, font=f, fill=colours["accent" if acc else "fill"], stroke_width=box.stroke,
                   stroke_fill=stroke_fill)
            cx += f.getlength(part)


def side_shade(img: Image.Image, side: str, strength: float = 0.55, reach: float = 0.6) -> None:
    """Darken one side with a gradient so white text reads over any picture."""
    ramp = np.clip(1 - np.linspace(0, 1, round(W * reach)) / 1.0, 0, 1) ** 1.6 * strength * 255
    row = np.zeros(W, dtype=np.float32)
    if side == "right":
        row[W - len(ramp):] = ramp[::-1]
    else:
        row[:len(ramp)] = ramp
    a = np.repeat(row[None, :], H, axis=0).astype(np.uint8)
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shade.putalpha(Image.fromarray(a))
    img.alpha_composite(shade)


def bottom_shade(img: Image.Image, strength: float = 0.6, reach: float = 0.5) -> None:
    n = round(H * reach)
    col = np.zeros(H, dtype=np.float32)
    col[H - n:] = np.linspace(0, 1, n) ** 1.5 * strength * 255
    a = np.repeat(col[:, None], W, axis=1).astype(np.uint8)
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shade.putalpha(Image.fromarray(a))
    img.alpha_composite(shade)


def rounded(img: Image.Image, xy, fill, radius: int) -> None:
    ImageDraw.Draw(img).rounded_rectangle(xy, radius=radius, fill=fill)


# ------------------------------------------------------------------ templates

def render(frame: Image.Image, v: dict, font_path: Path | None, brand: dict | None = None,
           mask: Image.Image | None = None) -> tuple[Image.Image, dict]:
    """Draw variant `v` ({template, text, subtext, accent, position, crop, enhance, cutout}) on a frame.
    Returns the 1280×720 RGB image and its layout facts (text boxes, sizes) for the checks."""
    brand = brand or {}
    colors = brand.get("colors") or []
    accent = v.get("accent") or (colors[0] if colors else DEFAULT_ACCENT)
    base = enhance(crop16x9(frame.convert("RGB"), v.get("crop")), float(v.get("enhance", 1.0))).convert("RGBA")
    picture = base.copy()
    cut = None
    if mask is not None and v.get("cutout"):
        cut = crop16x9(mask.convert("L"), v.get("crop"))
    tmpl = v.get("template", "bold")
    text, sub, badge = (has_text(v.get(k)) for k in ("text", "subtext", "badge"))
    pos = v.get("position", "auto")
    if pos not in POSITIONS.get(tmpl, ()):
        pos = "auto"                          # a side this template has no layout for
    if pos == "auto" and tmpl == "band":
        pos = "bottom"
    if pos == "auto":
        pos = "right" if busy_side(base) == "left" else "left"
    layout = {"template": tmpl, "position": pos, "boxes": []}
    margin = 56
    low = H - BADGE_ZONE[1] + 8                 # text at the bottom stays above the duration badge

    if tmpl == "bold" and text:
        center = pos == "center"
        if center:
            bottom_shade(base)
        else:
            side_shade(base, pos)
        max_w = W - 2 * margin if center else round(W * 0.56)
        sub_h = 0
        if sub:
            sbox = fit(sub, font_path, max_w - 40, 110, start=86, floor=34, stroke_ratio=0.0)
            sub_h = sbox.height + 40
        bottom = H - (low if pos in ("center", "right") else margin)     # right-hand text stays above the badge
        box = fit(text, font_path, max_w, bottom - margin - sub_h - 20)
        total = box.height + (sub_h + 14 if sub else 0)
        y = (bottom - total) if center else max(margin, min((H - total) // 2, bottom - total))
        x = (W - box.width) // 2 if center else (margin if pos == "left" else W - margin - box.width)
        layout["boxes"].append(("text", draw_box(base, box, x, y, "#FFFFFF", accent,
                                                 align="center" if center else pos), box.size))
        if sub:
            sx = (W - sbox.width - 40) // 2 if center else (x if pos == "left" else x + box.width - sbox.width - 40)
            sy = y + box.height + 14
            fg = "#000000" if luminance(hex_rgb(accent)) > 0.55 else "#FFFFFF"
            rounded(base, (sx, sy, sx + sbox.width + 40, sy + sub_h), accent, 14)
            layout["boxes"].append(("subtext", draw_box(base, sbox, sx + 20, sy + 20, fg, fg, stroke_fill=fg,
                                                        shadow=False), sbox.size))

    elif tmpl == "band" and text:
        band_h = round(H * 0.27)
        top = pos == "top"
        by = 0 if top else H - band_h
        rounded(base, (0, by, W, by + band_h), accent, 0)
        fg = "#000000" if luminance(hex_rgb(accent)) > 0.55 else "#FFFFFF"
        avail = W - 2 * margin - (0 if top else BADGE_ZONE[2] - BADGE_ZONE[0])   # the badge's corner stays free
        sub_w = 0
        if sub:
            sbox = fit(sub, font_path, round(avail * 0.35), band_h - 50, start=80, floor=30, stroke_ratio=0.0)
            sub_w = sbox.width + 30
        box = fit(text, font_path, avail - sub_w, band_h - 24, stroke_ratio=0.0)
        y = by + (band_h - box.height) // 2
        layout["boxes"].append(("text", draw_box(base, box, margin, y, fg, fg, stroke_fill=fg, shadow=False), box.size))
        if sub:
            layout["boxes"].append(("subtext", draw_box(base, sbox, margin + box.width + 30, by + (band_h - sbox.height) // 2,
                                                        fg, fg, stroke_fill=fg, shadow=False), sbox.size))

    elif tmpl == "badge" and (text or sub or badge):
        badge = badge or sub
        side = "left" if pos != "right" else "right"
        if badge:
            bbox_ = fit(badge, font_path, round(W * 0.4), 150, start=120, floor=40, stroke_ratio=0.0)
            bw, bh = bbox_.width + 60, bbox_.height + 36
            bx = margin if side == "left" else W - margin - bw
            rounded(base, (bx, margin, bx + bw, margin + bh), accent, bh // 2)
            fg = "#000000" if luminance(hex_rgb(accent)) > 0.55 else "#FFFFFF"
            layout["boxes"].append(("badge", draw_box(base, bbox_, bx + 30, margin + 18, fg, fg, stroke_fill=fg,
                                                      shadow=False), bbox_.size))
        if text:
            bottom_shade(base, 0.65, 0.55)
            box = fit(text, font_path, W - 2 * margin, round(H * 0.42))
            x = margin if side == "left" else W - margin - box.width
            layout["boxes"].append(("text", draw_box(base, box, x, H - low - box.height, "#FFFFFF", accent,
                                                     align=side), box.size))

    if cut is not None:                       # the subject stands in front of the text
        if v.get("cutout") == "outline":
            ring = cut.filter(ImageFilter.MaxFilter(15))
            white = Image.new("RGBA", (W, H), (255, 255, 255, 255))
            base = Image.composite(white, base, ring)
        base = Image.composite(picture, base, cut)
    return base.convert("RGB"), layout


# ------------------------------------------------------------------ checks and output

def checks(layout: dict, text: str, lang: str) -> list[str]:
    """What will hurt the thumbnail on YouTube: text too small in the sidebar, under the duration
    badge, or too many characters to read at a glance."""
    warn = []
    scale = SIDEBAR_W / W
    for name, (x0, y0, x1, y1), size in layout["boxes"]:
        if x0 < 0 or y0 < 0 or x1 > W or y1 > H:
            warn.append(f"{name} runs off the picture even at its smallest size — shorten it or break it with ' / '")
        if name in ("text", "badge") and size * scale < MIN_GLYPH_SIDEBAR:
            warn.append(f"{name} is {size}px — only {size * scale:.0f}px tall in the sidebar; shorten it so it can be bigger")
        bx0, by0, bx1, by1 = BADGE_ZONE
        if x0 < bx1 and x1 > bx0 and y0 < by1 and y1 > by0:
            warn.append(f"{name} reaches the bottom-right corner, where YouTube draws the video length")
    p = plain(text).replace("/", "").replace(" ", "")
    if p:
        n = len(p)
        if is_cjk(p) and n > 10:
            warn.append(f"{n} characters of text — 4–8 read at a glance")
        elif not is_cjk(p) and len(plain(text).split()) > 5:
            warn.append(f"{len(plain(text).split())} words of text — 2–4 read at a glance")
    return warn


def jpeg_under(img: Image.Image, limit: int = MAX_BYTES) -> bytes:
    for q in (92, 88, 84, 80, 75, 70, 60):
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=q, optimize=True, progressive=True)
        if buf.tell() <= limit:
            return buf.getvalue()
    return buf.getvalue()


def label(img: Image.Image, text: str, font_path: Path | None, size: int = 22) -> None:
    d = ImageDraw.Draw(img)
    f = load_font(font_path, size)
    w = f.getlength(text)
    d.rectangle((0, 0, w + 16, size + 12), fill=(0, 0, 0))
    d.text((8, 4), text, font=f, fill=(255, 255, 255))


def contact_sheet(items: list[tuple[Image.Image, str]], font_path: Path | None, cols: int = 4,
                  tile_w: int = 400) -> Image.Image:
    tile_h = round(tile_w * 9 / 16)
    rows = max(1, -(-len(items) // cols))
    sheet = Image.new("RGB", (cols * tile_w + (cols + 1) * 8, rows * tile_h + (rows + 1) * 8), (24, 24, 24))
    for i, (img, text) in enumerate(items):
        t = crop16x9(img).resize((tile_w, tile_h))
        label(t, text, font_path)
        sheet.paste(t, (8 + (i % cols) * (tile_w + 8), 8 + (i // cols) * (tile_h + 8)))
    return sheet


def grid(items: list[tuple[Image.Image, str]], font_path: Path | None, cols: int = 6,
         tile_w: int = 320) -> Image.Image:
    """Labelled tiles in order, each keeping its shape (a vertical clip stays vertical)."""
    if not items:
        return Image.new("RGB", (tile_w, tile_w), (24, 24, 24))
    tile_h = round(tile_w * items[0][0].height / items[0][0].width)
    cols = min(cols, len(items))
    rows = -(-len(items) // cols)
    sheet = Image.new("RGB", (cols * tile_w + (cols + 1) * 6, rows * tile_h + (rows + 1) * 6), (24, 24, 24))
    for i, (img, text) in enumerate(items):
        t = img.resize((tile_w, tile_h), Image.LANCZOS)
        label(t, text, font_path, 18)
        sheet.paste(t, (6 + (i % cols) * (tile_w + 6), 6 + (i // cols) * (tile_h + 6)))
    return sheet


def duration_badge(img: Image.Image, text: str, font_path: Path | None) -> None:
    """YouTube's length label in the bottom-right corner, at the image's own scale."""
    size = max(9, min(15, round(img.width * 0.035)))
    f = load_font(font_path, size)
    w = f.getlength(text)
    pad, m = max(2, size // 3), max(3, size // 2)
    x1, y1 = img.width - m, img.height - m
    ImageDraw.Draw(img).rounded_rectangle((x1 - w - 2 * pad, y1 - size - 2 * pad, x1, y1), radius=pad,
                                          fill=(0, 0, 0, 220))
    ImageDraw.Draw(img).text((x1 - w - pad, y1 - size - pad - size * 0.1), text, font=f, fill=(255, 255, 255))


def preview(variants: list[tuple[str, Image.Image]], title: str, channel: str, duration: str,
            font_path: Path | None) -> Image.Image:
    """Each variant as YouTube shows it (dark theme): home grid (360 wide) with title, the sidebar
    (168 wide) and a phone feed (640 wide)."""
    row_h = 360 + 120
    sheet = Image.new("RGB", (40 + 360 + 40 + 168 + 300 + 40 + 640 + 40, 50 + row_h * len(variants)), (15, 15, 15))
    d = ImageDraw.Draw(sheet)
    small, mid, big = load_font(font_path, 14), load_font(font_path, 17), load_font(font_path, 22)
    d.text((40, 14), "home", font=mid, fill=(170, 170, 170))
    d.text((440, 14), "sidebar", font=mid, fill=(170, 170, 170))
    d.text((988, 14), "phone", font=mid, fill=(170, 170, 170))
    for r, (vid, img) in enumerate(variants):
        y = 50 + r * row_h
        for x, w, font, tw in ((40, 360, mid, 360), (440, 168, small, 290), (988, 640, big, 640)):
            t = img.resize((w, round(w * 9 / 16)), Image.LANCZOS).convert("RGBA")
            duration_badge(t, duration, font_path)
            sheet.paste(t.convert("RGB"), (x, y))
            ty, tx = (y + 6, x + w + 10) if w == 168 else (y + round(w * 9 / 16) + 10, x)
            for i, ln in enumerate(_wrap(title, font, tw)[:2]):
                d.text((tx, ty + i * (font.size + 5)), ln, font=font, fill=(241, 241, 241))
            d.text((tx, ty + 2 * (font.size + 5) + 2), channel, font=small, fill=(170, 170, 170))
        d.text((8, y), vid, font=mid, fill=(255, 212, 0))
    return sheet


def _wrap(text: str, font, width: int) -> list[str]:
    lines, cur = [], ""
    for ch in text:
        if font.getlength(cur + ch) > width and cur:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    if len(lines) > 2:
        lines = lines[:2]
        lines[1] = lines[1][:-1] + "…"
    return lines
