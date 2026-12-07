# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "opentimelineio>=0.17,<0.19"]
# ///
"""Check that this machine can export edits.   uv run scripts/check_setup.py"""

import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
from editkit import doctor, ffmpeg  # noqa: E402

r = doctor.Report("video-export-otio")
r.add(True, "machine", doctor.machine())
r.add(bool(shutil.which("uv")), "uv", "runs the scripts", "https://docs.astral.sh/uv/")
r.add(ffmpeg.find("ffprobe") is not None, "ffprobe", "reads each file's frame rate, length and timecode",
      "brew install ffmpeg (macOS) / apt install ffmpeg")
if doctor.check_module(r, "opentimelineio", "writes the .otio for DaVinci Resolve"):
    import opentimelineio
    r.add(True, "opentimelineio version", opentimelineio.__version__)
r.finish()
