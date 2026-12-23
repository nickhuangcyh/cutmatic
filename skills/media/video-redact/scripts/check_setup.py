# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "numpy>=1.26", "opencv-python-headless>=4.9", "pillow>=10"]
# ///
"""Check that this machine can run video-redact.   uv run scripts/check_setup.py"""

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit import doctor, ffmpeg  # noqa: E402

MODEL = Path(__file__).resolve().parent.parent / "assets" / "models" / "face_detection_yunet_2023mar.onnx"

r = doctor.Report("video-redact")
r.add(True, "machine", doctor.machine())
doctor.check_binary(r, "uv", "running the scripts", "https://docs.astral.sh/uv/getting-started/installation/")
doctor.check_ffmpeg(r)
if doctor.check_module(r, "cv2", "face detection (OpenCV)"):
    import cv2

    r.add(hasattr(cv2, "FaceDetectorYN"), "FaceDetectorYN", f"OpenCV {cv2.__version__}",
          "needs OpenCV >= 4.8; run with `uv run` so the declared version is installed")
r.add(MODEL.exists(), "face model", MODEL.name if MODEL.exists() else "missing",
      "reinstall the skill: assets/models/ ships face_detection_yunet_2023mar.onnx")
doctor.check_module(r, "numpy", "pixelation")
doctor.check_module(r, "PIL", "contact sheets (Pillow)")
doctor.check_module(r, "jsonschema", "validating the media index")
if ffmpeg.find("ffmpeg"):
    out = subprocess.run([ffmpeg.find("ffmpeg"), "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    have = {ln.split()[1] for ln in out.splitlines() if len(ln.split()) > 1 and ln.startswith(" V")}
    r.add("libx264" in have, "libx264", "720p copies" if "libx264" in have else "needed for the 720p copies",
          ffmpeg.INSTALL_HINT.get(sys.platform, "install a full ffmpeg build"))
    fast = [e for e in ("hevc_videotoolbox", "libx265") if e in have]
    r.add(bool(fast), "full-size encoder", ", ".join(fast) or "only libx264 (slower, larger files)",
          "brew install ffmpeg-full (libx265); VideoToolbox is built into macOS ffmpeg", required=False)
r.finish()
