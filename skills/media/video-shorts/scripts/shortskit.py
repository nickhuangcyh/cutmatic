"""The pure parts of video-shorts: picture-box geometry, frame snapping, the burned-in text
(ASS) and the checks on a Short's plan. Nothing here runs ffmpeg, so the tests run anywhere.

Times: `a`/`b` and caption times are seconds of the source render (the film). Inside a Short
everything is counted in frames, so text changes on the frame the picture changes.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable

CANVAS = (1080, 1920)        # the Short, 9:16
BOX_CY = 985                 # vertical centre of the picture box on the 1080×1920 canvas
BOXES = {"4:3": 4 / 3, "16:9": 16 / 9, "1:1": 1.0, "full": 9 / 16}
DEFAULT_BOX = "4:3"
CONTIG = 0.03                # joins closer than this are one continuous piece of the film
TIME_LABEL = re.compile(r"[天日早晚午夜]|\d:\d\d|\bday\b", re.I)    # a label that stays true over the next shots
LABEL_SECS = 3.0             # a label (第 2 天) shows at most this long
END_SECS = 2.8               # the end call to action covers the last seconds
TINY = 0.5                   # a segment shorter than this reads as a flash
EDGE_CUT = 0.3               # a shot change this close inside a segment edge shows as a flash
CAP_MIN_OVERLAP = 0.15       # a film caption must overlap a segment this much to be shown
RECOMMENDED_MAX = 60.0       # what works for a promo Short
YOUTUBE_MAX = 180.0          # YouTube's limit for a Short
SAFE_BOTTOM = 1440           # Shorts' title / channel / description cover the bottom ~25 %
FADE_IN, FADE_OUT = 0.03, 0.06   # audio fades at joins that are not continuous

ACCENT = "&H0000C8FF&"       # #FFC800 yellow, ASS colours are &HAABBGGRR
WHITE = "&H00FFFFFF&"
IG_END = "完整版在 YouTube\n連結在我的主頁"

# name: size, outline, shadow, alignment (8 top, 2 bottom), margin L, R, V
STYLES = {
    "Title": (150, 11, 4, 8, 50, 50, 230),
    "Label": (88, 8, 3, 8, 60, 60, 600),
    "Cap": (92, 8, 3, 2, 70, 70, CANVAS[1] - SAFE_BOTTOM),
    "End": (104, 10, 4, 8, 50, 50, 600),
}


def even(x: float) -> int:
    return 2 * round(x / 2)


# ------------------------------------------------------------------ geometry

def crop_width(box: str, src_w: int, src_h: int) -> int:
    """Width of the source crop for a box: the whole height, as wide as the box's aspect."""
    if box not in BOXES:
        raise ValueError(f"unknown box {box!r} (one of {', '.join(BOXES)})")
    return min(src_w, even(src_h * BOXES[box]))


def box_geometry(box: str, src_w: int, src_h: int, canvas: tuple[int, int] = CANVAS) -> dict:
    """Where a segment's picture sits on the canvas.

    The crop is the source's whole height; it is scaled to the canvas width and centred around
    BOX_CY. `full` fills the canvas (no blurred fill)."""
    cw_out, ch_out = canvas
    cw = crop_width(box, src_w, src_h)
    if box == "full":
        h = ch_out
    else:
        h = min(ch_out, even(cw_out * src_h / cw))
    cy = BOX_CY * ch_out / CANVAS[1]
    y = int(min(max(round(cy - h / 2), 0), ch_out - h))
    return {"crop_w": cw, "crop_h": src_h, "w": cw_out, "h": h, "y": y, "fill": h < ch_out}


def cx_at(kf: list[list[float]], t: float) -> float:
    """Horizontal crop centre (0–1) at source time t: linear between keyframes, held outside."""
    if not kf:
        return 0.5
    kf = sorted(kf, key=lambda k: k[0])
    if t <= kf[0][0]:
        return kf[0][1]
    for (t0, c0), (t1, c1) in zip(kf, kf[1:]):
        if t < t1:
            return c0 + (c1 - c0) * (t - t0) / (t1 - t0) if t1 > t0 else c1
    return kf[-1][1]


