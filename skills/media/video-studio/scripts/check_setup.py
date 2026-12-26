# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "numpy>=1.26", "starlette>=1.0,<2", "uvicorn>=0.30", "jieba>=0.42",
#                 "opencc-python-reimplemented>=0.1.7"]
# ///
"""Check that this machine can run video-studio.   uv run scripts/check_setup.py"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "_shared"))
from editkit import doctor  # noqa: E402

r = doctor.Report("video-studio")
r.add(True, "machine", doctor.machine())
doctor.check_ffmpeg(r, ["scale", "aresample", "afftdn", "acompressor", "highpass", "ebur128"])
for m, why in (("starlette", "the local server"), ("uvicorn", "the local server"), ("numpy", "levels and waveforms"),
               ("jieba", "caption line breaks"), ("opencc", "caption line breaks")):
    doctor.check_module(r, m, why)
r.add((HERE.parent / "assets" / "app" / "index.html").exists(), "Studio page", "assets/app",
      "reinstall the skill: npx skills add nickhuangcyh/cutmatic --skill video-studio")
r.finish()
