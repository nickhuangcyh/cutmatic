# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "pillow>=10.1", "fonttools>=4.50"]
# ///
"""Vertical Shorts / Reels cut from the finished film, to send viewers to the full video.

    uv run scripts/shorts.py plan [--scene S03,S04] [--min-highlight 0.6]
                                        material for choosing moments, in film time
    uv run scripts/shorts.py check [S1 …]   check .edit/shorts/shorts.json; prints each Short's
                                        segments with Short and film times
    uv run scripts/shorts.py where S1 0:12.5   which segment / film moment is at 0:12.5 of S1
    uv run scripts/shorts.py render S1 [S2 …] [--variant ig|all|only] [--force]
                                        build S1.mp4 (and S1-ig.mp4), measure length and loudness
    uv run scripts/shorts.py review S1 [--variant ig]
                                        contact sheets: every segment's first / middle / last frame,
                                        every text on screen
    uv run scripts/shorts.py cover S1 --at 39 [--at 47 …]
                                        one time: the cover; several: candidates to choose from
    uv run scripts/shorts.py full https://youtu.be/…   the full video every Short points to
    uv run scripts/shorts.py sheet      .edit/shorts/upload.md: what to paste and click per Short

All take `--root DIR` (the footage folder; default: here). The film is `.edit/render/final.mp4`
(its sound is the finished mix). Files go to `.edit/shorts/`.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
import shortskit as K  # noqa: E402
from editkit import avoid, digest, ffmpeg, fonts, probe, timemap  # noqa: E402
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace  # noqa: E402

BUILDER = 1                       # part of the render key: bump when the picture or text changes
HDR_TO_709 = ("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,"
              "zscale=t=bt709:m=bt709:r=tv")   # as video-ingest tone-maps its proxies
HEAVY_FONTS = ["SourceHanSansTC-Heavy.otf", "SourceHanSansTW-Heavy.otf", "NotoSansTC-Black.ttf",
               "NotoSansTC-Black.otf", "NotoSansCJKtc-Black.otf", "NotoSansCJK-Black.ttc",
               "SourceHanSans-Heavy.ttc", "SourceHanSansTC-Bold.otf", "NotoSansTC-Bold.ttf",
               "NotoSansCJK-Bold.ttc"]
FONT_DIRS = ["~/Library/Fonts", "/Library/Fonts", "~/.local/share/fonts", "~/.fonts", "/usr/share/fonts",
             "/usr/local/share/fonts", "C:/Windows/Fonts"]


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def sdir(ws: Workspace) -> Path:
    return ws.edit / "shorts"


def spec_path(ws: Workspace) -> Path:
    return sdir(ws) / "shorts.json"


def load_spec(ws: Workspace) -> dict:
    p = spec_path(ws)
    if not p.exists():
        raise SystemExit(f"no {p.relative_to(ws.root)} yet — write the plan first (references/shorts-format.md)")
    return read_json(p, "shorts")


def save_spec(ws: Workspace, spec: dict) -> None:
    write_json(spec_path(ws), spec, "shorts")


# ------------------------------------------------------------------ the film

class Film:
    """The final render and everything about the cut a Short needs."""

    def __init__(self, ws: Workspace, source: str | None = None):
        self.ws = ws
        if not ws.timeline.exists():
            raise SystemExit("no .edit/timeline.json — Shorts are cut from a finished film")
        self.tl = timemap.normalize(copy.deepcopy(read_json(ws.timeline)))
        self.revision = self.tl.get("revision")
        side = ws.render_dir / "final.json"
        self.render = json.loads(side.read_text(encoding="utf-8")) if side.exists() else {}
        rel = source or self.render.get("file") or ".edit/render/final.mp4"
        self.path = (ws.root / rel).resolve()
        self.rel = os.path.relpath(self.path, ws.root)
        if not self.path.exists():
            raise SystemExit(f"no final render at {rel} — render the final first (video-render --final) "
                             "and check it (video-qc); Shorts take their picture and sound from it")
        info = probe.ffprobe(str(self.path))
        v = probe.first_stream(info, "video") or {}
        self.w, self.h = int(v.get("width", 0)), int(v.get("height", 0))
        self.fps_q = v.get("r_frame_rate") or v.get("avg_frame_rate") or "30/1"
        self.fps = float(Fraction(self.fps_q))
        self.dur = float(info.get("format", {}).get("duration") or 0)
        self.render_revision = self.render.get("timeline_revision")

    def stale(self) -> str | None:
        if self.render and self.render_revision != self.revision:
            return (f"the final render is of timeline revision {self.render_revision}, the timeline is at "
                    f"{self.revision} — render the final again before cutting Shorts")
        return None

    def qc_note(self) -> str | None:
        p = self.ws.qc_dir / "final.json"
        if not p.exists():
            return "the final render has no video-qc report — check it (video-qc) before cutting Shorts from it"
        r = json.loads(p.read_text(encoding="utf-8"))
        if r.get("timeline_revision") != self.revision:
            return "the video-qc report is of an older revision — check the final again"
        if not r.get("passed"):
            return "the final render did not pass video-qc — fix that first, or the Shorts carry the same faults"
        return None

    # what's in the cut, in film seconds
    def transitions(self) -> list[tuple[float, float, str]]:
        out = []
        for c in self.tl.get("clips", []):
            tr = c.get("transition_in") or {}
            if c.get("track", "main") == "main" and tr.get("type", "cut") != "cut" and tr.get("duration"):
                out.append((c["at"], c["at"] + tr["duration"], tr["type"]))
        return out

    def cards(self) -> list[tuple[float, float, str]]:
        return [(o["at"], o["at"] + o["duration"], (o.get("params") or {}).get("title") or o.get("id") or "card")
                for o in self.tl.get("overlays") or []]

    def cuts(self) -> list[float]:
        return timemap.cut_points(self.tl)

    def captions(self) -> list[tuple[float, float, str]]:
        cues = self.ws.captions_dir / "cues.json"
        if cues.exists():
            d = json.loads(cues.read_text(encoding="utf-8"))
            if d.get("timeline_revision") in (None, self.revision):
                return [(c["start"], c["end"], c["text"]) for c in d.get("cues", [])]
            print("warn  captions/cues.json is of an older cut — using captions.srt", file=sys.stderr)
        srt = self.ws.captions_dir / "captions.srt"
        return parse_srt(srt.read_text(encoding="utf-8")) if srt.exists() else []

    def scenes(self) -> list[tuple[str, str, float, float]]:
        spans = timemap.scene_spans(self.tl)
        titles = {s["id"]: s.get("title", "") for s in self.tl.get("scenes", [])}
        return sorted(((sid, titles.get(sid, ""), a, b) for sid, (a, b) in spans.items()), key=lambda x: x[2])


def filmed_between(ws: Workspace, tl: dict, scene: str) -> str:
    """"14:18–14:32": when a scene's own footage was filmed, on the camera's clock. A label like 「4 小時前」
    has to come from these times, not from the order of the film."""
    if not ws.media_index.exists():
        return ""
    media = {m["id"]: m for m in read_json(ws.media_index).get("media", [])}
    ts = []
    for c in tl.get("clips", []):
        m = media.get(c.get("media"))
        if c.get("scene") != scene or not m or m.get("creation_time_source") == "mtime" \
                or Path(m.get("path", "")).parts[:1] == ("voiceover",):
            continue
        try:
            t = datetime.fromisoformat(m.get("creation_time") or "")
        except ValueError:
            continue
        ts.append((t.astimezone() if t.tzinfo else t).replace(tzinfo=None))
    if not ts:
        return ""
    a, b = min(ts), max(ts)
    day = "%m-%d %H:%M" if a.date() != b.date() else "%H:%M"
    return f"{a:{day}}–{b:{day}}" if f"{a:{day}}" != f"{b:{day}}" else f"{a:{day}}"


def parse_srt(text: str) -> list[tuple[float, float, str]]:
    def ts(s: str) -> float:
        h, mi, rest = s.replace(",", ".").split(":")
        return int(h) * 3600 + int(mi) * 60 + float(rest)

    out = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = block.strip().splitlines()
        i = next((k for k, x in enumerate(lines) if "-->" in x), None)
        if i is None:
            continue
        m = re.match(r"\s*(\S+)\s*-->\s*(\S+)", lines[i])
        out.append((ts(m[1]), ts(m[2]), " ".join(lines[i + 1:]).strip()))
    return out


# ------------------------------------------------------------------ font

def find_font(spec: dict) -> Path | None:
    """style.font (a file or a name), $EDITKIT_FONT, a heavy CJK font, any CJK font."""
    want = ((spec.get("style") or {}).get("font") or "").strip()
    if want:
        p = Path(want).expanduser()
        if p.is_file():
            return p
        key = want.lower().replace(" ", "")
        for d in FONT_DIRS:
            base = Path(d).expanduser()
            if base.is_dir():
                for f in base.rglob("*"):
                    if f.suffix.lower() in (".otf", ".ttf", ".ttc") and key in f.stem.lower().replace("-", ""):
                        return f
        print(f"warn  font '{want}' not found — using another CJK font", file=sys.stderr)
    env = os.environ.get("EDITKIT_FONT")
    if env and Path(env).is_file():
        return Path(env)
    for name in HEAVY_FONTS:
        for d in FONT_DIRS:
            if (Path(d).expanduser() / name).is_file():
                return Path(d).expanduser() / name
    f = fonts.cjk_font()
    return Path(f) if f else None


class Font:
    def __init__(self, path: Path | None):
        self.path = path
        self.name, self.cmap, self.heavy = "Sans", None, False
        self._pil: dict = {}
        if path is None:
            return
        try:
            from fontTools.ttLib import TTCollection, TTFont
            tt = TTCollection(str(path)).fonts[0] if path.suffix.lower() == ".ttc" else TTFont(str(path), lazy=True)
            names = tt["name"]
            self.name = str(names.getDebugName(4) or names.getDebugName(1) or path.stem)
            self.cmap = set(tt.getBestCmap() or {})
        except Exception as e:  # noqa: BLE001 - no fontTools or an odd font: no glyph check
            print(f"warn  could not read {path.name} ({e}) — glyphs are not checked", file=sys.stderr)
            self.name = path.stem
        self.heavy = bool(re.search(r"heavy|black|bold", f"{self.name} {path.stem}", re.I))

    def measure(self, text: str, style: str) -> int | None:
        if self.path is None:
            return None
        try:
            from PIL import ImageFont
        except ImportError:
            return None
        size = K.STYLES[style][0]
        if size not in self._pil:
            self._pil[size] = ImageFont.truetype(str(self.path), size)
        return round(self._pil[size].getlength(text))


# ------------------------------------------------------------------ checks

def vsrc_info(ws: Workspace, name: str) -> dict | None:
    """A raw clip for `vsrc`: a media id of .edit/media/index.json or a path from the footage folder."""
    m = None
    if ws.media_index.exists():
        for x in read_json(ws.media_index).get("media", []):
            if name in (x.get("id"), x.get("path"), Path(x.get("path", "")).name):
                m = x
                break
    p = (ws.root / m["path"]) if m else (ws.root / name)
    if not p.is_file():
        return None
    info = probe.ffprobe(str(p))
    v = probe.first_stream(info, "video") or {}
    guess = ((m or {}).get("color") or {}).get("guess", "rec709")
    note, pre = None, []
    if guess in ("hlg", "pq"):
        if ffmpeg.missing_filters(["zscale", "tonemap"]):
            note = f"{p.name} is HDR and this ffmpeg has no zscale — the picture will look washed out"
        else:
            pre = [HDR_TO_709]
    elif guess in ("dlogm", "log_other"):
        note = f"{p.name} is log footage — ungraded and flat next to the film; grade it or use the film's shot"
    return {"path": p, "dur": float(info.get("format", {}).get("duration") or 0), "w": int(v.get("width", 0)),
            "h": int(v.get("height", 0)), "note": note, "pre": pre}


def context(ws: Workspace, film: Film, font: Font) -> dict:
    terms = avoid.load(ws.root)
    gl = ws.localize_dir / "glossary.json"
    names = read_json(gl).get("terms") or {} if gl.exists() else {}
    return {"names": names, "fps": film.fps, "src_dur": film.dur, "transitions": film.transitions(), "cards": film.cards(),
            "cuts": film.cuts(), "film_caps": film.captions(), "measure": font.measure, "cmap": font.cmap,
            "avoid": (lambda texts: avoid.describe(avoid.find(texts, terms))) if terms else None,
            "vsrc": lambda n: vsrc_info(ws, n)}


def pick(spec: dict, ids: list[str]) -> list[dict]:
    if not ids:
        return spec["shorts"]
    by = {s["id"]: s for s in spec["shorts"]}
    miss = [i for i in ids if i not in by]
    if miss:
        raise SystemExit(f"no {', '.join(miss)} in shorts.json (has {', '.join(by) or 'none'})")
    return [by[i] for i in ids]


def spec_errors(spec: dict, film: Film) -> tuple[list[str], list[str]]:
    E, W = [], []
    if (why := film.stale()):
        E.append(why)
    if spec.get("revision") is not None and spec["revision"] != film.revision:
        E.append(f"shorts.json was planned on timeline revision {spec['revision']}, the cut is now {film.revision} — "
                 "film times may point at other moments now; run plan again, move the segments, then set revision")
    if (note := film.qc_note()):
        W.append(note)
    return E, W


def show_short(sh: dict, film: Film) -> None:
    try:
        snapped = K.snap(sh.get("segs", []), film.fps)
    except ValueError as e:
        print(f"  {e}")
        return
    total = K.total_frames(snapped) / film.fps
    title = " / ".join(K.plain(x) for x in sh.get("title_lines", []))
    print(f"\n{sh['id']}  {total:.1f} s  {len(snapped)} segments   「{title}」  end「{sh.get('end', '')}」")
    if sh.get("hook"):
        print(f"  hook: {sh['hook']}")
    for s, seg in zip(snapped, sh["segs"]):
        t0 = s["at"] / film.fps
        extra = [seg.get("box", K.DEFAULT_BOX)]
        if seg.get("label"):
            extra.append(f"label「{seg['label']}」")
        if seg.get("vsrc"):
            extra.append(f"picture from {seg['vsrc']} @ {seg.get('vin', 0)}")
        if seg.get("why"):
            extra.append(seg["why"])
        print(f"  {s['i'] + 1:>2}  Short {K.fmt(t0):>7}–{K.fmt(t0 + s['n'] / film.fps):<7}  film {K.fmt(s['a'])}–"
              f"{K.fmt(s['b'])} ({s['a']:.2f}–{s['b']:.2f})  {' · '.join(extra)}")


def cmd_check(ws: Workspace, a) -> int:
    spec = load_spec(ws)
    film = Film(ws, spec.get("source"))
    font = Font(find_font(spec))
    E, W = spec_errors(spec, film)
    ctx = context(ws, film, font)
    for sh in pick(spec, a.ids):
        e, w = K.check_short(sh, ctx)
        E += e
        W += w
        show_short(sh, film)
    print(f"\nfont: {font.name} ({font.path or 'none found'})")
    for w in W:
        print(f"WARN   {w}")
    for e in E:
        print(f"ERROR  {e}")
    print(f"\n{len(E)} errors, {len(W)} warnings")
    return 1 if E else 0


def cmd_where(ws: Workspace, a) -> int:
    spec = load_spec(ws)
    film = Film(ws, spec.get("source"))
    sh = pick(spec, [a.id])[0]
    snapped = K.snap(sh["segs"], film.fps)
    t = K.parse_time(a.at)
    hit = K.where(snapped, t, film.fps)
    if hit is None:
        print(f"{a.id} is {K.total_frames(snapped) / film.fps:.2f} s long — {t:.2f} s is outside it")
        return 1
    i, src = hit
    seg, s = sh["segs"][i], snapped[i]
    print(f"{a.id} {K.fmt(t)} = segment {i + 1} (Short {K.fmt(s['at'] / film.fps)}–"
          f"{K.fmt((s['at'] + s['n']) / film.fps)}), film {K.fmt(src)} ({src:.2f} s), "
          f"box {seg.get('box', K.DEFAULT_BOX)}" + (f", picture from {seg['vsrc']}" if seg.get("vsrc") else ""))
    return 0


# ------------------------------------------------------------------ plan

def cmd_plan(ws: Workspace, a) -> int:
    film = Film(ws)
    out: list[str] = []
    say = out.append
    say(f"# Material for Shorts — {film.rel}")
    say(f"{film.w}×{film.h}, {film.fps:.3f} fps, {K.fmt(film.dur)} ({film.dur:.1f} s), "
        f"timeline revision {film.revision}")
    for note in filter(None, [film.stale(), film.qc_note()]):
        say(f"!! {note}")
    say("Times are film seconds: use them as a / b in shorts.json. Never start or end inside ⨯ (a transition) "
        "or ▭ (a place card); end on a | cut or at the end of a word.")
    chapters = {}
    if ws.metadata.exists():
        for c in json.loads(ws.metadata.read_text(encoding="utf-8")).get("chapters") or []:
            chapters[c.get("scene")] = c.get("title")
    want = {x.strip() for x in (a.scene or "").split(",") if x.strip()}
    rows: list[tuple[float, int, str]] = []
    for t0, t1, what in film.transitions():
        rows.append((t0, 1, f"⨯ {what} {K.fmt(t0)}–{K.fmt(t1)} ({t0:.2f}–{t1:.2f}) — avoid"))
    for t0, t1, what in film.cards():
        rows.append((t0, 1, f"▭ card「{what}」 {K.fmt(t0)}–{K.fmt(t1)} ({t0:.2f}–{t1:.2f}) — avoid"))
    for m in film.tl.get("music") or []:
        rows.append((m["at"], 2, f"♪ music {m.get('block') or ''} starts at {K.fmt(m['at'])} ({m['at']:.2f})"))
    for m in film.tl.get("markers") or []:
        if m.get("chapter") or m.get("note"):
            rows.append((m["at"], 2, f"◆ {m.get('chapter') or m.get('note')}"))
    try:
        shots = digest.clip_shots(ws, film.tl)
    except Exception:  # noqa: BLE001 - no analysis: the captions alone are enough to plan from
        shots = []
    for x in shots:
        if x["highlight"] >= a.min_highlight:
            face = (f" · {x['faces']} face" + ("s" if x["faces"] > 1 else "")) if x["faces"] else ""
            rows.append((x["at"], 3, f"★ {x['highlight']:.2f} {x['shot_type'] or ''}{face} {K.fmt(x['at'])}–"
                                      f"{K.fmt(x['end'])} ({x['at']:.2f}–{x['end']:.2f}) {x['summary']}"))
    for s, e, text in film.captions():
        rows.append((s, 4, f"  {K.fmt(s):>7} ({s:.2f}–{e:.2f}) {text}"))
    for c in film.cuts():
        rows.append((c, 0, f"| cut {c:.2f}"))
    rows.sort()
    for sid, title, s0, s1 in film.scenes():
        if want and sid not in want:
            continue
        say("")
        say(f"## {sid} {title} — {K.fmt(s0)}–{K.fmt(s1)} ({s0:.2f}–{s1:.2f})"
            + (f" · chapter「{chapters[sid]}」" if sid in chapters else "")
            + (f" · filmed {clock}" if (clock := filmed_between(ws, film.tl, sid)) else ""))
        for t, _k, line in rows:
            if s0 - 1e-6 <= t < s1 - 1e-6:
                say(line)
    text = "\n".join(out) + "\n"
    p = sdir(ws) / "material.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    print(text)
    print(f"(also written to {p.relative_to(ws.root)})")
    return 0


# ------------------------------------------------------------------ render

def render_key(sh: dict, end: str, film: Film, font: Font, scale: float, caps: list, accent_colour: str) -> str:
    keep = {k: sh.get(k) for k in ("segs", "title_lines")}
    used = [c for seg in sh.get("segs", []) for c in K.segment_caps(seg, caps)]
    st = film.path.stat()
    blob = json.dumps([BUILDER, keep, end, film.rel, st.st_size, int(st.st_mtime), str(font.path), scale, used,
                       accent_colour], sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha1(blob.encode()).hexdigest()[:16]


def loudness(path: Path) -> tuple[float | None, float | None]:
    r = subprocess.run([ffmpeg.require("ffmpeg"), "-hide_banner", "-nostdin", "-i", str(path), "-af",
                        "loudnorm=print_format=json", "-f", "null", "-"], capture_output=True, text=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr)
    if not m:
        return None, None
    d = json.loads(m[0])
    try:
        return float(d["input_i"]), float(d["input_tp"])
    except (KeyError, ValueError):
        return None, None


def link_font(ws: Workspace, font: Font) -> str:
    """The font in .edit/shorts/.fonts, so ffmpeg's fontsdir needs no path escaping."""
    d = sdir(ws) / ".fonts"
    d.mkdir(parents=True, exist_ok=True)
    for f in d.iterdir():
        if font.path is None or f.name != font.path.name:
            f.unlink()
    if font.path is not None and not (d / font.path.name).exists():
        try:
            (d / font.path.name).symlink_to(font.path)
        except OSError:
            shutil.copy2(font.path, d / font.path.name)
    return ".fonts"


