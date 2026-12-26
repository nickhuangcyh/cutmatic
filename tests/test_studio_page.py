"""The Studio page in a real browser: play, drag, undo, type, and see an edit made from the command line."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("starlette")
pytest.importorskip("jieba")
from editkit import cues, ffmpeg, timemap  # noqa: E402
from test_video_studio import REPO, SKILL, project  # noqa: E402

PAGE = REPO / "studio" / "e2e" / "page.mjs"
CHROME = [Path("/Applications/Google Chrome.app"), *(Path(p) for p in ("/opt/google/chrome/chrome",))]
pytestmark = pytest.mark.skipif(not (ffmpeg.find("ffmpeg") and shutil.which("node") and (REPO / "studio" / "node_modules" / "playwright-core").is_dir()
                                     and any(p.exists() for p in CHROME)), reason="needs ffmpeg, node, npm ci in studio/ and Google Chrome")


def studio(*args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SKILL / "scripts" / "studio.py"), *args], capture_output=True, text=True, timeout=60)


def test_the_page(tmp_path):
    ws = project(tmp_path)
    for mid, colour in (("A", "red"), ("B", "blue"), ("C", "green")):
        sound = ["-i", str(tmp_path / f"{mid}.wav"), "-c:a", "aac"] if mid != "C" else []
        subprocess.run([ffmpeg.find("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", f"color={colour}:s=640x360:r=30:d=6", *sound, "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", "-g", "15", "-bf", "0", "-t", "6", str(tmp_path / f"{mid}.mp4")], check=True)
    index = json.loads(ws.media_index.read_text())
    for m in index["media"]:
        m.update({"path": f"{m['id']}.mp4", "proxy": f"{m['id']}.mp4"})
    ws.media_index.write_text(json.dumps(index))
    tl = json.loads(ws.timeline.read_text())
    tl["overlays"] = []
    ws.timeline.write_text(json.dumps(timemap.normalize(tl), ensure_ascii=False))
    cues.rebuild(ws, timemap.normalize(tl))

    opened = studio("open", "--no-browser", "--root", str(tmp_path))
    page = None
    try:
        page = subprocess.Popen(["node", str(PAGE), opened.stdout.split()[-1]], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        out = []
        for line in page.stdout:
            out.append(line)
            if line.startswith("ready"):
                r = studio("op", '{"op": "set_clip_audio", "clip": "c001", "gain_db": -3}', "--label", "小聲一點", "--root", str(tmp_path))
                assert r.returncode == 0, r.stdout + r.stderr
        assert page.wait(30) == 0, "".join(out)
        assert json.loads(ws.timeline.read_text())["clips"][0]["audio"]["gain_db"] == -3
    finally:
        if page and page.poll() is None:
            page.kill()
        studio("stop", "--root", str(tmp_path))
