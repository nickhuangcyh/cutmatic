# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "pillow>=10.1", "rembg>=2.0.60", "onnxruntime>=1.18"]
# ///
"""Cut the subject (a person, a summit sign) out of a candidate frame, so a variant can put it in
front of its text (`"cutout": true` or `"outline"` in .edit/plan/thumbnails.json).

    uv run scripts/cutout.py F03 [--model u2net_human_seg|isnet-general-use] [--root DIR]

Runs locally with rembg (MIT); the first run downloads the model (~170 MB) to ~/.u2net.
Writes `.edit/publish/thumbnails/masks/F03.png` (white = subject) and `F03-cutout.png` to look at.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
from editkit.jsonio import read_json  # noqa: E402
from editkit.paths import Workspace  # noqa: E402
from PIL import Image, ImageFilter  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("frame")
    ap.add_argument("--model", help="rembg model (default: u2net_human_seg when the frame has a face, "
                                    "else isnet-general-use)")
    ap.add_argument("--root")
    a = ap.parse_args()
    ws = Workspace(a.root) if a.root else Workspace()
    rec_f = ws.publish_dir / "thumbnails" / "thumbnails.json"
    rec = read_json(rec_f, "thumbnails") if rec_f.exists() else {"candidates": []}
    c = next((c for c in rec["candidates"] if c["id"] == a.frame), None)
    if c is None:
        print(f"no candidate {a.frame} — run thumbnail.py candidates (or frame) first")
        return 1
    from rembg import new_session, remove
    model = a.model or ("u2net_human_seg" if c.get("faces") else "isnet-general-use")
    img = Image.open(ws.root / c["file"]).convert("RGB")
    mask = remove(img, session=new_session(model), only_mask=True, post_process_mask=True).convert("L")
    mask = mask.filter(ImageFilter.GaussianBlur(1.2))
    out = ws.publish_dir / "thumbnails" / "masks"
    out.mkdir(parents=True, exist_ok=True)
    mask.save(out / f"{a.frame}.png")
    look = Image.new("RGB", img.size, (40, 200, 90))
    look.paste(img, mask=mask)
    look.save(out / f"{a.frame}-cutout.png")
    share = sum(mask.histogram()[128:]) / (mask.width * mask.height)
    print(f"mask: {(out / (a.frame + '.png')).relative_to(ws.root)} — subject covers {share:.0%} of the frame "
          f"({model}); look at {a.frame}-cutout.png before using it")
    if share < 0.03 or share > 0.8:
        print("warn  that is an unusual share — the cut may have missed the subject or taken the background")
    return 0


if __name__ == "__main__":
    sys.exit(main())
