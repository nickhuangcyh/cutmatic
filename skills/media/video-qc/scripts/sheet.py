# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "pillow>=10"]
# ///
"""Labelled contact sheets of a render or of source clips, to look at the picture without playing it.

    uv run scripts/sheet.py [RENDER]                      one frame per clip (default: the rough cut)
    uv run scripts/sheet.py --only c015 c120 --per 4      4 frames across each of these clips
    uv run scripts/sheet.py --at 263.7 1:32.5             these moments of the render
    uv run scripts/sheet.py --ends [c131 c148]            each talking clip's last picture, then what follows in the source
    uv run scripts/sheet.py --source DJI_0775 DJI_0777:2:5 [--step 0.5]    source clips, every STEP s (clip:from:to)

Every tile carries the clip id and the time, so what you see can be named in the cut or to the
user. Writes `.edit/qc/sheets/<name>-1.jpg …` (30 tiles a page) and prints the paths. It
measures nothing: qc.py does.
"""

from __future__ import annotations

import argparse
import io
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
from editkit import ffmpeg, timemap  # noqa: E402
from editkit.jsonio import read_json  # noqa: E402
from editkit.paths import Workspace, short_id  # noqa: E402

TILE_W, COLS, PAGE = 384, 5, 30
ENDS = 5          # tiles per clip for --ends: its last frame, then the source after it
ROOM = 1.0        # s; --ends without ids lists clips with at least this much picture left


def seconds(text: str) -> float:
    """12.5, 1:32.5 or 0:01:32 → seconds."""
    out = 0.0
    for part in str(text).split(":"):
        out = out * 60 + float(part)
    return out


def clock(t: float) -> str:
    return f"{int(t // 60)}:{t % 60:04.1f}"


def base_id(cid: str) -> str:
    """c031-2 is a later piece of c031."""
    return re.sub(r"-\d+$", "", cid)


def clip_tiles(tl: dict, only: list[str], per: int) -> list[tuple[float, str]]:
    """(time in the render, label) of `per` frames across each clip. A main clip that B-roll covers at
    that moment is still labelled with its own id: the overlay has its own tile."""
    clips = sorted(tl["clips"], key=lambda c: (c["at"], c.get("track") == "overlay"))
    if only:
        unknown = [i for i in only if not any(i in (c["id"], base_id(c["id"])) for c in clips)]
        if unknown:
            raise ValueError(f"no clip {', '.join(unknown)} in the timeline")
        clips = [c for c in clips if c["id"] in only or base_id(c["id"]) in only]
    out = []
    for c in clips:
        d = timemap.clip_duration(c)
        fr = [0.5] if per == 1 else [0.04 + 0.92 * k / (per - 1) for k in range(per)]
        out += [(c["at"] + d * f, f"{c['id']} {clock(c['at'] + d * f)}") for f in fr]
    return out


def find_media(index: list[dict], name: str) -> dict:
    hits = [m for m in index if name in (m["id"], short_id(m["id"]), Path(m.get("path", "")).name)]
    hits = hits or [m for m in index if name and name in m["id"]]
    if len(hits) != 1:
        raise ValueError(f"{name}: " + ("no such clip in .edit/media/index.json" if not hits else
                                         "matches " + ", ".join(m["id"] for m in hits[:6])))
    return hits[0]


def source_file(ws: Workspace, m: dict) -> Path:
    """The proxy when there is one (fast to seek, already in normal colours), else the original."""
    p = ws.root / m["proxy"] if m.get("proxy") else None
    return p if p and p.is_file() else ws.root / m["path"]


def source_tiles(ws: Workspace, index: list[dict], specs: list[str], step: float) -> list[tuple[Path, float, str]]:
    out = []
    for spec in specs:
        name, *span = spec.split(":")
        m = find_media(index, name)
        dur = float(m.get("duration") or 0)
        a = float(span[0]) if span and span[0] else 0.0
        b = min(float(span[1]) if len(span) > 1 and span[1] else dur, dur - 0.05)
        t = a
        while t <= b + 1e-6:
            out.append((source_file(ws, m), t, f"{short_id(m['id'])} {t:.1f}s"))
            t += step
    return out


def end_tiles(ws: Workspace, tl: dict, index: list[dict], only: list[str]) -> list[tuple[Path, float, str]]:
    """For each talking clip: the frame it ends on, then the source up to the next word or the clip's end."""
    by = {m["id"]: m for m in index}
    last: dict[str, dict] = {}
    for c in tl["clips"]:
        if c.get("track", "main") == "main" and (c.get("audio") or {}).get("role") == "voice" and c["media"] in by:
            last[base_id(c["id"])] = c
    out = []
    for iid, c in sorted(last.items(), key=lambda kv: kv[1]["at"]):
        if only and iid not in only:
            continue
        tp = ws.analysis(c["media"]) / "transcript.json"
        words = [w for s in read_json(tp).get("segments", []) for w in s.get("words", [])] if tp.exists() else []
        later = [w["start"] for w in words if w["start"] >= c["out"] - 1e-6]
        stop = min([float(by[c["media"]].get("duration") or c["out"]) - 0.05, *([min(later)] if later else [])])
        if stop - c["out"] < (0.1 if only else ROOM):
            continue
        f = source_file(ws, by[c["media"]])
        for k in range(ENDS):
            t = c["out"] - 0.05 + (stop - c["out"]) * k / (ENDS - 1)
            out.append((f, t, f"{iid} " + ("ends here" if k == 0 else f"+{t - c['out'] + 0.05:.1f}s")))
    return out