def crop_x(c: float, src_w: int, cw: int) -> float:
    """Left edge of the crop for centre c (0–1), kept inside the frame."""
    return min(max(c * src_w - cw / 2, 0.0), float(src_w - cw))


def cx_expr(kf: list[list[float]], a: float, src_w: int, cw: int) -> str:
    """The same as crop_x(cx_at(kf, a + t)) as an ffmpeg expression in t (seconds into the segment)."""
    kf = sorted(([t - a, c] for t, c in (kf or [[a, 0.5]])), key=lambda k: k[0])
    e = f"{kf[-1][1]}"
    for (t0, c0), (t1, c1) in reversed(list(zip(kf, kf[1:]))):
        span = max(t1 - t0, 1e-6)
        e = f"if(lt(t\\,{t1:.4f})\\,{c0}+({c1}-{c0})*clip((t-{t0:.4f})/{span:.4f}\\,0\\,1)\\,{e})"
    if len(kf) > 1:
        e = f"if(lt(t\\,{kf[0][0]:.4f})\\,{kf[0][1]}\\,{e})"
    return f"clip(({e})*{src_w}-{cw / 2}\\,0\\,{src_w - cw})"


# ------------------------------------------------------------------ frames

def snap(segs: list[dict], fps: float) -> list[dict]:
    """Snap every segment to whole frames of the source.

    Returns one dict per segment: fa/fb (source frames, fb exclusive), n frames, a/b (snapped
    seconds), at (first frame in the Short) and whether it continues the previous / next
    segment without a gap (`contig_prev` / `contig_next`). A join within CONTIG s of contiguous
    is made exactly contiguous, so no frame is repeated or skipped."""
    out: list[dict] = []
    at = 0
    for i, s in enumerate(segs):
        a, b = float(s["a"]), float(s["b"])
        fa, fb = round(a * fps), round(b * fps)
        contig = bool(out) and abs(float(segs[i - 1]["b"]) - a) < CONTIG
        if contig:
            fa = out[-1]["fb"]
            out[-1]["contig_next"] = True
        n = fb - fa
        if n <= 0:
            raise ValueError(f"segment {i + 1} ({a:.2f}–{b:.2f}) is empty")
        out.append({"i": i, "fa": fa, "fb": fb, "n": n, "a": fa / fps, "b": fb / fps, "at": at,
                    "contig_prev": contig, "contig_next": False})
        at += n
    return out


def total_frames(snapped: list[dict]) -> int:
    return sum(s["n"] for s in snapped)


def where(snapped: list[dict], t: float, fps: float) -> tuple[int, float] | None:
    """(segment index, source seconds) shown at t seconds into the Short."""
    f = int(t * fps + 1e-6)
    for s in snapped:
        if s["at"] <= f < s["at"] + s["n"]:
            return s["i"], (s["fa"] + f - s["at"]) / fps
    return None


def parse_time(s: str | float) -> float:
    """'1:02.5' / '0:12' / '75' / 75.0 -> seconds."""
    if isinstance(s, int | float):
        return float(s)
    parts = str(s).strip().split(":")
    v = 0.0
    for p in parts:
        v = v * 60 + float(p)
    return v


def fmt(t: float) -> str:
    """Seconds -> m:ss.s (h:mm:ss.s past an hour)."""
    t = max(t, 0.0)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:04.1f}" if h else f"{int(m)}:{s:04.1f}"


