"""Thumbnail drawing (pure, Pillow + numpy): crop a frame to 16:9, lay out big outlined text in
one of the templates, put a cut-out subject in front of it, and judge legibility at the
sizes YouTube really shows. No ffmpeg and no files of the workspace here — thumbnail.py
does the I/O."""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from editkit import fonts
from PIL import Image, ImageColor, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H = 1280, 720                      # YouTube's recommended thumbnail size
MAX_BYTES = 2 * 1024 * 1024           # YouTube's limit for a custom thumbnail
TEMPLATES = ("bold", "band", "badge", "clean")
POSITIONS = {"bold": ("auto", "left", "right", "center"), "band": ("auto", "top", "bottom"),
             "badge": ("auto", "left", "right"), "clean": ("auto", "left", "right", "center", "top", "bottom")}
DEFAULT_ACCENT = "#FFD400"
DEFAULT_LABEL = {"fill": "#1B6E34", "color": "#FFFFFF", "border": "#FFFFFF", "position": "top-left"}
DEFAULT_PILL = "#DC2626"
MAX_VARIANTS = 6                      # more ideas can be drawn; Test & Compare takes 3 of them
SIDEBAR_W = 168                       # the smallest place a thumbnail appears (watch-page sidebar)
MIN_GLYPH_SIDEBAR = 11                # px tall at SIDEBAR_W, below this the text can't be read
BADGE_ZONE = (W - 210, H - 95, W, H)  # where YouTube draws the duration (and the watched bar)
FALLBACK = fonts.NAMES               # font file names per language (editkit/fonts.py)
MARK = re.compile(r"\[([^\]]+)\]")     # [word] is drawn in the accent colour


# ------------------------------------------------------------------ fonts
# Finding a font per language lives in editkit/fonts.py (shared with other skills).

find_font, face_index, covers = fonts.find_font, fonts.face_index, fonts.covers


def missing_glyphs(path: Path | None, text: str) -> str:
    """The characters of `text` the font can't draw ('' when it draws them all); [accent] marks ignored."""
    return fonts.missing(path, plain(text))


def font_for(lang: str, brand_font: str = "", text: str = "") -> Path | None:
    """A heavy font for `lang` (zh-Hans and zh-Hant apart) that has every character of `text`."""
    return fonts.font_for(lang, brand_font, plain(text))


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
        stroke_ratio: float = 0.09, wrap_gain: float = 0.0) -> TextBox:
    """The biggest size at which the lines fit in max_w × max_h (wrapping a single long line once, when
    that makes the text more than `wrap_gain` bigger)."""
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
            stroke = max(2, round(size * stroke_ratio)) if stroke_ratio else 0
            line_h = round(size * 1.12)
            w = max(f.getlength(plain(ln)) for ln in lines) + 2 * stroke
            h = line_h * len(lines) + 2 * stroke
            if w <= max_w and h <= max_h:
                break
            size -= 4
        size = max(size, floor)
        f = load_font(font_path, size)
        stroke = max(2, round(size * stroke_ratio)) if stroke_ratio else 0
        box = TextBox(lines, size, font_path, stroke, round(size * 1.12),
                      round(max(f.getlength(plain(ln)) for ln in lines) + 2 * stroke),
                      round(size * 1.12) * len(lines) + 2 * stroke)
        if best is None or box.size > best.size * (1 + wrap_gain) + 8:     # wrap only when it makes the text clearly bigger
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


def draw_centred(img: Image.Image, box: TextBox, xy: tuple[int, int, int, int], colour: str) -> tuple[int, int, int, int]:
    """Text with its ink (not its font box, which sits low for Chinese) in the middle of xy; returns xy."""
    if len(box.lines) > 1:
        draw_box(img, box, (xy[0] + xy[2] - box.width) // 2, (xy[1] + xy[3] - box.height) // 2, colour, colour,
                 align="center", shadow=False)
        return xy
    line = plain(box.lines[0])
    x0, y0, x1, y1 = load_font(box.font_path, box.size).getbbox(line)
    d = ImageDraw.Draw(img)
    d.text(((xy[0] + xy[2] - x0 - x1) / 2, (xy[1] + xy[3] - y0 - y1) / 2), line, font=load_font(box.font_path, box.size),
           fill=colour)
    return xy


# ------------------------------------------------------------------ templates

def corner(style: dict, h: int) -> int:
    """brand.label.radius in px; without it, fully round ends."""
    r = style.get("radius")
    return h // 2 if r is None else min(int(r), h // 2)


