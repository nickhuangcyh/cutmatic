# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22"]
# ///
"""Check that this machine can put edits into CapCut.   uv run scripts/check_setup.py"""

import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
import capcut  # noqa: E402
from editkit import doctor, ffmpeg  # noqa: E402

r = doctor.Report("video-export-capcut")
r.add(True, "machine", doctor.machine())
r.add(bool(shutil.which("uv")), "uv", "runs the scripts", "https://docs.astral.sh/uv/")
r.add(ffmpeg.find("ffprobe") is not None, "ffprobe", "reads each file's frame rate, length and size",
      "brew install ffmpeg (macOS) / winget install ffmpeg (Windows)")
root = capcut.drafts_dir()
r.add(root is not None, "CapCut draft folder", str(root) if root else "not found",
      "install CapCut desktop (capcut.com) and open it once; or pass --drafts / set EDITKIT_CAPCUT_DRAFTS")
ver = capcut.capcut_version()
if ver:
    r.add(int(ver.split(".")[0]) == capcut.TESTED_MAJOR, "CapCut version", ver,
          f"the draft format was tested with CapCut {capcut.TESTED_MAJOR}.x; drafts may not open in another version",
          required=False)
else:
    r.add(False, "CapCut version", "unknown (CapCut.app not in /Applications)",
          f"drafts are made for CapCut {capcut.TESTED_MAJOR}.x", required=False)
r.finish()
