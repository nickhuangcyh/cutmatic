# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "jsonschema>=4.22",
#   "opencc-python-reimplemented>=0.1.7",
#   "httpx>=0.27",
#   "numpy>=1.26",
#   "onnxruntime>=1.18",
#   "mlx-whisper>=0.4; sys_platform == 'darwin' and platform_machine == 'arm64'",
#   "faster-whisper>=1.1; sys_platform != 'darwin' or platform_machine != 'arm64'",
# ]
# ///
"""Check that this machine can run video-transcribe.   uv run scripts/check_setup.py"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "_shared"))
sys.path.insert(0, str(HERE))
import backends  # noqa: E402
from editkit import doctor  # noqa: E402

r = doctor.Report("video-transcribe")
r.add(True, "machine", doctor.machine())
doctor.check_ffmpeg(r)
doctor.check_module(r, "opencc", "Traditional Chinese output (OpenCC s2twp)")
local = []
for name in ("mlx", "faster"):
    ok, why = backends.load(name).available()
    if ok:
        local.append(name)
    r.add(ok, f"backend {name}", "ready" if ok else why, required=False)
r.add(bool(local), "local speech-to-text", ", ".join(local) or "none available",
      "on Apple Silicon run with `uv run` (installs mlx-whisper); elsewhere faster-whisper is installed instead")
ok, why = backends.load("groq").available()
r.add(ok, "backend groq (optional, uploads audio)", "GROQ_API_KEY set" if ok else why, "export GROQ_API_KEY=...", required=False)
print("note: the first local run downloads the model (~1.6 GB for large-v3-turbo) into the Hugging Face cache.")
r.finish()
