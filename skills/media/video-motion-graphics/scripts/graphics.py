# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "pillow>=10.4"]
# ///
"""Render the on-screen cards of .edit/plan/graphics.json and lay them on the timeline.

    uv run scripts/graphics.py check  [--root DIR]            # the cards as they will read, numbers filled
    uv run scripts/graphics.py render [--root DIR]
    uv run scripts/graphics.py asset title-01 --template title --text "能順利登上台北第一高峰嗎？" \
        [--sub "..."] [--duration 3] [--background "#222222"] [--root DIR]
    uv run scripts/graphics.py asset end-01 --template photo --image IMG_4386.jpg \
        [--seconds 7] [--motion push|none] [--root DIR]

Each card is an HTML template (assets/templates/<name>) rendered by HyperFrames to a
ProRes 4444 .mov with alpha at the timeline's size and frame rate:
`.edit/graphics/<card>-<key>.mov`. A card whose text, timing or template didn't change
is not rendered again. `render` writes `timeline.overlays` (the timeline
revision doesn't change) and `.edit/graphics/placement.json`; video-render draws the
cards into the preview and final. Needs the captions lock (gate 3).

`asset` makes a full-frame picture instead (the `title` template: a question or a chapter
title on a dark card), an H.264 .mp4 at the timeline's size and frame rate in
`.edit/assets/title/<id>.mp4`, registered in `.edit/assets/index.json` so the director cuts
it in with an {"asset": "<id>"} item. Same text, same file: running it again does nothing.
The `photo` template does the same with the user's own still (scripts/photo.py): the photo
over a blurred copy of itself, fading in and pushing in slowly, in `.edit/assets/photo/<id>.mp4`.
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
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
import cards as C  # noqa: E402
import photo as P  # noqa: E402
from editkit import assets, avoid, ffmpeg, lock, overlays, probe, timemap  # noqa: E402
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace  # noqa: E402

GENERATOR = "video-motion-graphics"
MIN_BG_LUMA = 0.125         # video-qc's blackdetect calls a picture darker than ~0.10 black
HF_VERSION = "0.10.15"       # HyperFrames CLI, pinned so a card renders the same next year
GRAPHICS_VERSION = 1         # part of a card's cache key; bump when the rendering changes
QUIET = {"HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1", "HYPERFRAMES_NO_UPDATE_CHECK": "1",
         "HYPERFRAMES_NO_AUTO_INSTALL": "1", "HYPERFRAMES_NO_OPTIONAL_INSTALL": "1"}
FALLBACK_FAMILIES = '"Noto Sans TC", "PingFang TC", "Microsoft JhengHei", "Noto Sans CJK TC", sans-serif'
FONT_DIRS = ["~/Library/Fonts", "/Library/Fonts", "~/.local/share/fonts", "~/.fonts", "/usr/share/fonts",
             "/usr/local/share/fonts", "C:/Windows/Fonts", "~/AppData/Local/Microsoft/Windows/Fonts"]
WEIGHTS = [("thin", 100), ("extralight", 200), ("light", 300), ("regular", 400), ("medium", 500),
           ("semibold", 600), ("extrabold", 800), ("bold", 700), ("black", 900)]


# ------------------------------------------------------------------ helpers

def fps_arg(fps: float) -> str:
    """29.97 -> 30000/1001, the frame rate HyperFrames and ffmpeg agree on exactly."""
    for base in (24, 30, 60, 120):
        if abs(fps - base * 1000 / 1001) < 0.01:
            return f"{base * 1000}/1001"
    return f"{fps:g}"


def card_font() -> list[tuple[Path, str]]:
    """Noto Sans TC files to embed: [(path, css weight)]. A variable font covers every weight;
    otherwise the Medium and Bold cuts. Empty: no file found, the system font is used."""
    env = os.environ.get("EDITKIT_CARD_FONT")
    if env and Path(env).is_file():
        return [(Path(env), "100 900")]
    found = []
    for d in FONT_DIRS:
        root = Path(d).expanduser()
        if root.is_dir():
            found += [p for p in root.rglob("NotoSansTC*") if p.suffix.lower() in (".ttf", ".otf")]
    var = [p for p in found if "wght" in p.name or "variable" in p.name.lower() or "-vf" in p.name.lower()]
    if var:
        return [(sorted(var)[0], "100 900")]
    by_weight = {}
    for p in found:
        low = p.stem.lower().replace("-", "").replace("_", "")
        w = next((v for k, v in WEIGHTS if low.endswith(k)), None)
        if w:
            by_weight.setdefault(w, p)
    pick = [(by_weight[w], str(w)) for w in (500, 700) if w in by_weight]
    return pick or ([(by_weight[400], "400")] if 400 in by_weight else [])


def npx() -> str | None:
    return shutil.which("npx")


def card_key(tmpl: dict, card: dict, w: int, h: int, fps: float, font: list) -> str:
    files = sorted(p for p in tmpl["dir"].iterdir() if p.is_file())
    parts = [GRAPHICS_VERSION, HF_VERSION, [(p.name, hashlib.sha1(p.read_bytes()).hexdigest()) for p in files],
             card["title"], card["text_subtitle"], round(card["duration"], 4), w, h, fps_arg(fps),
             [(p.name, p.stat().st_size, wt) for p, wt in font]]
    return hashlib.sha1(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()[:10]


def compose(tmpl: dict, card: dict, w: int, h: int, font: list, work: Path,
            extra: dict | None = None, variables: dict | None = None) -> None:
    """Write the card's HyperFrames project: index.html from the template, the font, variables.
    `extra` adds __NAME__ substitutions; `variables` replaces the title / subtitle ones."""
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    faces, family = [], FALLBACK_FAMILIES
    for i, (p, wt) in enumerate(font):
        name = f"font{i}{p.suffix.lower()}"
        try:
            (work / name).symlink_to(p)
        except OSError:
            shutil.copy2(p, work / name)
        faces.append(f'@font-face {{ font-family: "CardFont"; src: url("{name}"); font-weight: {wt}; }}')
    if faces:
        family = '"CardFont", ' + FALLBACK_FAMILIES
    fade = float(tmpl.get("fade_out", 0.5))
    subs = {"__FONT_FACE__": "\n  ".join(faces), "__FONT_FAMILY__": family, "__W__": str(w), "__H__": str(h),
            "__STAGE_H__": f"{1920 * h / w:.2f}", "__SCALE__": f"{w / 1920:.6f}",
            "__DURATION__": f"{card['duration']:g}", "__FADE__": f"{fade:g}",
            "__OUT_AT__": f"{max(0.0, card['duration'] - fade):g}", **(extra or {})}
    html = (tmpl["dir"] / "index.html").read_text(encoding="utf-8")
    for k, v in subs.items():
        html = html.replace(k, v)
    (work / "index.html").write_text(html, encoding="utf-8")
    if variables is None:
        variables = {"title": card["title"], "subtitle": card["text_subtitle"]}
    (work / "variables.json").write_text(json.dumps(variables, ensure_ascii=False), encoding="utf-8")


def hyperframes(work: Path, fps: float, fmt_: str, tmp: Path, name: str) -> None:
    cmd = [npx(), "--yes", f"hyperframes@{HF_VERSION}", "render", str(work), "--format", fmt_,
           "--fps", fps_arg(fps), "--variables-file", str(work / "variables.json"), "--output", str(tmp)]
    r = subprocess.run(cmd, cwd=work, capture_output=True, text=True, env={**os.environ, **QUIET})
    if r.returncode != 0 or not tmp.exists():
        tail = "\n".join(ln for ln in (r.stdout + r.stderr).splitlines() if "hf-progress" not in ln)[-800:]
        raise RuntimeError(f"HyperFrames could not render {name}:\n{tail}")


def render_card(work: Path, fps: float, out: Path) -> None:
    tmp = out.with_name(out.stem + ".part.mov")
    hyperframes(work, fps, "mov", tmp, out.name)
    v = probe.first_stream(probe.ffprobe(tmp), "video") or {}
    if not str(v.get("pix_fmt", "")).startswith("yuva"):
        raise RuntimeError(f"{out.name}: rendered without an alpha channel ({v.get('pix_fmt')})")
    os.replace(tmp, out)


def fmt(t: float) -> str:
    m, s = divmod(max(t, 0.0), 60)
    return f"{int(m):02d}:{s:04.1f}"


# ------------------------------------------------------------------ commands

def prepare(ws: Workspace) -> tuple[dict, dict, list[dict], list[str], list[str]] | None:
    """Timeline (raw, normalized), resolved cards, errors, warnings — or None (message printed).
    Warnings starting with "hint:" are suggestions, not problems."""
    if not ws.timeline.exists():
        print("No .edit/timeline.json — the cards go on a locked edit (vlog-director).")
        return None
    if not ws.graphics_plan.exists():
        print("No .edit/plan/graphics.json — the director proposes the cards first (vlog-director step 8).")
        return None
    timeline = read_json(ws.timeline, schema="timeline")
    tl = timemap.normalize(copy.deepcopy(timeline))
    plan = read_json(ws.graphics_plan, schema="graphics-plan")
    tmpls = C.templates()
    cards, errors, warnings = C.plan_cards(plan, tl, tmpls)
    g, gpath = None, gpx_file(ws, plan)
    if gpath is not None:
        if gpath.exists():
            g = C.load_track(gpath)
        elif any(C.FIELD.search(c["subtitle"]) for c in cards):
            errors.append(f"GPX not found: {gpath}")
    media = assets.load_media(ws)
    if (drawn := C.drawn_warning(cards, g)):
        warnings.append(drawn)
    route = None
    if g is not None and gpath is not None and any(re.search(r"\{(total_)?km\}", c["subtitle"]) for c in cards):
        route, note = route_for(ws, gpath, g)
        if note:
            warnings.append(note)
    for c in cards:
        values, source, errs, warns = C.numbers(c, tl, media, g, route)
        errors += errs
        warnings += warns
        c["text_subtitle"] = C.fill(c["subtitle"], values)
        c["numbers_from"] = source
        t = tmpls[c["template"]]
        if len(c["text_subtitle"]) > t["subtitle_max"]:
            warnings.append(f"{c['id']}: subtitle '{c['text_subtitle']}' is long (≤ {t['subtitle_max']} characters fits one line)")
    warnings += [f"hint: {h}" for h in C.arrival_lines(cards, spoken(ws, timeline), timemap.scene_spans(tl))]
    errors += avoid_errors(ws, cards)
    return timeline, tl, cards, errors, warnings


def avoid_errors(ws: Workspace, cards: list[dict]) -> list[str]:
    """project.json avoid_terms on the cards and on the title cards already made: never on screen."""
    texts = [(f"{c['id']} title", c["title"]) for c in cards] + [(f"{c['id']} subtitle", c["text_subtitle"]) for c in cards]
    texts += [(f"title card {a['id']}", f"{(a.get('params') or {}).get('text', '')} {(a.get('params') or {}).get('sub', '')}")
              for a in assets.load_assets(ws) if a.get("generator") == GENERATOR]
    return avoid.describe(avoid.find(texts, avoid.load(ws.root)))


def route_for(ws: Workspace, gpath: Path, g: dict) -> tuple[dict | None, str]:
    """video-route-map's distance scale for this GPX, or (None, why not)."""
    plan_p = ws.assets_dir / "route" / "plan.json"
    if not plan_p.exists():
        return None, ""
    plan = json.loads(plan_p.read_text(encoding="utf-8"))
    if plan.get("gpx_sha") != C.gpx_sha(gpath):
        return None, ("the route map was made from another GPX, so {km} is this track's own distance "
                      "and may differ from the map's")
    return C.route_scale(plan, g), ""


