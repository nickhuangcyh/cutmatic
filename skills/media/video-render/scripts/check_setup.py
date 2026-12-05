# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "numpy>=1.26"]
# ///
"""Check that this machine can run video-render.   uv run scripts/check_setup.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit import doctor, fonts  # noqa: E402

r = doctor.Report("video-render")
r.add(True, "machine", doctor.machine())
doctor.check_ffmpeg(r, ["scale", "pad", "fps", "tpad", "concat", "afade", "aresample", "adelay", "atempo"])
r.add(not doctor.ffmpeg.missing_filters(["drawtext"]), "burn-in (drawtext)",
      "scene/timecode text on rough cuts", doctor.ffmpeg.INSTALL_HINT.get(sys.platform, ""), required=False)
r.add(bool(fonts.cjk_font()), "Chinese font", fonts.cjk_font() or "none found: burn-in shows ids only",
      "set EDITKIT_FONT=/path/to/NotoSansCJK.ttc (Linux: apt install fonts-noto-cjk)", required=False)
doctor.check_module(r, "numpy", "mixing sound")
doctor.check_module(r, "jsonschema", "validating timeline.json")
r.finish()