def ass_time(frame: int, fps: float) -> str:
    """ASS time for "from this frame on".

    libass shows an event when start ≤ the frame's time in whole milliseconds, and ASS stores
    centiseconds. Rounding a frame's time to the nearest centisecond sometimes lands after the
    frame, and the text then changes one frame late (seen at cuts). Rounding the frame's whole
    milliseconds down to a centisecond always lands after the previous frame (frames are more
    than 10 ms apart below 100 fps) and never after this one; the 0.01 ms margin absorbs float
    error in how the filter computes the frame's time."""
    if frame <= 0:
        return "0:00:00.00"
    cs = math.floor(frame / fps * 1000 - 0.01) // 10
    h, rem = divmod(cs, 360000)
    m, rem = divmod(rem, 6000)
    s, c = divmod(rem, 100)
    return f"{h}:{m:02d}:{s:02d}.{c:02d}"


# ------------------------------------------------------------------ text

ACCENT_RE = re.compile(r"\{([^{}]+)\}")


def accent(line: str, colour: str = ACCENT) -> str:
    """`竟然變{賞雪}` -> the accent word in the accent colour (ASS override tags)."""
    return ACCENT_RE.sub(lambda m: "{\\c" + colour + "}" + m[1] + "{\\c" + WHITE + "}", line)


def plain(line: str) -> str:
    """The text as seen: accent braces removed."""
    return ACCENT_RE.sub(lambda m: m[1], line)


def markup_problem(line: str) -> str | None:
    rest = ACCENT_RE.sub("", line)
    if "{" in rest or "}" in rest:
        return "unbalanced { } — mark one accent word as {word}"
    return None


def ass_safe(text: str) -> str:
    """Caption / label text as literal ASS text (braces start override tags)."""
    return str(text).replace("{", "（").replace("}", "）").replace("\\", "＼").replace("\n", "\\N")


def hex_to_ass(colour: str) -> str:
    """'#FFC800' -> '&H0000C8FF&'; an ASS colour is returned as is."""
    c = colour.strip()
    if c.upper().startswith("&H"):
        return c if c.endswith("&") else c + "&"
    c = c.lstrip("#")
    if not re.fullmatch(r"[0-9A-Fa-f]{6}", c):
        raise ValueError(f"colour {colour!r}: write it as #RRGGBB")
    r, g, b = c[0:2], c[2:4], c[4:6]
    return f"&H00{b}{g}{r}&".upper()


def segment_caps(seg: dict, film_caps: list[tuple[float, float, str]]) -> list[tuple[float, float, str]]:
    """Captions shown during a segment: its `caps` overrides (an empty list = none), else the
    film's captions that overlap it by at least CAP_MIN_OVERLAP s at both ends."""
    src = [tuple(c[:3]) for c in seg["caps"]] if "caps" in seg else film_caps
    a, b = float(seg["a"]), float(seg["b"])
    return [(float(x), float(y), str(t)) for x, y, t in src
            if float(y) > a + CAP_MIN_OVERLAP and float(x) < b - CAP_MIN_OVERLAP and str(t).strip()]


