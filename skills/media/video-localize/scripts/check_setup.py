# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "opencc-python-reimplemented>=0.1.7"]
# ///
"""Check that this machine can run video-localize.   uv run scripts/check_setup.py"""

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit import doctor  # noqa: E402

r = doctor.Report("video-localize")
r.add(True, "machine", doctor.machine())
r.add(bool(shutil.which("uv")), "uv", "runs the scripts", "https://docs.astral.sh/uv/")
doctor.check_module(r, "jsonschema", "validating the files it writes")
doctor.check_module(r, "opencc", "Simplified Chinese prefill (OpenCC tw2sp)", required=False)
r.add(True, "translation", "done by the agent itself; no translation service or key is used")
r.finish()
