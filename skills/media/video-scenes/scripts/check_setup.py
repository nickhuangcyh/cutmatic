# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "scenedetect>=0.6.4", "opencv-python-headless>=4.9", "pillow>=10"]
# ///
"""Check that this machine can run video-scenes.   uv run scripts/check_setup.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit import doctor  # noqa: E402

r = doctor.Report("video-scenes")
r.add(True, "machine", doctor.machine())
doctor.check_ffmpeg(r)
doctor.check_module(r, "scenedetect", "shot detection (PySceneDetect)")
doctor.check_module(r, "cv2", "reading frames (OpenCV)")
doctor.check_module(r, "PIL", "contact sheets (Pillow)")
doctor.check_module(r, "jsonschema", "validating scenes.json")
r.finish()
