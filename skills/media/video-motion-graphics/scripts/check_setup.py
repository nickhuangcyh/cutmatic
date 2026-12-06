# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22"]
# ///
"""Check that this machine can render cards.   uv run scripts/check_setup.py [--render]

--render also renders a 2-second test card with HyperFrames (downloads the pinned CLI on
first use, and Chrome if none is installed) and checks it has an alpha channel.
"""

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
import graphics  # noqa: E402
from editkit import doctor  # noqa: E402

NODE_MIN = (22, 19)

r = doctor.Report("video-motion-graphics")
r.add(True, "machine", doctor.machine())
r.add(bool(shutil.which("uv")), "uv", "runs the scripts", "https://docs.astral.sh/uv/")
doctor.check_ffmpeg(r)
node = shutil.which("node")
ver = None
if node:
    out = subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip()
    m = re.match(r"v(\d+)\.(\d+)", out)
    ver = (int(m.group(1)), int(m.group(2))) if m else None
r.add(bool(ver and ver >= NODE_MIN), "node", f"{out if node else 'not found'} (HyperFrames needs ≥ 22.19)",
      "install Node.js 22 LTS or newer: https://nodejs.org (or nvm install 22)")
r.add(graphics.npx() is not None, "npx", f"runs hyperframes@{graphics.HF_VERSION} (fetched on first use)",
      "comes with Node.js")
font = graphics.card_font()
r.add(bool(font), "font", ", ".join(p.name for p, _ in font) if font else "Noto Sans TC not found — "
      "the cards fall back to the system's Chinese font (PingFang TC / Microsoft JhengHei)",
      "brew install --cask font-noto-sans-tc, or download it from https://fonts.google.com/noto/specimen/Noto+Sans+TC "
      "(OFL), or set EDITKIT_CARD_FONT to a .ttf/.otf", required=False)
if "--render" in sys.argv and r.ok:
    card = {"title": "測試", "text_subtitle": "海拔 1120 m", "duration": 2.0}
    tmpl = graphics.C.templates()["place"]
    with tempfile.TemporaryDirectory() as d:
        try:
            graphics.compose(tmpl, card, 1920, 1080, font, Path(d) / "card")
            graphics.render_card(Path(d) / "card", 30.0, Path(d) / "card.mov")
            r.add(True, "test render", "2 s place card with alpha")
        except RuntimeError as ex:
            r.add(False, "test render", str(ex)[-300:], "npx hyperframes@" + graphics.HF_VERSION + " doctor")
r.finish()