def spoken(ws: Workspace, timeline: dict) -> list[dict]:
    """The caption cues (output time, scene, text) when they belong to this cut, else []."""
    p = ws.captions_dir / "cues.json"
    if not p.exists():
        return []
    cues = read_json(p)
    rev = cues.get("timeline_revision")
    if rev is not None and timeline.get("revision") is not None and rev != timeline["revision"]:
        return []
    return cues.get("cues", [])


def gpx_file(ws: Workspace, plan: dict) -> Path | None:
    if plan.get("gpx"):
        p = Path(plan["gpx"]).expanduser()
        return p if p.is_absolute() else ws.root / p
    route = ws.assets_dir / "route" / "plan.json"
    if route.exists():
        g = json.loads(route.read_text(encoding="utf-8")).get("gpx")
        return Path(g).expanduser() if g else None
    return None


def show(cards: list[dict], errors: list[str], warnings: list[str]) -> None:
    for c in cards:
        src = f"   ← {c['numbers_from']}" if c.get("numbers_from") else ""
        sub = f" | {c['text_subtitle']}" if c["text_subtitle"] else ""
        print(f"  {c['id']:<5} {c['scene']:<5} {fmt(c['at'])}  {c['duration']:.1f}s  {c['title']}{sub}{src}")
    for w in warnings:
        print(f"  {w}" if w.startswith("hint: ") else f"  warning: {w}")
    for e in errors:
        print(f"  ERROR: {e}")


