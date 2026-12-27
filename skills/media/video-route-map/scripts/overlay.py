"""2D overlays drawn with Pillow on top of the 3D frame: the leg's title card, waypoint
labels, and the bottom panel with live distance / altitude and the route's elevation
profile. Sizes scale with the frame height (designed at 1080p)."""

from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ACCENT = (255, 107, 74)
ACCENT_LIGHT = (255, 190, 165)
GLASS = (9, 17, 23)
WHITE = (255, 255, 255)
MUTED = (178, 192, 196)

TEXT = {
    "zh": {"distance": "距離", "altitude": "海拔", "up": "爬升", "down": "下降", "leg": "第 {i} 段 / 共 {n} 段"},
    "en": {"distance": "DISTANCE", "altitude": "ALTITUDE", "up": "up", "down": "down", "leg": "Leg {i} of {n}"},
}


def ease(t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def ease_out_back(t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    c = 1.70158
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def fmt_km(m: float) -> str:
    return f"{m / 1000:.1f} km"


def fmt_m(m: float) -> str:
    return f"{round(m):,} m"


class Fonts:
    def __init__(self, path: str | None, s: float):
        self.path, self.s = path, s
        self._cache: dict[tuple[int, int], ImageFont.FreeTypeFont] = {}

    def __call__(self, size: float, bold: bool = False) -> ImageFont.FreeTypeFont:
        px = max(8, round(size * self.s))
        key = (px, int(bold))
        if key not in self._cache:
            if self.path is None:
                self._cache[key] = ImageFont.load_default(px)
            else:
                index = 0
                if bold and self.path.endswith(".ttc"):
                    index = _bold_index(self.path)
                try:
                    self._cache[key] = ImageFont.truetype(self.path, px, index=index)
                except OSError:
                    self._cache[key] = ImageFont.truetype(self.path, px)
        return self._cache[key]


def _bold_index(path: str) -> int:
    """Pick a Semibold/Bold face inside a .ttc collection if there is one."""
    for i in range(12):
        try:
            name = " ".join(ImageFont.truetype(path, 12, index=i).getname()).lower()
        except OSError:
            break
        if "semibold" in name or ("bold" in name and "extra" not in name):
            return i
    return 0


def glass(draw: ImageDraw.ImageDraw, box, radius: float, alpha: float = 0.66, outline=None, width: int = 0):
    draw.rounded_rectangle(box, radius=radius, fill=(*GLASS, round(255 * alpha)),
                           outline=outline, width=width)


class Overlay:
    def __init__(self, w: int, h: int, font_path: str | None, route: dict, lang: str = "zh"):
        self.w, self.h = w, h
        self.s = s = h / 1080
        self.f = Fonts(font_path, s)
        self.t = TEXT["zh" if lang.startswith("zh") else "en"]
        self.route = route
        self.margin = round(60 * s)
        # bottom panel geometry
        self.panel = (self.margin, h - self.margin - round(172 * s), w - self.margin, h - self.margin)
        x0, y0, x1, y1 = self.panel
        self.graph = (x0 + round(330 * s), y0 + round(20 * s), x1 - round(36 * s), y1 - round(42 * s))
        self._static = None

    # ------------------------------------------------------------------ profile
    def _gx(self, d: float) -> float:
        gx0, _, gx1, _ = self.graph
        return gx0 + (gx1 - gx0) * d / max(self.route["dist"][-1], 1.0)

    def _gy(self, e: float) -> float:
        _, gy0, _, gy1 = self.graph
        lo, hi = self.route["elev_range"]
        return gy1 - (gy1 - gy0) * (e - lo) / max(hi - lo, 1.0)

    def _profile_pts(self, d0: float, d1: float) -> list[tuple[float, float]]:
        dist, elev = self.route["dist"], self.route["elev"]
        pts = [(self._gx(d), self._gy(e)) for d, e in zip(dist, elev) if d0 <= d <= d1]
        return pts

    def static_layer(self) -> Image.Image:
        """Panel background, full profile and waypoint ticks (same in every frame)."""
        if self._static is not None:
            return self._static
        s, img = self.s, Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        glass(d, self.panel, 18 * s)
        gx0, gy0, gx1, gy1 = self.graph
        pts = self._profile_pts(0, self.route["dist"][-1])
        d.polygon([(gx0, gy1), *pts, (gx1, gy1)], fill=(255, 255, 255, 18))
        d.line(pts, fill=(255, 255, 255, 90), width=max(1, round(2 * s)), joint="curve")
        f = self.f(15)
        for wp in self.route["waypoints"]:
            x = self._gx(wp["dist"])
            for yy in range(round(gy0), round(gy1), max(2, round(6 * s))):
                d.line([(x, yy), (x, yy + max(1, round(2 * s)))], fill=(255, 255, 255, 50), width=1)
            tw = d.textlength(wp["name"], font=f)
            tx = min(max(x - tw / 2, gx0 - 10 * s), gx1 - tw + 10 * s)
            d.text((tx, gy1 + 10 * s), wp["name"], font=f, fill=(*MUTED, 230))
        self._static = img
        return img

    # ------------------------------------------------------------------ frame
    def draw(self, st: dict) -> Image.Image:
        """st: card {line1, title, stats, alpha, dx}, progress {d_from, d_head, d_leg0},
        head_elev, labels [{x, y, name, elev, alpha, emphasis, pulse}]."""
        img = self.static_layer().copy()
        d = ImageDraw.Draw(img)
        self._draw_profile(d, st)
        self._draw_counters(d, st)
        c = st.get("card")
        self._avoid = self.card_box(d, c) if c and c["alpha"] > 0.01 else None
        for lab in st.get("labels", []):
            self._draw_label(img, d, lab)
        c = st.get("card")
        if c and c["alpha"] > 0.01:
            self._draw_card(img, c)
        return img

    def _draw_profile(self, d, st):
        s = self.s
        p = st["progress"]
        gx0, gy0, gx1, gy1 = self.graph
        done = self._profile_pts(0, p["d_leg0"])
        if len(done) > 1:
            d.line(done, fill=(*ACCENT_LIGHT, 170), width=max(1, round(2.5 * s)), joint="curve")
        cur = self._profile_pts(p["d_leg0"], p["d_head"])
        if len(cur) > 1:
            d.polygon([(cur[0][0], gy1), *cur, (cur[-1][0], gy1)], fill=(*ACCENT, 95))
            d.line(cur, fill=(*ACCENT, 255), width=max(2, round(3.5 * s)), joint="curve")
        hx, hy = self._gx(p["d_head"]), self._gy(st["head_elev"])
        r = 6 * s
        d.ellipse((hx - 2.2 * r, hy - 2.2 * r, hx + 2.2 * r, hy + 2.2 * r), fill=(*ACCENT, 70))
        d.ellipse((hx - r, hy - r, hx + r, hy + r), fill=WHITE)

    def _draw_counters(self, d, st):
        s = self.s
        x0, y0, _, y1 = self.panel
        lx = x0 + 30 * s
        lab, big = self.f(17), self.f(40, bold=True)
        d.text((lx, y0 + 22 * s), self.t["distance"], font=lab, fill=MUTED)
        d.text((lx, y0 + 44 * s), fmt_km(st["progress"]["d_head"]), font=big, fill=WHITE)
        # one column for the whole clip: past 10 km the distance is wider and ran into the altitude
        ax = lx + max(150 * s, d.textlength(fmt_km(self.route["dist"][-1]), font=big) + 26 * s)
        d.text((ax, y0 + 22 * s), self.t["altitude"], font=lab, fill=MUTED)
        d.text((ax, y0 + 44 * s), fmt_m(st["head_elev"]), font=big, fill=ACCENT_LIGHT)
        # leg stats underneath
        if st.get("leg_note"):
            d.text((lx, y1 - 40 * s), st["leg_note"], font=self.f(17), fill=(*MUTED, 220))

    def _draw_label(self, img, d, lab):
        if lab["alpha"] <= 0.01:
            return
        s = self.s
        a = lab["alpha"]
        scale = 1.0 + 0.14 * lab.get("pulse", 0.0)
        x, y = lab["x"], lab["y"]
        stem = 54 * s * (1.12 if lab.get("emphasis") else 1.0)
        fn, fe = self.f(24 * scale, bold=True), self.f(19 * scale)
        name, elev = lab["name"], lab.get("elev")
        tw = d.textlength(name, font=fn)
        ew = d.textlength(elev, font=fe) if elev else 0
        padx, h = 14 * s * scale, 44 * s * scale
        wbox = tw + (ew + 12 * s if elev else 0) + 2 * padx
        edge = 12 * s
        bx0 = min(max(x - wbox / 2, edge), self.w - wbox - edge)   # keep the pill inside the frame
        by1 = y - stem
        by0 = by1 - h
        if by0 < edge or y > self.panel[1]:                     # off the top, or under the panel
            return
        box = self._avoid
        if box and bx0 < box[2] and bx0 + wbox > box[0] and by0 < box[3] and by1 > box[1]:
            a *= 0.2                                            # under the title card: nearly hide
        d.line([(x, y), (x, y - stem)], fill=(255, 255, 255, round(170 * a)), width=max(1, round(2 * s)))
        d.ellipse((x - 4 * s, y - 4 * s, x + 4 * s, y + 4 * s), fill=(255, 255, 255, round(235 * a)))
        col = ACCENT if lab.get("emphasis") else (255, 255, 255)
        if lab.get("emphasis") and lab.get("pulse", 0) > 0:
            glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
            ImageDraw.Draw(glow).rounded_rectangle((bx0, by0, bx0 + wbox, by1), radius=h / 2,
                                                   fill=(*ACCENT, round(150 * lab["pulse"] * a)))
            img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(14 * s)))
            d = ImageDraw.Draw(img)
        glass(d, (bx0, by0, bx0 + wbox, by1), h / 2, alpha=0.74 * a,
              outline=(*col, round((230 if lab.get("emphasis") else 70) * a)), width=max(1, round(2 * s)))
        ty = by0 + (h - fn.size) / 2 - 3 * s
        d.text((bx0 + padx, ty), name, font=fn, fill=(255, 255, 255, round(255 * a)))
        if elev:
            d.text((bx0 + padx + tw + 12 * s, by0 + (h - fe.size) / 2 - 2 * s), elev, font=fe,
                   fill=(*ACCENT_LIGHT, round(255 * a)))

    def card_box(self, d, c) -> tuple[float, float, float, float]:
        s = self.s
        f1, f2, f3 = self.f(20), self.f(50, bold=True), self.f(23)
        w = max(d.textlength(c["line1"], font=f1), d.textlength(c["title"], font=f2),
                d.textlength(c["stats"], font=f3)) + 74 * s
        x = self.margin + c.get("dx", 0.0)
        return x, self.margin, x + w, self.margin + 168 * s

    def _draw_card(self, img, c):
        s = self.s
        a = c["alpha"]
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        f1, f2, f3 = self.f(20), self.f(50, bold=True), self.f(23)
        x = self.margin + c.get("dx", 0.0)
        y = self.margin
        w = max(d.textlength(c["line1"], font=f1), d.textlength(c["title"], font=f2),
                d.textlength(c["stats"], font=f3)) + 74 * s
        hgt = 168 * s
        glass(d, (x, y, x + w, y + hgt), 18 * s, alpha=0.66)
        d.rounded_rectangle((x, y, x + 7 * s, y + hgt), radius=3 * s, fill=ACCENT)
        d.text((x + 36 * s, y + 22 * s), c["line1"], font=f1, fill=ACCENT_LIGHT)
        d.text((x + 36 * s, y + 52 * s), c["title"], font=f2, fill=WHITE)
        d.text((x + 36 * s, y + 122 * s), c["stats"], font=f3, fill=MUTED)
        if a < 1:
            alpha = layer.getchannel("A").point(lambda v: round(v * a))
            layer.putalpha(alpha)
        img.alpha_composite(layer)


def composite(frame: np.ndarray, over: Image.Image, vignette: np.ndarray | None = None) -> np.ndarray:
    """Alpha-blend an RGBA overlay onto an RGB frame (uint8 arrays)."""
    o = np.asarray(over, dtype=np.uint16)
    a = o[..., 3:4]
    base = frame.astype(np.uint16)
    if vignette is not None:
        base = (base * vignette[..., None]).astype(np.uint16) >> 8
    out = (o[..., :3] * a + base * (255 - a)) // 255
    return out.astype(np.uint8)


def vignette_mask(w: int, h: int, strength: float = 0.28) -> np.ndarray:
    """Multiplier ×256 that darkens the corners a little (uint16)."""
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2) / math.sqrt(2)
    m = 1.0 - strength * np.clip((r - 0.45) / 0.55, 0, 1) ** 1.6
    return (m * 256).astype(np.uint16)
