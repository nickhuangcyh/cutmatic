# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22"]
# ///
"""Check that this machine can run video-qc.   uv run scripts/check_setup.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit import doctor  # noqa: E402

r = doctor.Report("video-qc")
r.add(True, "machine", doctor.machine())
doctor.check_ffmpeg(r, ["blackdetect", "freezedetect", "crop", "ebur128", "astats"])
doctor.check_module(r, "jsonschema", "validating reports")
r.finish()
