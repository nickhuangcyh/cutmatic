# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22"]
# ///
"""Check that this machine can run vlog-director and its sibling skills.   uv run scripts/check_setup.py"""

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit import doctor  # noqa: E402

SIBLINGS = ["video-ingest", "video-scenes", "video-quality", "video-transcribe", "video-describe",
            "video-render", "video-qc", "video-captions"]
r = doctor.Report("vlog-director")
r.add(True, "machine", doctor.machine())
doctor.check_ffmpeg(r)
r.add(bool(shutil.which("uv")), "uv", "runs every skill's scripts", "https://docs.astral.sh/uv/")
here = Path(__file__).resolve().parents[2]
missing = [s for s in SIBLINGS if not (here / s / "SKILL.md").exists()]
r.add(not missing, "pipeline skills", "all installed next to vlog-director" if not missing else
      "missing: " + ", ".join(missing), "npx skills add nickhuangcyh/cutmatic (installs the whole media suite)")
doctor.check_module(r, "jsonschema", "validating timeline.json")
r.finish()
