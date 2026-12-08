# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22"]
# ///
"""Check that this machine can generate music.   uv run scripts/check_setup.py"""

import platform
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
import acestep_env as env  # noqa: E402
from editkit import doctor, ffmpeg  # noqa: E402

r = doctor.Report("music-generate")
r.add(True, "machine", doctor.machine())
apple = platform.system() == "Darwin" and platform.machine() == "arm64"
r.add(apple, "Apple Silicon", "MLX acceleration" if apple else "not Apple Silicon: ACE-Step runs on PyTorch "
      "(an NVIDIA GPU is fast, a CPU is very slow)", required=False)
try:
    mem = int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True).stdout) / 2**30
    r.add(mem >= 16, "memory", f"{mem:.0f} GB", "ACE-Step with its 1.7B planner wants 16 GB or more", required=False)
except ValueError:
    pass
r.add(bool(shutil.which("uv")), "uv", "runs the scripts", "https://docs.astral.sh/uv/")
r.add(bool(shutil.which("git")), "git", "fetches ACE-Step", "xcode-select --install")
r.add(ffmpeg.find("ffmpeg") is not None, "ffmpeg", "writes the takes as FLAC", "brew install ffmpeg")
s = env.state()
if env.ready():
    r.add(True, "ACE-Step 1.5", s["dir"])
else:
    what = [] if s["cloned"] else ["not cloned"]
    what += [] if s["env"] else ["no environment"]
    what += [f"models missing: {', '.join(s['missing_models'])}"] if s["missing_models"] else []
    r.add(False, "ACE-Step 1.5", f"{s['dir']}: {'; '.join(what)}",
          f"uv run scripts/install.py (asks first; ~{env.NEED_GB} GB, {s['free_gb']} GB free)")
r.finish()
