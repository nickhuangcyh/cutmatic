# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22"]
# ///
"""Check that this machine can run video-ingest.   uv run scripts/check_setup.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit import doctor  # noqa: E402

r = doctor.Report("video-ingest")
r.add(True, "machine", doctor.machine())
doctor.check_ffmpeg(r, ["scale", "fps", "signalstats", "format"])
r.add(not doctor.ffmpeg.missing_filters(["zscale", "tonemap"]), "HDR proxies (zscale)",
      "HLG/PQ proxies will be tone-mapped to Rec.709" if not doctor.ffmpeg.missing_filters(["zscale"])
      else "HLG/PQ proxies will look washed out (no zscale); editing still works",
      doctor.ffmpeg.INSTALL_HINT.get(sys.platform, ""), required=False)
doctor.check_module(r, "jsonschema", "validating .edit/media/index.json")
r.finish()