def variant_end(sh: dict, variant: str | None) -> str:
    if not variant:
        return sh.get("end", "")
    v = (sh.get("variants") or {}).get(variant, {})
    return v.get("end") or (K.IG_END if variant == "ig" else sh.get("end", ""))


def build(ws: Workspace, spec: dict, film: Film, font: Font, sh: dict, variant: str | None, scale: float,
          caps: list, force: bool) -> dict | None:
    end = variant_end(sh, variant)
    name = f"{sh['id']}-{variant}" if variant else sh["id"]
    out = sdir(ws) / f"{name}.mp4"
    accent_colour = K.hex_to_ass((spec.get("style") or {}).get("accent") or "#FFC800")
    key = render_key(sh, end, film, font, scale, caps, accent_colour)
    holder = (sh.get("variants") or {}).get(variant, {}) if variant else sh
    if out.exists() and (holder.get("rendered") or {}).get("key") == key and not force:
        print(f"{name}.mp4  unchanged — skipped ({holder.get('duration', '?')} s)")
        return None
    snapped = K.snap(sh["segs"], film.fps)
    canvas = (K.even(K.CANVAS[0] * scale), K.even(K.CANVAS[1] * scale))
    evs = K.events(sh, snapped, caps, film.fps, end_text=end, accent_colour=accent_colour)
    total = K.total_frames(snapped)
    ass = K.ass_document(evs, film.fps, font.name, accent_colour, bold=not font.heavy, total=total)
    (sdir(ws) / f"{name}.ass").write_text(ass, encoding="utf-8")
    fontsdir = link_font(ws, font)
    ins: list[str] = []
    segs = []
    for s, seg in zip(snapped, sh["segs"]):
        d = (s["n"] + 2) / film.fps
        ai = len(ins) // 6
        # half a frame early: the first frame kept is exactly frame fa; the sound skips that half frame
        ins += ["-ss", f"{max((s['fa'] - 0.5) / film.fps, 0):.6f}", "-t", f"{d:.6f}", "-i", str(film.path)]
        vi, w, h, pre = ai, film.w, film.h, []
        if seg.get("vsrc"):
            info = vsrc_info(ws, seg["vsrc"])
            vi, w, h, pre = len(ins) // 6, info["w"], info["h"], info["pre"]
            ins += ["-ss", f"{float(seg.get('vin', 0)):.6f}", "-t", f"{d + 0.5:.6f}", "-i", str(info["path"])]
        segs.append({**s, "ai": ai, "vi": vi, "src_w": w, "src_h": h, "pre": pre,
                     "box": seg.get("box", K.DEFAULT_BOX), "kf": seg.get("cx") or [[s["a"], 0.5]]})
    skip = 0.5 / film.fps if snapped[0]["fa"] > 0 else 0.0
    graph = K.filter_graph(segs, film.fps, film.fps_q, canvas, f"{name}.ass", fontsdir, skip)
    fast = scale < 1
    cmd = [ffmpeg.require("ffmpeg"), "-hide_banner", "-nostdin", "-y", "-loglevel", "error", *ins,
           "-filter_complex", graph, "-map", "[ov]", "-map", "[ca]",
           "-c:v", "libx264", "-preset", "veryfast" if fast else "slow", "-crf", "23" if fast else "18",
           "-pix_fmt", "yuv420p", "-profile:v", "high", "-colorspace", "bt709", "-color_primaries", "bt709",
           "-color_trc", "bt709", "-r", film.fps_q, "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
           "-movflags", "+faststart", f"{name}.mp4"]
    print(f"{name}.mp4  rendering {total / film.fps:.1f} s, {len(segs)} segments …", flush=True)
    r = subprocess.run(cmd, cwd=sdir(ws), capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"ffmpeg failed for {name}:\n{r.stderr[-2000:]}")
    dur = float(probe.ffprobe(str(out)).get("format", {}).get("duration") or 0)
    lufs, tp = loudness(out)
    rec = {"key": key, "at": now(), "revision": film.revision, "frames": total,
           "lufs": lufs, "true_peak": tp, "width": canvas[0], "height": canvas[1]}
    planned = sh.get("planned_duration")
    print(f"{name}.mp4  {dur:.2f} s ({total} frames)" + (f", planned {planned:g} s" if planned else "")
          + (f", {lufs:.1f} LUFS, true peak {tp:.1f} dBTP" if lufs is not None else ""))
    if planned and abs(dur - planned) > 2:
        print(f"note  {name} is {dur - planned:+.1f} s off the {planned:g} s you told the user — tell them the real "
              "length")
    if lufs is not None and (lufs < -17 or lufs > -12):
        print(f"warn  {name}: {lufs:.1f} LUFS — the film's mix should give about -14; check the final's loudness")
    return {"file": f"{name}.mp4", "duration": round(dur, 2), "rendered": rec}


