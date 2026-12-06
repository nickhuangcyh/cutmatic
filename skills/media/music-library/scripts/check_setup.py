# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=1.26", "librosa>=0.11", "jsonschema>=4.22"]
# ///
"""Check that this machine can run music-library.   uv run scripts/check_setup.py"""

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit import doctor  # noqa: E402

r = doctor.Report("music-library")
r.add(True, "machine", doctor.machine())
r.add(bool(shutil.which("uv")), "uv", "runs the scripts", "https://docs.astral.sh/uv/")
doctor.check_ffmpeg(r)
doctor.check_module(r, "librosa", "tempo, beats, sections and loop points")
doctor.check_module(r, "jsonschema", "validating the library index")
r.finish()