def events(short: dict, snapped: list[dict], film_caps: list[tuple[float, float, str]], fps: float,
           end_text: str | None = None, title_lines: list[str] | None = None,
           accent_colour: str = ACCENT) -> list[dict]:
    """Every burned-in text of a Short, in frames of the Short: {layer, f0, f1, style, text}.

    - Title: the whole Short, at the top.
    - Label: when its segment starts, ≤ LABEL_SECS, never into the next label or the end text;
      with `label_hold: false` it ends with its segment (第 4 隻: it names what is in the picture).
    - Captions: the film's (or the segment's `caps`), cut to the segment; the same line
      running across a contiguous join is one event; never two at once.
    - End: the last END_SECS s."""
    segs = short.get("segs", [])
    total = total_frames(snapped)
    end_text = short.get("end", "") if end_text is None else end_text
    end_f0 = max(total - round(END_SECS * fps), 0) if end_text else total
    label_starts = [s["at"] for s, seg in zip(snapped, segs) if seg.get("label")]
    out: list[dict] = []
    caps: list[dict] = []
    for s, seg in zip(snapped, segs):
        if seg.get("label"):
            later = [f for f in label_starts if f > s["at"]]
            f1 = min(s["at"] + round(LABEL_SECS * fps), later[0] if later else total, end_f0)
            if seg.get("label_hold") is False:
                f1 = min(f1, s["at"] + s["n"])
            if f1 > s["at"]:
                out.append({"layer": 1, "f0": s["at"], "f1": f1, "style": "Label", "text": ass_safe(seg["label"])})
        for x, y, text in segment_caps(seg, film_caps):
            f0 = s["at"] + max(round((x - s["a"]) * fps), 0)
            f1 = s["at"] + min(round((y - s["a"]) * fps), s["n"])
            if f1 <= f0:
                continue
            text = ass_safe(text)
            if caps and caps[-1]["text"] == text and f0 <= caps[-1]["f1"] + 1:
                caps[-1]["f1"] = max(caps[-1]["f1"], f1)
                continue
            if caps and f0 < caps[-1]["f1"]:
                caps[-1]["f1"] = f0
            caps.append({"layer": 0, "f0": f0, "f1": f1, "style": "Cap", "text": text})
    out += [c for c in caps if c["f1"] > c["f0"]]
    lines = title_lines if title_lines is not None else short.get("title_lines", [])
    if lines:
        out.append({"layer": 2, "f0": 0, "f1": total, "style": "Title",
                    "text": "{\\fad(0,300)}" + "\\N".join(accent(ass_safe_keep_accent(x), accent_colour) for x in lines)})
    if end_text:
        out.append({"layer": 3, "f0": end_f0, "f1": total, "style": "End",
                    "text": "{\\fad(250,0)\\fscx90\\fscy90\\t(0,250,\\fscx100\\fscy100)}" + ass_safe(end_text)})
    return sorted(out, key=lambda e: (e["f0"], e["layer"]))


def ass_safe_keep_accent(line: str) -> str:
    """Like ass_safe, but keeps the {word} accent markup for accent()."""
    return str(line).replace("\\", "＼").replace("\n", " ")


def ass_document(evs: list[dict], fps: float, font: str, accent_colour: str = ACCENT, bold: bool = False,
                 total: int | None = None) -> str:
    """The .ass file: 1080×1920 script resolution (libass scales it to the video's size)."""
    b = -1 if bold else 0
    styles = []
    for name, (size, outline, shadow, align, ml, mr, mv) in STYLES.items():
        colour = accent_colour if name == "End" else WHITE
        styles.append(f"Style: {name},{font},{size},{colour},&H00FFFFFF,&H00000000,&H80000000,{b},0,0,0,"
                      f"100,100,0,0,1,{outline},{shadow},{align},{ml},{mr},{mv},1")
    total = total if total is not None else max((e["f1"] for e in evs), default=0)
    lines = []
    for e in evs:
        end = ass_time(e["f1"], fps) if e["f1"] < total else ass_time(total + 1, fps)
        lines.append(f"Dialogue: {e['layer']},{ass_time(e['f0'], fps)},{end},{e['style']},,0,0,0,,{e['text']}")
    return ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 0\n"
            "ScaledBorderAndShadow: yes\n\n[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, "
            "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
            "MarginL, MarginR, MarginV, Encoding\n" + "\n".join(styles) +
            "\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
            + "\n".join(lines) + "\n")


def text_room(style: str) -> int:
    """Pixels a line of this style may take on the 1080-wide canvas."""
    _, _, _, _, ml, mr, _ = STYLES[style]
    return CANVAS[0] - ml - mr


def missing_glyphs(text: str, cmap: set[int]) -> list[str]:
    """Characters of text the font can't draw (emoji, rare symbols): they burn in as boxes or nothing."""
    return sorted({ch for ch in text if not ch.isspace() and ord(ch) >= 0x20 and ord(ch) not in cmap
                   and ch not in "\u200d\ufe0f"})