def cmd_check(ws: Workspace) -> int:
    got = prepare(ws)
    if got is None:
        return 1
    _, _, cards, errors, warnings = got
    print(f"{len(cards)} cards (output time, on screen, text):")
    show(cards, errors, warnings)
    return 1 if errors else 0


def cmd_render(ws: Workspace) -> int:
    got = prepare(ws)
    if got is None:
        return 1
    timeline, tl, cards, errors, warnings = got
    try:
        lock.require(timeline, "captions", skill="video-motion-graphics")
    except lock.LockError as ex:
        print(f"{ex} The cards go on the locked edit after review gate 3.")
        return 1
    if errors:
        show(cards, errors, warnings)
        print("Nothing rendered: fix the errors in .edit/plan/graphics.json first.")
        return 1
    if cards and npx() is None:
        print("npx (Node.js ≥ 22.19) not found — HyperFrames renders the cards. Run scripts/check_setup.py.")
        return 1
    st = tl["settings"]
    w, h, fps = int(st["width"]), int(st["height"]), float(st["fps"])
    font = card_font()
    if cards and not font:
        warnings.append("Noto Sans TC not found: the cards use the system's Chinese font (check_setup.py says how to install it)")
    tmpls = C.templates()
    ws.graphics_dir.mkdir(parents=True, exist_ok=True)
    work_root = ws.edit / "cache" / "graphics"
    placed, keep = [], set()
    for c in cards:
        key = card_key(tmpls[c["template"]], c, w, h, fps, font)
        out = ws.graphics_dir / f"{c['id']}-{key}.mov"
        keep.add(out.name)
        if not out.exists():
            print(f"rendering {c['id']} ({c['title']}) …", file=sys.stderr)
            compose(tmpls[c["template"]], c, w, h, font, work_root / key)
            try:
                render_card(work_root / key, fps, out)
            except RuntimeError as ex:
                print(str(ex))
                return 1
            shutil.rmtree(work_root / key, ignore_errors=True)
        placed.append({"id": c["id"], "scene": c["scene"], "template": c["template"],
                       "params": {"title": c["title"], "subtitle": c["text_subtitle"]},
                       "at": c["at"], "duration": c["duration"], "file": os.path.relpath(out, ws.root)})
    for old in ws.graphics_dir.glob("*.mov"):
        if old.name not in keep:
            old.unlink()
    timeline["overlays"] = placed
    write_json(ws.timeline, timeline, schema="timeline")
    plan = read_json(ws.graphics_plan, schema="graphics-plan")
    write_json(ws.graphics_dir / "placement.json", {
        "version": 1, "plan_key": overlays.plan_key(plan), "overlays_key": overlays.overlays_key(timeline),
        "made_at": datetime.now(UTC).isoformat(timespec="seconds"), "size": [w, h], "fps": fps,
        "cards": [{"id": c["id"], "numbers_from": c["numbers_from"]} for c in cards]})
    print(f"{len(placed)} cards on the timeline ({w}x{h} @ {fps:g} fps, alpha):")
    show(cards, [], warnings)
    print("Next: video-render --preview draws them in; show the user the preview (gate 4).")
    return 0


