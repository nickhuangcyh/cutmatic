# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "numpy>=1.26", "pillow>=10.1"]
# ///
"""Check that this machine can run video-thumbnail.   uv run scripts/check_setup.py"""

import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
import thumbs  # noqa: E402
from editkit import doctor  # noqa: E402

r = doctor.Report("video-thumbnail")
r.add(True, "machine", doctor.machine())
r.add(bool(shutil.which("uv")), "uv", "runs the scripts", "https://docs.astral.sh/uv/")
doctor.check_ffmpeg(r)  # frames from the final render
doctor.check_module(r, "PIL", "drawing the thumbnails")
for lang, sample in (("zh", ""), ("zh-Hans", "赏枫变雪坐车"), ("ja", ""), ("ko", ""), ("en", "")):
    f = thumbs.font_for(lang, text=sample)
    ok = f is not None and not thumbs.missing_glyphs(f, sample)
    r.add(ok, f"font ({lang})", str(f) if f else "none found",
          "install Noto Sans TC / SC / JP / KR (OFL, fonts.google.com) or set EDITKIT_THUMB_FONT", required=lang == "zh")
doctor.check_env(r, "OPENAI_API_KEY", "AI-touched frames with OpenAI (scripts/ai.py)")
doctor.check_env(r, "GEMINI_API_KEY", "AI-touched frames with Gemini (scripts/ai.py)")
r.add(True, "cutout", "scripts/cutout.py installs rembg on first use and downloads its model (~170 MB)")
r.finish()
