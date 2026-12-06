# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "numpy>=1.26"]
# ///
"""Check that this machine can run audio-master.   uv run scripts/check_setup.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit import doctor  # noqa: E402

r = doctor.Report("audio-master")
r.add(True, "machine", doctor.machine())
doctor.check_ffmpeg(r, ["loudnorm", "ebur128", "afftdn", "acompressor", "highpass", "atempo", "afade", "adelay"])
doctor.check_module(r, "numpy", "mixing the stems")
doctor.check_module(r, "jsonschema", "validating the mix report")
r.finish()
