# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "pillow>=10"]
# ///
"""Check that this machine can run video-describe.   uv run scripts/check_setup.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit import doctor  # noqa: E402

r = doctor.Report("video-describe")
r.add(True, "machine", doctor.machine())
doctor.check_module(r, "PIL", "batch contact sheets (Pillow)")
doctor.check_module(r, "jsonschema", "validating describe.json")
r.add(True, "describing", "done by the agent looking at the batch images (no model download, no API key)")
r.finish()