def output_settings(ws: Workspace) -> tuple[int, int, float]:
    """The video's size and frame rate: the timeline's, else project.json's output (as video-route-map)."""
    st = {}
    if ws.timeline.exists():
        st = read_json(ws.timeline).get("settings", {})
    elif ws.project.exists():
        st = read_json(ws.project).get("output") or {}
    return int(st.get("width", 1920)), int(st.get("height", 1080)), float(st.get("fps") or 30.0)


def luma(color: str) -> float:
    r, g, b = (int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def title_params(tmpl: dict, text: str, sub: str, duration: float | None, background: str | None
                 ) -> tuple[dict, list[str], list[str]]:
    """A title asset's params from the command line: (params, errors, warnings)."""
    text, sub = (text or "").strip(), (sub or "").strip()
    bg = (background or tmpl["background"]).strip()
    dur = float(duration or tmpl["duration"])
    errors, warnings = [], []
    if not text:
        errors.append("no --text")
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", bg):
        errors.append(f"--background {bg}: give a colour as #RRGGBB")
    elif luma(bg) < MIN_BG_LUMA:
        errors.append(f"--background {bg} is too dark: video-qc reads it as a black picture "
                      f"(use {tmpl['background']} or lighter)")
    if not (tmpl["min_duration"] <= dur <= tmpl["max_duration"]):
        errors.append(f"--duration {dur:g}: {tmpl['min_duration']:g}–{tmpl['max_duration']:g} s")
    if len(text) > tmpl["title_max"]:
        warnings.append(f"'{text}' is long (≤ {tmpl['title_max']} characters reads at a glance; it shrinks to fit)")
    if len(sub) > tmpl["subtitle_max"]:
        warnings.append(f"--sub '{sub}' is long (≤ {tmpl['subtitle_max']} characters)")
    return {"text": text, "sub": sub, "seconds": dur, "background": bg.lower()}, errors, warnings


def text_size(text: str, width: float = 1600, largest: float = 120, smallest: float = 48) -> float:
    """Font size (px on the 1920 stage) that fits the text on one line: CJK ~1 em, Latin ~0.6 em."""
    ems = sum(1.0 if ord(ch) > 0x2E80 else 0.6 for ch in text) or 1
    return round(max(smallest, min(largest, width / ems)), 1)


def own_assets(ws: Workspace, aid: str, rel: str) -> dict[str, dict] | None:
    """This skill's registered assets by id, or None (message printed) when `aid` or the file
    belongs to footage or to another skill's asset."""
    every = assets.load_assets(ws)
    taken = [a for a in every if a.get("generator") != GENERATOR and (a["id"] == aid or a["path"] == rel)]
    if taken or aid in assets.load_footage_ids(ws):
        by = taken[0].get("generator", "?") if taken else "video-ingest"
        print(f"asset id '{aid}' is already used ({by}) — pick another, e.g. {aid}-2")
        return None
    return {a["id"]: a for a in every if a.get("generator") == GENERATOR}


def cmd_photo(args, ws: Workspace, tmpl: dict) -> int:
    """The user's own still as a full-frame shot (template photo, drawn by photo.py)."""
    errors = []
    image = Path(args.image).expanduser() if args.image else None
    if image is not None and not image.is_absolute():
        image = (Path.cwd() / image) if (Path.cwd() / image).exists() else ws.root / image
    if image is None:
        errors.append("no --image (the photo to show)")
    elif not image.is_file():
        errors.append(f"--image {args.image}: no such file")
    seconds = float(args.duration or tmpl["duration"])
    if not (tmpl["min_duration"] <= seconds <= tmpl["max_duration"]):
        errors.append(f"--seconds {seconds:g}: {tmpl['min_duration']:g}–{tmpl['max_duration']:g} s")
    motion = args.motion or "push"
    if motion not in P.MOTIONS:
        errors.append(f"--motion {motion}: {' or '.join(P.MOTIONS)}")
    if errors:
        for e in errors:
            print(f"ERROR: {e}")
        return 1
    if motion == "none" and seconds > P.FREEZE_MIN:
        print(f"warning: --motion none for {seconds:g} s: video-qc reports more than {P.FREEZE_MIN:g} s of a "
              "still picture as frozen (leave the push-in on, or keep it under 2 s)")
    w, h, fps = output_settings(ws)
    out = ws.assets_dir / "photo" / f"{args.id}.mp4"
    rel = os.path.relpath(out, ws.root)
    mine = own_assets(ws, args.id, rel)
    if mine is None:
        return 1
    image = image.resolve()
    sha = P.file_hash(image)
    shown = os.path.relpath(image, ws.root.resolve()) if image.is_relative_to(ws.root.resolve()) else str(image)
    params = {"template": "photo", "image": shown, "image_sha1": sha, "seconds": seconds, "motion": motion}
    key = P.fingerprint(image, sha, params, w, h, fps_arg(fps))
    old = mine.get(args.id)
    if old and old.get("fingerprint") == key and (ws.root / old["path"]).exists():
        print(f"{old['path']}: unchanged ({old['title']})")
        return 0
    work = ws.edit / "cache" / "graphics" / f"photo-{key}"
    print(f"rendering {args.id} ({image.name}, {seconds:g} s, {motion}) …", file=sys.stderr)
    try:
        frames, black = P.render(image, out, w, h, fps, fps_arg(fps), seconds, motion, work,
                                 ffmpeg.require("ffmpeg"))
    except (OSError, ValueError, RuntimeError) as ex:
        print(f"ERROR: {ex}")
        return 1
    finally:
        shutil.rmtree(work, ignore_errors=True)
    if black:
        print("warning: the photo is so dark that video-qc may read the shot as a black picture")
    entry = {"id": args.id, "path": rel, "title": f"照片：{image.name}",
             "duration": round(frames / fps, 4), "fps": fps, "width": w, "height": h,
             "display_width": w, "display_height": h, "audio": None, "fingerprint": key, "params": params}
    mine[args.id] = entry
    assets.register(ws, GENERATOR, list(mine.values()))
    print(f"{entry['path']}: {entry['duration']:.2f}s  {w}x{h} @ {fps:g} fps  {image.name} ({motion})")
    print(f'registered in {os.path.relpath(ws.assets_index, ws.root)} — cut it in with {{"asset": "{args.id}"}} (vlog-director).')
    return 0


def cmd_asset(args, ws: Workspace) -> int:
    tmpls = C.templates("asset")
    if args.template not in tmpls:
        print(f"no full-frame template '{args.template}' (have: {', '.join(tmpls)})")
        return 1
    tmpl = tmpls[args.template]
    if not re.fullmatch(r"[A-Za-z0-9_.:-]+", args.id):
        print(f"asset id '{args.id}': letters, digits and _ . : - only")
        return 1
    if args.template == "photo":
        return cmd_photo(args, ws, tmpl)
    params, errors, warnings = title_params(tmpl, args.text, args.sub, args.duration, args.background)
    errors += avoid.describe(avoid.find({"--text": params["text"], "--sub": params["sub"]}, avoid.load(ws.root)))
    for w in warnings:
        print(f"warning: {w}")
    if errors:
        for e in errors:
            print(f"ERROR: {e}")
        return 1
    w, h, fps = output_settings(ws)
    font = card_font()
    card = {"title": params["text"], "text_subtitle": params["sub"], "duration": params["seconds"]}
    key = card_key(tmpl, {**card, "text_subtitle": f"{params['sub']}|{params['background']}"}, w, h, fps, font)
    out = ws.assets_dir / args.template / f"{args.id}.mp4"
    rel = os.path.relpath(out, ws.root)
    mine = own_assets(ws, args.id, rel)
    if mine is None:
        return 1
    old = mine.get(args.id)
    if old and old.get("fingerprint") == key and (ws.root / old["path"]).exists():
        print(f"{old['path']}: unchanged ({old['title']})")
        return 0
    if npx() is None:
        print("npx (Node.js ≥ 22.19) not found — HyperFrames renders the card. Run scripts/check_setup.py.")
        return 1
    work = ws.edit / "cache" / "graphics" / f"asset-{key}"
    fade_in, fade_in_at = float(tmpl.get("fade_in", 0.5)), float(tmpl.get("fade_in_at", 0.3))
    light = luma(params["background"]) > 0.55
    compose(tmpl, card, w, h, font, work,
            extra={"__BG__": params["background"], "__INK__": "#111111" if light else "#ffffff",
                   "__TEXT_PX__": f"{text_size(params['text']):g}", "__FADE_IN__": f"{fade_in:g}",
                   "__FADE_IN_AT__": f"{fade_in_at:g}"},
            variables={"text": params["text"], "sub": params["sub"]})
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.stem + ".part.mp4")
    print(f"rendering {args.id} ({params['text']}) …", file=sys.stderr)
    try:
        hyperframes(work, fps, "mp4", work / "out.mp4", out.name)
    except RuntimeError as ex:
        print(str(ex))
        return 1
    # H.264 without sound, tagged Rec.709 like video-route-map's clips
    r = subprocess.run([ffmpeg.require("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y",
                        "-i", str(work / "out.mp4"), "-map", "0:v:0", "-an", "-c:v", "copy", "-bsf:v",
                        "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1",
                        "-movflags", "+faststart", str(tmp)], capture_output=True, text=True)
    if r.returncode != 0:
        print(f"{out.name}: {r.stderr.strip()[-400:]}")
        return 1
    os.replace(tmp, out)
    shutil.rmtree(work, ignore_errors=True)
    v = probe.first_stream(probe.ffprobe(out), "video") or {}
    frames = int(v.get("nb_frames") or round(params["seconds"] * fps))
    entry = {"id": args.id, "path": rel, "title": f"字卡：{params['text']}",
             "duration": round(frames / fps, 4), "fps": fps, "width": w, "height": h,
             "display_width": w, "display_height": h, "audio": None, "fingerprint": key,
             "params": {"template": args.template, **params}}
    mine[args.id] = entry
    assets.register(ws, GENERATOR, list(mine.values()))
    print(f"{entry['path']}: {entry['duration']:.2f}s  {w}x{h} @ {fps:g} fps  {params['text']}")
    print(f'registered in {os.path.relpath(ws.assets_index, ws.root)} — cut it in with {{"asset": "{args.id}"}} (vlog-director).')
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["check", "render", "asset"])
    ap.add_argument("id", nargs="?", help="asset: the asset id, e.g. title-01")
    ap.add_argument("--template", default="title", help="asset: a full-frame template (title, photo)")
    ap.add_argument("--text", help="asset: the line in large type")
    ap.add_argument("--sub", default="", help="asset: an optional smaller second line")
    ap.add_argument("--duration", "--seconds", dest="duration", type=float,
                    help="asset: seconds (default: the template's — title 3, photo 7)")
    ap.add_argument("--image", help="asset --template photo: the photo to show (JPEG, PNG, HEIC)")
    ap.add_argument("--motion", choices=list(P.MOTIONS), help="asset --template photo: push (default) or none")
    ap.add_argument("--background", help="asset: #RRGGBB (default #222222; never pure black)")
    ap.add_argument("--root")
    args = ap.parse_args()
    ws = Workspace(args.root)
    if args.command == "check":
        return cmd_check(ws)
    if args.command == "asset":
        if not args.id:
            ap.error("asset needs an id, e.g. graphics.py asset title-01 --text ...")
        return cmd_asset(args, ws)
    return cmd_render(ws)


if __name__ == "__main__":
    sys.exit(main())
