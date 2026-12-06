# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22"]
# ///
"""Render the on-screen cards of .edit/plan/graphics.json and lay them on the timeline.

    uv run scripts/graphics.py check  [--root DIR]            # the cards as they will read, numbers filled
    uv run scripts/graphics.py render [--root DIR]

Each card is an HTML template (assets/templates/<name>) rendered by HyperFrames to a
ProRes 4444 .mov with alpha at the timeline's size and frame rate:
`.edit/graphics/<card>-<key>.mov`. A card whose text, timing or template didn't change
is not rendered again. `render` writes `timeline.overlays` (the timeline
revision doesn't change) and `.edit/graphics/placement.json`; video-render draws the
cards into the preview and final. Needs the captions lock (gate 3).
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
import cards as C  # noqa: E402
from editkit import assets, lock, overlays, probe, timemap  # noqa: E402
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace  # noqa: E402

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


def compose(tmpl: dict, card: dict, w: int, h: int, font: list, work: Path) -> None:
    """Write the card's HyperFrames project: index.html from the template, the font, variables."""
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
            "__OUT_AT__": f"{max(0.0, card['duration'] - fade):g}"}
    html = (tmpl["dir"] / "index.html").read_text(encoding="utf-8")
    for k, v in subs.items():
        html = html.replace(k, v)
    (work / "index.html").write_text(html, encoding="utf-8")
    (work / "variables.json").write_text(json.dumps({"title": card["title"], "subtitle": card["text_subtitle"]},
                                                    ensure_ascii=False), encoding="utf-8")


def render_card(work: Path, fps: float, out: Path) -> None:
    tmp = out.with_name(out.stem + ".part.mov")
    cmd = [npx(), "--yes", f"hyperframes@{HF_VERSION}", "render", str(work), "--format", "mov",
           "--fps", fps_arg(fps), "--variables-file", str(work / "variables.json"), "--output", str(tmp)]
    r = subprocess.run(cmd, cwd=work, capture_output=True, text=True, env={**os.environ, **QUIET})
    if r.returncode != 0 or not tmp.exists():
        tail = "\n".join(ln for ln in (r.stdout + r.stderr).splitlines() if "hf-progress" not in ln)[-800:]
        raise RuntimeError(f"HyperFrames could not render {out.name}:\n{tail}")
    v = probe.first_stream(probe.ffprobe(tmp), "video") or {}
    if not str(v.get("pix_fmt", "")).startswith("yuva"):
        raise RuntimeError(f"{out.name}: rendered without an alpha channel ({v.get('pix_fmt')})")
    os.replace(tmp, out)


def fmt(t: float) -> str:
    m, s = divmod(max(t, 0.0), 60)
    return f"{int(m):02d}:{s:04.1f}"


# ------------------------------------------------------------------ commands

def prepare(ws: Workspace) -> tuple[dict, dict, list[dict], list[str], list[str]] | None:
    """Timeline (raw, normalized), resolved cards, errors, warnings — or None (message printed)."""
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
    for c in cards:
        values, source, errs, warns = C.numbers(c, tl, media, g)
        errors += errs
        warnings += warns
        c["text_subtitle"] = C.fill(c["subtitle"], values)
        c["numbers_from"] = source
        t = tmpls[c["template"]]
        if len(c["text_subtitle"]) > t["subtitle_max"]:
            warnings.append(f"{c['id']}: subtitle '{c['text_subtitle']}' is long (≤ {t['subtitle_max']} characters fits one line)")
    return timeline, tl, cards, errors, warnings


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
        print(f"  warning: {w}")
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


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["check", "render"])
    ap.add_argument("--root")
    args = ap.parse_args()
    ws = Workspace(args.root)
    if args.command == "check":
        return cmd_check(ws)
    return cmd_render(ws)


if __name__ == "__main__":
    sys.exit(main())
