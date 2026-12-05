# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "numpy>=1.26", "pillow>=10.4", "moderngl>=5.10"]
# ///
"""Check that this machine can run video-route-map.   uv run scripts/check_setup.py"""

import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit import doctor, fonts  # noqa: E402

r = doctor.Report("video-route-map")
r.add(True, "machine", doctor.machine())
doctor.check_ffmpeg(r, [])
try:
    import moderngl
    ctx = moderngl.create_standalone_context(require=330)
    r.add(True, "OpenGL (offscreen)", f"{ctx.info['GL_RENDERER']} — {ctx.info['GL_VERSION']}")
except Exception as ex:  # noqa: BLE001
    r.add(False, "OpenGL (offscreen)", str(ex)[:120],
          "needs a GPU driver with OpenGL 3.3 (Linux servers: install libegl1 and a Mesa driver)")
r.add(bool(fonts.cjk_font()), "Chinese font", fonts.cjk_font() or "none found: labels need one for Chinese names",
      "set EDITKIT_FONT=/path/to/NotoSansCJK.ttc (Linux: apt install fonts-noto-cjk)", required=False)
try:
    urllib.request.urlopen(urllib.request.Request(
        "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/0/0/0.png",
        headers={"User-Agent": "vlog-skills-route-map/1"}), timeout=10).read(10)
    r.add(True, "elevation tiles", "reachable (only needed once per area; cached)")
except Exception as ex:  # noqa: BLE001
    r.add(False, "elevation tiles", f"unreachable: {ex}", "needs internet once per area, or ROUTE_DEM_URL",
          required=False)
r.finish()