def draw_label(img: Image.Image, text: str, font_path: Path | None, style: dict, margin: int = 40) -> tuple:
    """The series label: a pill in a top corner (台北大縱走第六段), the same on every episode.
    Returns its box (x0, y0, x1, y1) and the text size."""
    st = {**DEFAULT_LABEL, **{k: v for k, v in (style or {}).items() if v is not None}}
    box = fit(text, font_path, round(W * 0.6), 64, start=52, floor=26, stroke_ratio=0.0)
    pad_x, pad_y, bw = 26, 14, (5 if st.get("border") else 0)
    w, h = box.width + 2 * pad_x, box.height + 2 * pad_y
    x = margin if st.get("position", "top-left") != "top-right" else W - margin - w
    y = margin - 10
    if bw:
        rounded(img, (x - bw, y - bw, x + w + bw, y + h + bw), st["border"], corner(st, h) + bw)
    rounded(img, (x, y, x + w, y + h), st["fill"], corner(st, h))
    draw_centred(img, box, (x, y, x + w, y + h), st["color"])
    return (x - bw, y - bw, x + w + bw, y + h + bw), box.size


def draw_pill(img: Image.Image, text: str, font_path: Path | None, colour: str, side: str = "right",
              style: dict | None = None) -> tuple:
    """A short fact in a coloured pill (攻頂九五峯 375m): above the length badge on the right, or at the
    bottom on the left or in the centre."""
    box = fit(text, font_path, round(W * 0.5), 76, start=60, floor=28, stroke_ratio=0.0)
    pad_x, pad_y = 26, 14
    w, h = box.width + 2 * pad_x, box.height + 2 * pad_y
    x = {"right": W - 44 - w, "left": 44, "center": (W - w) // 2}[side]
    y = BADGE_ZONE[1] - 22 - h if side == "right" or x + w > BADGE_ZONE[0] else H - 36 - h
    fg = "#000000" if luminance(hex_rgb(colour)) > 0.55 else "#FFFFFF"
    rounded(img, (x, y, x + w, y + h), colour, corner(style or {}, h))
    draw_centred(img, box, (x, y, x + w, y + h), fg)
    return (x, y, x + w, y + h), box.size


def place_person(base: Image.Image, src: Image.Image, mask: Image.Image, spec: dict,
                 amount: float = 1.0) -> Image.Image:
    """Paste the person cut out of another frame (`mask`) onto the picture, standing on its bottom edge.
    spec: x = centre as a fraction of the width, height = share of the picture's height, outline = white
    edge, erase = polygons (fractions of the person's frame) the mask should not have kept.
    Returns where the person stands (a W × H mask)."""
    m = mask.convert("L").resize(src.size, Image.LANCZOS)
    m = m.point(lambda p: 0 if p < 90 else min(255, (p - 90) * 255 // 130))       # no grey halo from the background
    polygons = spec.get("erase") or []
    if polygons:
        hole = Image.new("L", src.size)
        for poly in polygons:
            ImageDraw.Draw(hole).polygon([(x * src.width, y * src.height) for x, y in poly], fill=255)
        m.paste(0, (0, 0), hole.filter(ImageFilter.GaussianBlur(1.5)))
    box = m.getbbox()
    if box is None:
        raise ValueError("the mask is empty — run cutout.py again, or erase less")
    h = max(1, round(H * float(spec.get("height", 0.92))))
    size = (max(1, round((box[2] - box[0]) * h / (box[3] - box[1]))), h)
    person = enhance(src.convert("RGB"), amount).crop(box).resize(size, Image.LANCZOS)
    m = m.crop(box).resize(size, Image.LANCZOS)
    x, y = round(W * float(spec.get("x", 0.75)) - size[0] / 2), H - h
    if spec.get("outline", True):
        pad = 14
        ring = Image.new("L", (size[0] + 2 * pad, h + pad))
        ring.paste(m, (pad, pad))
        ring = ring.filter(ImageFilter.MaxFilter(11)).filter(ImageFilter.GaussianBlur(1))
        base.paste((255, 255, 255, 255), (x - pad, y - pad), ring)
    base.paste(person.convert("RGBA"), (x, y), m)
    area = Image.new("L", (W, H))
    area.paste(m, (x, y))
    return area


def room_beside(area: Image.Image, side: str, y0: int, y1: int) -> int:
    """Pixels from the picture's `side` edge to the person, between the rows y0 and y1."""
    box = area.crop((0, y0, W, y1)).point(lambda p: 255 if p > 128 else 0).getbbox()
    return W if box is None else box[0] if side == "left" else W - box[2]


def render(frame: Image.Image, v: dict, font_path: Path | None, brand: dict | None = None,
           mask: Image.Image | None = None, person: tuple[Image.Image, Image.Image] | None = None) -> tuple[Image.Image, dict]:
    """Draw variant `v` ({template, text, subtext, accent, position, crop, enhance, cutout, label, pill,
    pill_color, person}) on a frame. `person` is (frame, mask) of the plan's `person`. `label` is the series label (thumbnail.py fills it from the channel's series);
    `pill` a short fact in a pill above the bottom corner.
    Returns the 1280×720 RGB image and its layout facts (text boxes, sizes) for the checks."""
    brand = brand or {}
    colors = brand.get("colors") or []
    accent = v.get("accent") or (colors[0] if colors else DEFAULT_ACCENT)
    base = enhance(crop16x9(frame.convert("RGB"), v.get("crop")), float(v.get("enhance", 1.0))).convert("RGBA")
    area = None
    if person is not None and v.get("person"):
        area = place_person(base, person[0], person[1], v["person"], float(v.get("enhance", 1.0)))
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
    layout = {"template": tmpl, "position": pos, "boxes": [], "picture": picture.convert("RGB")}
    margin = 56
    low = H - BADGE_ZONE[1] + 8                 # text at the bottom stays above the duration badge
    label, pill = has_text(v.get("label")), has_text(v.get("pill"))
    lstyle = {**DEFAULT_LABEL, **(brand.get("label") or {})}
    top = margin                                # the headline starts below the series label on its side
    if label and tmpl in ("bold", "clean", "badge"):
        lside = "right" if lstyle.get("position") == "top-right" else "left"
        if tmpl == "badge" or pos == "center" or pos == lside:
            top = 40 - 10 + 64 + 2 * 14 + 10 + 24
    pill_h = 76 + 2 * 14 + 22 if pill else 0
    pside = v.get("pill_position", "right")

    if tmpl == "bold" and text:
        center = pos == "center"
        valign = "bottom" if center else v.get("valign", "middle")
        if v.get("shade", True):
            if center:
                bottom_shade(base)
            else:
                side_shade(base, pos)
        max_w = W - 2 * margin if center else round(W * 0.56)
        if area is not None and not center:          # as wide as the person leaves free, beside the head when on top
            rows = {"top": (0, round(H * 0.45)), "middle": (top, H), "bottom": (H // 2, H)}[valign]
            max_w = max(round(W * 0.4), room_beside(area, pos, *rows) - margin - 24)
        sub_h = 0
        if sub:
            sbox = fit(sub, font_path, max_w - 40, 110, start=86, floor=34, stroke_ratio=0.0)
            sub_h = sbox.height + 40
        bottom = H - (low if pos in ("center", "right") else margin)     # right-hand text stays above the badge
        if pill and (center or pside in (pos, "center")):
            bottom -= pill_h
        # text at the top or bottom leaves the other half to the picture
        tall = bottom - top if center or valign == "middle" else min(bottom - top, round(H * 0.45))
        # at the top or bottom one line is better than two: it leaves more of the picture
        box = fit(text, font_path, max_w, tall - sub_h - 20, wrap_gain=0.0 if center or valign == "middle" else 0.35)
        total = box.height + (sub_h + 14 if sub else 0)
        y = (bottom - total if valign == "bottom" else top if valign == "top" else
             max(top, min((H - total) // 2, bottom - total)))
        x = (W - box.width) // 2 if center else (margin if pos == "left" else W - margin - box.width)
        layout["boxes"].append(("text", draw_box(base, box, x, y, "#FFFFFF", accent,
                                                 align="center" if center else pos), box.size))
        if sub:
            sx = (W - sbox.width - 40) // 2 if center else (x if pos == "left" else x + box.width - sbox.width - 40)
            sy = y + box.height + 14
            fg = "#000000" if luminance(hex_rgb(accent)) > 0.55 else "#FFFFFF"
            rounded(base, (sx, sy, sx + sbox.width + 40, sy + sub_h), accent, 14)
            layout["boxes"].append(("subtext", draw_centred(base, sbox, (sx, sy, sx + sbox.width + 40, sy + sub_h), fg), sbox.size))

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
            rounded(base, (bx, top, bx + bw, top + bh), accent, bh // 2)
            fg = "#000000" if luminance(hex_rgb(accent)) > 0.55 else "#FFFFFF"
            layout["boxes"].append(("badge", draw_centred(base, bbox_, (bx, top, bx + bw, top + bh), fg), bbox_.size))
        if text:
            bottom_shade(base, 0.65, 0.55)
            box = fit(text, font_path, W - 2 * margin, round(H * 0.42))
            x = margin if side == "left" else W - margin - box.width
            layout["boxes"].append(("text", draw_box(base, box, x, H - low - box.height, "#FFFFFF", accent,
                                                     align=side), box.size))

    if pill:
        pc = v.get("pill_color") or DEFAULT_PILL
        layout["boxes"].append(("pill", *draw_pill(base, pill, font_path, pc, pside, lstyle)))
    if label:
        layout["boxes"].append(("label", *draw_label(base, label, font_path, lstyle)))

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


def face_overlaps(layout: dict, faces: list[tuple[int, int, int, int]], share: float = 0.15) -> list[str]:
    """Text boxes that cover a face (x, y, w, h on the 1280×720 picture) by more than `share` of it.
    A translation is often longer than the original and grows into the face."""
    warn = []
    for name, (x0, y0, x1, y1), _ in layout["boxes"]:
        for fx, fy, fw, fh in faces:
            ix = max(0, min(x1, fx + fw) - max(x0, fx))
            iy = max(0, min(y1, fy + fh) - max(y0, fy))
            if fw * fh and ix * iy / (fw * fh) > share:
                warn.append(f"{name} covers a face ({ix * iy / (fw * fh):.0%} of it) — shorten the words, "
                            "move it with position, or reframe with crop")
                break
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