def cmd_render(ws: Workspace, a) -> int:
    spec = load_spec(ws)
    film = Film(ws, spec.get("source"))
    font = Font(find_font(spec))
    if font.path is None:
        raise SystemExit("no CJK font found — install Noto Sans TC (Black) or Source Han Sans TC (Heavy), "
                         "or set style.font in shorts.json")
    missing = ffmpeg.missing_filters(["subtitles", "gblur", "loudnorm"])
    if missing:
        raise SystemExit(f"this ffmpeg has no {', '.join(missing)} — {ffmpeg.INSTALL_HINT.get(sys.platform, '')}")
    E, W = spec_errors(spec, film)
    ctx = context(ws, film, font)
    shorts = pick(spec, a.ids)
    for sh in shorts:
        e, w = K.check_short(sh, ctx, variants=[a.variant] if a.variant not in (None, "all", "only") else None)
        E += e
        W += w
    for w in W:
        print(f"WARN   {w}")
    if E:
        for e in E:
            print(f"ERROR  {e}")
        print("\nnothing rendered — fix the errors (shorts.py check)")
        return 1
    caps = ctx["film_caps"]
    spec.setdefault("source", film.rel)
    spec["revision"] = film.revision
    for sh in shorts:
        names: list[str | None] = [] if a.variant == "only" else [None]
        if a.variant in ("all", "only"):
            names += list(sh.get("variants") or {"ig": {}})
        elif a.variant:
            names.append(a.variant)
        for vname in names:
            res = build(ws, spec, film, font, sh, vname, a.scale, caps, a.force)
            if res is None:
                continue
            if vname:
                v = sh.setdefault("variants", {}).setdefault(vname, {})
                v.setdefault("end", variant_end(sh, vname))
                v.update(res)
            else:
                sh.update(res)
            save_spec(ws, spec)
    print("\nnext: shorts.py review <id> — look at the sheets before showing the user")
    return 0