# ------------------------------------------------------------------ checks

def overlaps(a: float, b: float, ivs: list[tuple[float, float, str]], margin: float = 0.0) -> list[tuple]:
    """Intervals of ivs that a..b overlaps (by more than margin)."""
    return [iv for iv in ivs if a < iv[1] - margin and b > iv[0] + margin]


def burned_texts(short: dict, film_caps: list[tuple[float, float, str]],
                 variant_ends: dict[str, str] | None = None) -> dict[str, str]:
    """{where: text} of everything burned into the picture of a Short and its variants."""
    sid = short.get("id", "?")
    out = {f"{sid} title": " / ".join(plain(x) for x in short.get("title_lines", []))}
    if short.get("end"):
        out[f"{sid} end"] = short["end"]
    for name, v in (short.get("variants") or {}).items():
        if v.get("end"):
            out[f"{sid} {name} end"] = v["end"]
    for name, end in (variant_ends or {}).items():
        out.setdefault(f"{sid} {name} end", end)
    for i, seg in enumerate(short.get("segs", []), 1):
        if seg.get("label"):
            out[f"{sid} seg {i} label"] = seg["label"]
        for j, (x, _, t) in enumerate(segment_caps(seg, film_caps), 1):
            out[f"{sid} seg {i} caption {j} ({fmt(x)})"] = t
    return out


def meta_texts(short: dict) -> dict[str, str]:
    sid = short.get("id", "?")
    m = short.get("meta") or {}
    out = {f"{sid} meta.title": m.get("title", ""), f"{sid} meta.description": m.get("description", ""),
           f"{sid} meta.tags": " ".join(m.get("tags") or []), f"{sid} pinned_comment": short.get("pinned_comment", "")}
    for lang, loc in (m.get("localizations") or {}).items():
        out[f"{sid} meta.localizations.{lang}"] = f"{loc.get('title', '')} {loc.get('description', '')}"
    return {k: v for k, v in out.items() if v}


def name_warnings(short: dict, terms: dict[str, dict]) -> list[str]:
    """Places the localized texts name differently from the film's own translation (「社子島」 is Shezi
    Island in the film's captions and was Shezidao in the Short's title). One line per place; a name
    that is only a hashtag in the original, or part of a longer name, is not checked."""
    m = short.get("meta") or {}
    plain = lambda x: re.sub(r"[\s#]", "", x).lower()   # noqa: E731 - #TaipeiGrandTrail is the name too
    out = []
    for part in ("title", "description"):
        text = re.sub(r"#\S+", "", m.get(part) or "")
        for term in sorted(terms, key=len, reverse=True):
            if term not in text:
                continue
            text = text.replace(term, " ")
            differ = [f"{lang} {want}" for lang, loc in (m.get("localizations") or {}).items()
                      if (want := (terms[term] or {}).get(lang)) and loc.get(part)
                      and plain(want) not in plain(loc[part])]
            if differ:
                out.append(f"{short.get('id', '?')} {part}: '{term}' is left out or named differently from the film's "
                           f"translation, which has: {', '.join(differ)}")
    return out


def has_zone(iso: str) -> bool:
    """An ISO 8601 date-time with a time zone (Z or ±hh:mm)."""
    from datetime import datetime
    try:
        return datetime.fromisoformat(str(iso).replace("Z", "+00:00")).tzinfo is not None
    except ValueError:
        return False


