# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "opencv-python-headless>=4.9", "numpy>=1.26"]
# ///
"""Check that this machine can run video-quality.   uv run scripts/check_setup.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit import doctor  # noqa: E402

r = doctor.Report("video-quality")
r.add(True, "machine", doctor.machine())
doctor.check_module(r, "cv2", "frame analysis (OpenCV)")
doctor.check_module(r, "numpy", "statistics")
doctor.check_module(r, "jsonschema", "validating quality.json")
r.finish()
