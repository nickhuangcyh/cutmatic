# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "jieba>=0.42", "opencc-python-reimplemented>=0.1.7"]
# ///
"""Check that this machine can run video-captions.   uv run scripts/check_setup.py"""

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit import doctor  # noqa: E402

r = doctor.Report("video-captions")
r.add(True, "machine", doctor.machine())
r.add(bool(shutil.which("uv")), "uv", "runs the scripts", "https://docs.astral.sh/uv/")
doctor.check_ffmpeg(r)  # the captioned preview video
doctor.check_module(r, "jsonschema", "validating the caption files")
doctor.check_module(r, "jieba", "line breaks that never split a Chinese word")
doctor.check_module(r, "opencc", "Traditional ↔ Simplified for word segmentation")
r.finish()