def check_short(short: dict, ctx: dict, variants: list[str] | None = None) -> tuple[list[str], list[str]]:
    """Errors and warnings for one Short.

    ctx: fps, src_dur, transitions / cards [(start, end, what)] and cuts [t] on the film,
    film_caps [(start, end, text)], measure(text, style) -> px or None, cmap set or None,
    avoid(texts) -> list of problem lines, vsrc(name) -> {"dur"} or None."""
    E: list[str] = []
    W: list[str] = []
    sid = short.get("id", "?")
    fps = ctx["fps"]
    frame = 1 / fps
    segs = short.get("segs") or []
    if not segs:
        return [f"{sid}: no segments"], W
    for i, seg in enumerate(segs, 1):
        a, b = float(seg["a"]), float(seg["b"])
        tag = f"{sid} seg {i} ({fmt(a)}–{fmt(b)})"
        if b <= a:
            E.append(f"{tag}: ends before it starts")
            continue
        if a < 0 or b > ctx["src_dur"] + frame:
            E.append(f"{tag}: outside the film (0–{fmt(ctx['src_dur'])})")
        if b - a < TINY:
            W.append(f"{tag}: only {b - a:.2f} s — reads as a flash; lengthen it or drop it")
        for t0, t1, what in overlaps(a, b, ctx.get("transitions", []), margin=frame / 2):
            E.append(f"{tag}: inside a transition ({what} {fmt(t0)}–{fmt(t1)}) — its frames blend two shots; "
                     f"start at or after {t1:.2f} or end at or before {t0:.2f}")
        # a vsrc segment shows the raw clip, which has no cards on it
        for t0, t1, what in [] if seg.get("vsrc") else overlaps(a, b, ctx.get("cards", []), margin=frame / 2):
            E.append(f"{tag}: a place card is on screen ({what} {fmt(t0)}–{fmt(t1)}) — it sits lower left in the "
                     "film and gets cropped or doubled; pick a moment outside the card")
        for c in ctx.get("cuts", []):
            if a + frame < c < a + EDGE_CUT:
                W.append(f"{tag}: the film cuts {c - a:.2f} s after the start — a flash of the previous shot; "
                         f"start at {c:.2f}")
            if b - EDGE_CUT < c < b - frame:
                W.append(f"{tag}: the film cuts {b - c:.2f} s before the end — a flash of the next shot; "
                         f"end at {c:.2f}")
        box = seg.get("box", DEFAULT_BOX)
        if box not in BOXES:
            E.append(f"{tag}: box {box!r} — use 4:3 (people), 16:9 (wide views, action), 1:1 or full")
        elif box == "full":
            W.append(f"{tag}: full-bleed 9:16 crop — faces get very big and wide action is cut off; "
                     "only for a subject that fills the frame")
        for t, _c in seg.get("cx") or []:
            if not a - 1 <= t <= b + 1:
                W.append(f"{tag}: cx keyframe at {t:.2f} is outside the segment")
        for c in seg.get("caps") or []:
            if len(c) < 3 or not all(isinstance(x, int | float) for x in c[:2]):
                E.append(f"{tag}: caps entries are [start, end, text] in film seconds")
            elif not (c[1] > a and c[0] < b):
                W.append(f"{tag}: caption override 「{c[2]}」 is outside the segment — never shown")
        if seg.get("vsrc"):
            info = ctx.get("vsrc", lambda _n: None)(seg["vsrc"])
            if info is None:
                E.append(f"{tag}: vsrc {seg['vsrc']} not found (a media id or a path from the footage folder)")
            elif "vin" not in seg:
                E.append(f"{tag}: vsrc needs vin (seconds into the clip where the picture starts)")
            elif seg["vin"] + (b - a) > info["dur"] + frame:
                E.append(f"{tag}: vsrc is {info['dur']:.2f} s long — vin {seg['vin']} + {b - a:.2f} s runs past it")
            elif info.get("note"):
                W.append(f"{tag}: {info['note']}")
    try:
        snapped = snap(segs, fps)
    except ValueError as e:
        return E + [f"{sid}: {e}"], W
    for ev in events(short, snapped, [], fps):
        if ev["style"] != "Label":
            continue
        i = next(k for k, s in enumerate(snapped) if s["at"] == ev["f0"])
        if "label_hold" in segs[i] or TIME_LABEL.search(segs[i]["label"]):
            continue
        over = (ev["f1"] - snapped[i]["at"] - snapped[i]["n"]) / fps
        if over > EDGE_CUT:
            W.append(f"{sid} seg {i + 1}: its label 「{segs[i]['label']}」 stays {over:.1f} s over the next segment — "
                     "if it names what is in this picture (第 4 隻) set label_hold: false; if it holds there too, true")
    total = total_frames(snapped) / fps
    if total > YOUTUBE_MAX:
        E.append(f"{sid}: {total:.1f} s — longer than YouTube's {YOUTUBE_MAX:.0f} s limit for a Short")
    elif total > RECOMMENDED_MAX:
        W.append(f"{sid}: {total:.1f} s — over {RECOMMENDED_MAX:.0f} s; a promo Short works best shorter")
    lines = short.get("title_lines") or []
    if not lines:
        W.append(f"{sid}: no title_lines — the top of the Short stays empty")
    if len(lines) > 2:
        E.append(f"{sid}: {len(lines)} title lines — at most 2")
    if sum(len(ACCENT_RE.findall(x)) for x in lines) > 1:
        W.append(f"{sid}: more than one accent word — one carries the hook, two compete")
    if not short.get("end"):
        W.append(f"{sid}: no end text — nothing points to the full video")
    measure: Callable | None = ctx.get("measure")
    texts: list[tuple[str, str, str]] = [(f"{sid} title line {k}", plain(x), "Title") for k, x in enumerate(lines, 1)]
    for k, x in enumerate(lines, 1):
        if (p := markup_problem(x)):
            E.append(f"{sid} title line {k}: {p}")
    ends = {"end": short.get("end", "")}
    for name in [*(short.get("variants") or {}), *(variants or [])]:
        v = (short.get("variants") or {}).get(name, {})
        ends[name] = v.get("end") or (IG_END if name == "ig" else short.get("end", ""))
    texts += [(f"{sid} {k} text", v, "End") for k, v in ends.items() if v]
    for i, seg in enumerate(segs, 1):
        if seg.get("label"):
            texts.append((f"{sid} seg {i} label", seg["label"], "Label"))
        for x, _, t in segment_caps(seg, ctx.get("film_caps", [])):
            texts.append((f"{sid} seg {i} caption at {fmt(x)}", t, "Cap"))
    cmap = ctx.get("cmap")
    for where_, text, style in texts:
        if not style:
            continue
        if cmap is not None and (miss := missing_glyphs(text, cmap)):
            E.append(f"{where_}: 「{text}」 — the font has no {' '.join(miss)} (burns in as a box or nothing); "
                     "use plain text or an arrow (→ ↓) instead")
        if measure is None:
            continue
        px = max((measure(x, style) or 0) for x in text.split("\n")) if text else 0
        if not px:
            continue
        room = text_room(style)
        if px > room:
            if style == "Title":
                E.append(f"{where_}: 「{text}」 is {px} px wide, room for {room} — it would wrap into the picture; "
                         "shorten it or move words to the other line")
            elif style == "Cap":
                W.append(f"{where_}: 「{text}」 wraps to two lines ({px} px, room {room}) — fine if rare; or give the "
                         "segment a shorter caps override")
            else:
                W.append(f"{where_}: 「{text}」 is {px} px wide, room for {room} — it wraps; shorten it")
    if (avoid := ctx.get("avoid")):
        extra = {k: v for k, v in ends.items() if k != "end"}
        E += avoid({**burned_texts(short, ctx.get("film_caps", []), extra), **meta_texts(short)})
    W += name_warnings(short, ctx.get("names") or {})
    if short.get("publish_at") and not has_zone(short["publish_at"]):
        E.append(f"{sid} publish_at {short['publish_at']!r}: write an ISO 8601 time with its zone, "
                 "e.g. 2026-12-20T20:00:00+08:00")
    m = short.get("meta") or {}
    if m:
        if len(m.get("title", "")) > 100:
            E.append(f"{sid} meta.title: {len(m['title'])} characters — YouTube allows 100")
        tags = re.findall(r"(?<!\S)#\w+", m.get("description", ""))
        if len(tags) > 3:
            W.append(f"{sid} meta.description: {len(tags)} hashtags — only 3 show above the title; 2–3 is plenty")
    return E, W