# ------------------------------------------------------------------ review / cover

def frames_at(video: Path, numbers: list[int], width: int) -> dict:
    """The given frame numbers of a video (PIL images), in one decoding pass."""
    from PIL import Image
    want = sorted({max(n, 0) for n in numbers})
    expr = "+".join(f"eq(n\\,{n})" for n in want)
    got = {}
    with tempfile.TemporaryDirectory() as td:
        ffmpeg.run(["-i", str(video), "-vf", f"select='{expr}',scale={width}:-2", "-fps_mode", "passthrough",
                    str(Path(td) / "%04d.png")])
        for n, f in zip(want, sorted(Path(td).glob("*.png"))):
            with Image.open(f) as im:
                got[n] = im.convert("RGB")
    return {n: got.get(max(n, 0)) for n in numbers}


def contact_sheet(tiles: list[tuple], cols: int, out: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont
    tiles = [(im, label) for im, label in tiles if im is not None]
    if not tiles:
        return
    tw, th = tiles[0][0].size
    pad, lab = 8, 46
    rows = (len(tiles) + cols - 1) // cols
    img = Image.new("RGB", (cols * (tw + pad) + pad, rows * (th + lab + pad) + pad), (24, 24, 24))
    fp = fonts.any_font()
    font = ImageFont.truetype(fp, 15) if fp else ImageFont.load_default()
    d = ImageDraw.Draw(img)
    for k, (im, label) in enumerate(tiles):
        x, y = pad + (k % cols) * (tw + pad), pad + (k // cols) * (th + lab + pad)
        img.paste(im, (x, y))
        for j, line in enumerate(label.split("\n")[:2]):
            d.text((x, y + th + 4 + j * 19), line, fill=(235, 235, 235), font=font)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "JPEG", quality=85)


def cmd_review(ws: Workspace, a) -> int:
    spec = load_spec(ws)
    film = Film(ws, spec.get("source"))
    sh = pick(spec, [a.id])[0]
    name = f"{a.id}-{a.variant}" if a.variant else a.id
    video = sdir(ws) / f"{name}.mp4"
    if not video.exists():
        raise SystemExit(f"{video.relative_to(ws.root)} is not rendered yet — shorts.py render {a.id}")
    fps = film.fps
    snapped = K.snap(sh["segs"], fps)
    evs = K.events(sh, snapped, film.captions(), fps, end_text=variant_end(sh, a.variant))
    texts = [e for e in evs if e["style"] != "Title"]
    want: list[int] = []
    for s in snapped:
        want += [s["at"], s["at"] + s["n"] // 2, s["at"] + s["n"] - 1]
    text_frames = [min(e["f0"] + 3, e["f1"] - 1) for e in texts]
    got = frames_at(video, want + text_frames, 216)
    tiles = []
    for s, seg in zip(snapped, sh["segs"]):
        for which, f in (("first", s["at"]), ("mid", s["at"] + s["n"] // 2), ("last", s["at"] + s["n"] - 1)):
            src = s["a"] + (f - s["at"]) / fps
            tiles.append((got[f], f"#{s['i'] + 1} {which} {K.fmt(f / fps)}\nfilm {K.fmt(src)} "
                                  f"{seg.get('box', K.DEFAULT_BOX)}"))
    seg_sheet = sdir(ws) / "review" / f"{name}-segments.jpg"
    contact_sheet(tiles, 6, seg_sheet)
    ttiles = []
    for e, f in zip(texts, text_frames):
        raw = re.sub(r"\{[^}]*\}", "", e["text"]).replace("\\N", " ")
        ttiles.append((got[f], f"{K.fmt(e['f0'] / fps)} {e['style']}\n{raw[:16]}"))
    text_sheet = sdir(ws) / "review" / f"{name}-text.jpg"
    contact_sheet(ttiles, 6, text_sheet)
    print(f"{seg_sheet.relative_to(ws.root)}  first / middle / last frame of every segment, two segments a row: "
          "a first or last tile from another shot is a flash")
    print(f"{text_sheet.relative_to(ws.root)}  every text a few frames after it appears")
    print("\nShort timeline:")
    for e in evs:
        raw = re.sub(r"\{[^}]*\}", "", e["text"]).replace("\\N", " / ")
        print(f"  {K.fmt(e['f0'] / fps):>7}–{K.fmt(e['f1'] / fps):<7} {e['style']:<5} {raw}")
    print(f"\nLook at both sheets before showing the user. Notes come back in Short time: shorts.py where {a.id} <t>.")
    return 0


def cmd_cover(ws: Workspace, a) -> int:
    spec = load_spec(ws)
    film = Film(ws, spec.get("source"))
    sh = pick(spec, [a.id])[0]
    video = sdir(ws) / sh.get("file", f"{a.id}.mp4")
    if not video.exists():
        raise SystemExit(f"{a.id} is not rendered yet — shorts.py render {a.id}")
    times = [K.parse_time(t) for t in a.at]
    total = K.total_frames(K.snap(sh["segs"], film.fps))
    nums = [min(max(round(t * film.fps), 0), total - 1) for t in times]
    got = frames_at(video, nums, 1080)
    cdir = sdir(ws) / "covers"
    cdir.mkdir(parents=True, exist_ok=True)
    if len(times) == 1:
        f = cdir / f"{a.id}-cover.jpg"
        got[nums[0]].save(f, "JPEG", quality=92)
        sh["cover"] = {"t": round(times[0], 2), "file": f"covers/{f.name}"}
        save_spec(ws, spec)
        print(f"{f.relative_to(ws.root)}  cover of {a.id} at {K.fmt(times[0])}. YouTube's API can't set a Short's "
              "cover: the user picks this frame in the YouTube app; on Instagram they can upload the jpg.")
        return 0
    tiles = []
    for t, n in zip(times, nums):
        f = cdir / f"{a.id}-{t:g}.jpg"
        got[n].save(f, "JPEG", quality=92)
        tiles.append((got[n].resize((270, round(270 * got[n].height / got[n].width))), K.fmt(t)))
    out = cdir / f"{a.id}-candidates.jpg"
    contact_sheet(tiles, len(tiles), out)
    print(f"{out.relative_to(ws.root)}  {len(times)} cover candidates — look, then shorts.py cover {a.id} --at <t>")
    return 0


# ------------------------------------------------------------------ the full video, the upload sheet

def youtube_id(link: str) -> str | None:
    """The video id of a YouTube link (youtu.be/…, watch?v=…, /shorts/…, /live/…) or a bare id."""
    link = link.strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", link):
        return link
    m = re.search(r"(?:youtu\.be/|[?&]v=|/shorts/|/live/|/embed/)([A-Za-z0-9_-]{11})", link)
    return m[1] if m else None


def cmd_full(ws: Workspace, a) -> int:
    spec = load_spec(ws)
    vid = youtube_id(a.link)
    if not vid:
        raise SystemExit(f"'{a.link}' is not a YouTube video link")
    spec["full_video"] = {**(spec.get("full_video") or {}), "youtube_id": vid, "url": f"https://youtu.be/{vid}"}
    save_spec(ws, spec)
    print(f"full video: https://youtu.be/{vid} — every Short's related video (set by hand in the YouTube app)")
    return 0


def cmd_sheet(ws: Workspace, a) -> int:
    spec = load_spec(ws)
    d = spec.get("defaults") or {}
    full = spec.get("full_video") or {}
    link = full.get("url") or (f"https://youtu.be/{full['youtube_id']}" if full.get("youtube_id") else "（完整版連結）")
    L = ["# Shorts 上傳資料", "", "每支都一樣：", "- 觀眾：不是為兒童打造",
         f"- 類別：{d.get('category', '19')}；語言：{d.get('language', 'zh-TW')}"
         + (f"；播放清單：{d['playlist']}" if d.get("playlist") else ""),
         f"- **相關影片：完整版**（{link}）— API 不能設，要在 YouTube App 或 Studio 手動選",
         "- 字幕已燒在畫面上，不用另外上傳字幕檔", ""]
    for sh in spec["shorts"]:
        m = sh.get("meta") or {}
        L += ["---", "", f"## {sh['id']} — {sh.get('file', sh['id'] + '.mp4')}（{sh.get('duration', '?')} 秒）", ""]
        if m.get("title"):
            L += ["**標題**", m["title"], ""]
        if m.get("description"):
            L += ["**說明**", m["description"], ""]
        if m.get("tags"):
            L += [f"**標籤**：{', '.join(m['tags'])}", ""]
        if sh.get("cover"):
            L += [f"**封面**：{K.fmt(sh['cover']['t'])}（在 App 裡選這一格）→ {sh['cover'].get('file', '')}", ""]
        if sh.get("pinned_comment"):
            L += ["**置頂留言**", sh["pinned_comment"], ""]
        if sh.get("publish_at"):
            L += [f"**發佈時間**：{sh['publish_at']}", ""]
        for name, v in (sh.get("variants") or {}).items():
            if v.get("file"):
                L += [f"**{name} 版**：{v['file']}（結尾字「{v.get('end', '')}」，用這個原檔，不要從 YouTube 下載）", ""]
    p = sdir(ws) / "upload.md"
    p.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"{p.relative_to(ws.root)} written")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", help="footage folder (default: here)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--scene", help="only these scenes, e.g. S03,S04")
    p.add_argument("--min-highlight", type=float, default=0.6)
    p = sub.add_parser("check")
    p.add_argument("ids", nargs="*")
    p = sub.add_parser("where")
    p.add_argument("id")
    p.add_argument("at")
    p = sub.add_parser("render")
    p.add_argument("ids", nargs="*")
    p.add_argument("--variant", help="also render this variant (ig); all = the Short and every variant; "
                                     "only = just the variants")
    p.add_argument("--scale", type=float, default=1.0, help=argparse.SUPPRESS)   # tests: a small, fast render
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("review")
    p.add_argument("id")
    p.add_argument("--variant")
    p = sub.add_parser("cover")
    p.add_argument("id")
    p.add_argument("--at", action="append", required=True)
    p = sub.add_parser("full")
    p.add_argument("link")
    sub.add_parser("sheet")
    a = ap.parse_args()
    ws = Workspace(a.root)
    return {"plan": cmd_plan, "check": cmd_check, "where": cmd_where, "render": cmd_render, "review": cmd_review,
            "cover": cmd_cover, "full": cmd_full, "sheet": cmd_sheet}[a.cmd](ws, a)


if __name__ == "__main__":
    sys.exit(main())