def grab(video: Path, t: float):
    from PIL import Image
    r = subprocess.run([ffmpeg.require("ffmpeg"), "-v", "error", "-ss", f"{max(t, 0):.3f}", "-i", str(video), "-frames:v", "1",
                        "-vf", f"scale={TILE_W}:-2", "-f", "image2pipe", "-c:v", "mjpeg", "-q:v", "3", "-"], capture_output=True)
    return Image.open(io.BytesIO(r.stdout)).convert("RGB") if r.stdout else None


def write_pages(tiles: list[tuple[Path, float, str]], stem: Path, workers: int = 6) -> list[Path]:
    from PIL import Image, ImageDraw, ImageFont
    with ThreadPoolExecutor(workers) as ex:
        ims = list(ex.map(lambda x: grab(x[0], x[1]), tiles))
    h = max([im.height for im in ims if im] or [216])
    font = ImageFont.load_default(20)
    stem.parent.mkdir(parents=True, exist_ok=True)
    for old in stem.parent.glob(f"{stem.name}-*.jpg"):      # this sheet's own earlier pages
        if re.fullmatch(re.escape(stem.name) + r"-\d+", old.stem):
            old.unlink()
    pages = []
    for k in range(0, len(tiles), PAGE):
        part = list(zip(ims, tiles))[k:k + PAGE]
        sheet = Image.new("RGB", (TILE_W * COLS, h * ((len(part) + COLS - 1) // COLS)), (24, 24, 24))
        d = ImageDraw.Draw(sheet)
        for i, (im, (_, _, label)) in enumerate(part):
            x, y = i % COLS * TILE_W, i // COLS * h
            if im:
                sheet.paste(im, (x, y))
            else:
                label += " (no picture)"
            d.text((x + 6, y + h - 28), label, fill="yellow", font=font, stroke_width=3, stroke_fill="black")
        p = stem.with_name(f"{stem.name}-{k // PAGE + 1}.jpg")
        sheet.save(p, quality=85)
        pages.append(p)
    return pages


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("render", nargs="?", help="default .edit/render/roughcut.mp4")
    ap.add_argument("--root")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--at", nargs="+", help="moments of the render (seconds or m:ss)")
    g.add_argument("--source", nargs="+", metavar="CLIP[:FROM[:TO]]")
    g.add_argument("--ends", nargs="*", metavar="ID", help="where talking clips end, and the source after that")
    ap.add_argument("--only", nargs="+", default=[], help="clip ids (c015, b027)")
    ap.add_argument("--per", type=int, default=1, help="frames per clip")
    ap.add_argument("--step", type=float, default=1.0, help="--source: seconds between frames")
    a = ap.parse_args()
    if a.per < 1 or a.step <= 0:
        ap.error("--per must be at least 1 and --step above 0")
    ws = Workspace(a.root) if a.root else Workspace()
    video = Path(a.render).expanduser() if a.render else ws.edit / "render" / "roughcut.mp4"
    try:
        if a.source or a.ends is not None:
            index = read_json(ws.media_index)["media"]
            tiles = (source_tiles(ws, index, a.source, a.step) if a.source else
                     end_tiles(ws, read_json(ws.timeline), index, a.ends))
            name = "source" if a.source else "ends"
        else:
            if not video.is_file():
                print(f"no {video} — render it first (video-render)")
                return 1
            if a.at:
                tiles = [(video, seconds(t), clock(seconds(t))) for t in a.at]
            else:
                tl, side = read_json(ws.timeline), video.with_name(video.name + ".json")
                rev = read_json(side).get("timeline_revision") if side.exists() else None
                if rev is not None and rev != tl.get("revision"):
                    print(f"warn  {video.name} is revision {rev}, the timeline is {tl.get('revision')}: ids and pictures "
                          "may not match — render again")
                tiles = [(video, t, label) for t, label in clip_tiles(tl, a.only, a.per)]
            name = video.stem
    except (ValueError, FileNotFoundError) as e:
        print(e)
        return 1
    if not tiles:
        print("nothing to show" + (": no talking clip has picture left after its last word" if a.ends is not None else ""))
        return 0
    for p in write_pages(tiles, ws.qc_dir / "sheets" / name):
        print(p.relative_to(ws.root))
    print(f"{len(tiles)} frames — look at every page")
    return 0


if __name__ == "__main__":
    sys.exit(main())