# ------------------------------------------------------------------ ffmpeg graph

def audio_chain(n: int, fps: float, skip: float, contig_prev: bool, contig_next: bool) -> str:
    """One segment's sound from the film's (mastered) mix: exactly n frames long, with short
    fades only where the join is not continuous (a click otherwise; a dip if faded when it is)."""
    d = n / fps
    f = [f"atrim=start={skip:.6f}:duration={d:.6f}", "asetpts=PTS-STARTPTS", f"apad=whole_dur={d:.6f}",
         "aformat=sample_rates=48000:channel_layouts=stereo"]
    if not contig_prev:
        f.append(f"afade=t=in:d={FADE_IN}")
    if not contig_next:
        f.append(f"afade=t=out:st={max(d - FADE_OUT, 0):.6f}:d={FADE_OUT}")
    return ",".join(f)


def video_chain(seg: dict, fps_q: str, canvas: tuple[int, int], pre: list[str] | None = None) -> list[str]:
    """Filter lines for one segment's picture: n frames, cropped to its box, on a blurred, darker copy.

    seg: i, vi (input index), n, a (source seconds of the first frame), kf (cx keyframes),
    src_w, src_h, box."""
    i, g = seg["i"], box_geometry(seg["box"], seg["src_w"], seg["src_h"], canvas)
    x = cx_expr(seg["kf"], seg["a"], seg["src_w"], g["crop_w"])
    head = ",".join([*(pre or []), "setpts=PTS-STARTPTS", f"fps={fps_q}", f"trim=end_frame={seg['n']}",
                     "setpts=PTS-STARTPTS", f"crop={g['crop_w']}:{g['crop_h']}:'{x}':0"])
    W, H = canvas
    if not g["fill"]:
        return [f"[{seg['vi']}:v]{head},scale={W}:{H}:flags=lanczos,setsar=1,format=yuv420p[v{i}]"]
    bw, bh = even(W / 4), even(H / 4)
    sigma = round(45 * W / CANVAS[0] / 4, 2)
    return [f"[{seg['vi']}:v]{head},split[f{i}][g{i}]",
            f"[f{i}]scale={g['w']}:{g['h']}:flags=lanczos[fg{i}]",
            f"[g{i}]scale=-2:{bh},crop={bw}:{bh},gblur=sigma={sigma},eq=brightness=-0.10:saturation=0.85,"
            f"scale={W}:{H}[bg{i}]",
            f"[bg{i}][fg{i}]overlay=0:{g['y']},setsar=1,format=yuv420p[v{i}]"]


def filter_graph(segs: list[dict], fps: float, fps_q: str, canvas: tuple[int, int], ass: str, fontsdir: str,
                 skip: float) -> str:
    """The whole -filter_complex: every segment's picture and sound, joined, text burned in.
    segs as for video_chain plus ai (input with the film's sound), contig_prev / contig_next, pre."""
    lines: list[str] = []
    for s in segs:
        lines += video_chain(s, fps_q, canvas, s.get("pre"))
        lines.append(f"[{s['ai']}:a]{audio_chain(s['n'], fps, skip, s['contig_prev'], s['contig_next'])}[a{s['i']}]")
    n = len(segs)
    pairs = "".join(f"[v{s['i']}][a{s['i']}]" for s in segs)
    lines.append(f"{pairs}concat=n={n}:v=1:a=1[cv][ca]")
    lines.append(f"[cv]subtitles=filename={ass}:fontsdir={fontsdir}[ov]")
    return ";\n".join(lines)
