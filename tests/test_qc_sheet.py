"""video-qc sheet.py: which frames a contact sheet shows and how they are labelled (no ffmpeg)."""

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "skills" / "media" / "video-qc" / "scripts"), str(REPO / "shared" / "py")]
sheet = pytest.importorskip("sheet")
from editkit.paths import Workspace  # noqa: E402

TL = {"clips": [
    {"id": "c001", "media": "A", "in": 0.0, "out": 4.0, "at": 0.0, "audio": {"role": "voice"}},
    {"id": "b001", "media": "B", "in": 0.0, "out": 1.0, "at": 1.0, "track": "overlay", "audio": {"role": "mute"}},
    {"id": "c002", "media": "A", "in": 6.0, "out": 7.0, "at": 4.0, "audio": {"role": "voice"}},
    {"id": "c002-2", "media": "A", "in": 7.5, "out": 8.0, "at": 5.0, "audio": {"role": "voice"}}]}


def test_clip_tiles():
    assert sheet.clip_tiles(TL, [], 1)[:2] == [(2.0, "c001 0:02.0"), (1.5, "b001 0:01.5")]
    assert [label.split()[0] for _, label in sheet.clip_tiles(TL, ["c002"], 2)] == ["c002", "c002", "c002-2", "c002-2"]
    with pytest.raises(ValueError, match="c009"):
        sheet.clip_tiles(TL, ["c009"], 1)
    assert sheet.seconds("1:32.5") == 92.5 and sheet.seconds("12") == 12


def test_ends_show_the_source_up_to_the_next_word(tmp_path):
    ws = Workspace(tmp_path)
    d = ws.analysis("A")
    d.mkdir(parents=True)
    (d / "transcript.json").write_text(json.dumps({"segments": [{"words": [{"start": 6.5, "end": 7.9}, {"start": 1, "end": 3}]}]}))
    index = [{"id": "A", "path": "A.mp4", "duration": 20.0}]
    tiles = sheet.end_tiles(ws, TL, index, [])
    assert [t[2] for t in tiles[:2]] == ["c001 ends here", "c001 +0.6s"]
    assert max(t for _, t, label in tiles if label.startswith("c001")) < 6.5           # stops before the next word
    assert max(t for _, t, label in tiles if label.startswith("c002")) == pytest.approx(19.9, abs=0.1)
    assert {label.split()[0] for *_, label in sheet.end_tiles(ws, TL, index, ["c002"])} == {"c002"}


def test_source_tiles(tmp_path):
    ws = Workspace(tmp_path)
    index = [{"id": "DJI_20260101080000_0007_D", "path": "a.mp4", "duration": 3.0}]
    tiles = sheet.source_tiles(ws, index, ["DJI_0007:1:2"], 0.5)
    assert [(t, label) for _, t, label in tiles] == [(1.0, "DJI_0007 1.0s"), (1.5, "DJI_0007 1.5s"), (2.0, "DJI_0007 2.0s")]
    with pytest.raises(ValueError, match="no such clip"):
        sheet.source_tiles(ws, index, ["DJI_0099"], 1)
