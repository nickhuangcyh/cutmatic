"""vlog-director levels.py speech: loudness per talking item → suggested gain_db, and --apply into cut.json."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "media" / "vlog-director" / "scripts"))
levels = pytest.importorskip("levels")


def test_suggestion_math():
    assert levels.suggest_gain(-30.0) == 11                 # round(-19 - -30)
    assert levels.suggest_gain(-23.4) == 0                  # within 4.5 LU of the target: left alone
    assert levels.suggest_gain(-23.6) == 5
    assert levels.suggest_gain(-46.0) == 16                 # capped
    assert levels.suggest_gain(None) == 0                   # silent
    assert levels.suggest_gain(-30.0, target=-16, slack=2, max_gain=10) == 10


CUT = {"version": 1, "scenes": [{"id": "S01", "title": "t", "items": [
    {"id": "c001", "say": ["A:s0000"], "why": "quiet selfie"},
    {"id": "c002", "say": ["VO01:s0000"], "why": "voiceover"},
    {"id": "c003", "shot": "B:s001"},
    {"id": "c004", "say": ["A:s0001"], "gain_db": 4},
    {"id": "c005", "shot": "A:s002", "audio": "voice"},
]}], "last_ids": {"c": 5}}

TL = {"clips": [
    {"id": "c001", "media": "A", "in": 1.0, "out": 3.0},
    {"id": "c001-2", "media": "A", "in": 4.0, "out": 5.0},
    {"id": "c001-3", "media": "A", "in": 6.0, "out": 6.2},     # too short to measure
    {"id": "c002", "media": "VO01", "in": 0.0, "out": 5.0},
    {"id": "c003", "media": "B", "in": 0.0, "out": 3.0},
    {"id": "c004", "media": "A", "in": 10.0, "out": 12.0},
    {"id": "c005", "media": "A", "in": 20.0, "out": 23.0},
    {"id": "b001", "media": "B", "in": 0.0, "out": 2.0, "track": "overlay"},
]}

LOUD = {("A", 1.0): -34.0, ("A", 4.0): -28.0, ("VO01", 0.0): -18.0, ("A", 10.0): -32.0, ("A", 20.0): -22.0}


def fake_loud(path, a, b):
    return LOUD[(path.name, a)]


def test_measure_weights_clips_skips_pictures_and_respects_existing_gain():
    rows = {r["id"]: r for r in levels.measure(TL, CUT, lambda m: Path(m), loud=fake_loud)}
    assert set(rows) == {"c001", "c002", "c004", "c005"}           # c003 is a picture item, b001 B-roll
    assert rows["c001"]["lufs"] == pytest.approx(-32.0)            # (2 s × −34 + 1 s × −28) / 3
    assert rows["c001"]["suggest"] == 13
    assert rows["c002"]["suggest"] == 0                            # the voiceover is at the target
    assert rows["c004"]["gain_db"] == 4 and rows["c004"]["still_quiet"]   # −32 + 4 is still too quiet
    assert rows["c005"]["suggest"] == 0


def test_apply_writes_only_missing_gains_and_keeps_the_file_style(tmp_path):
    p = tmp_path / "cut.json"
    p.write_text(json.dumps(CUT, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    done = levels.apply_gains(p, {"c001": 13, "c004": 9, "c002": 0})
    assert done == ["c001"]
    text = p.read_text(encoding="utf-8")
    assert text.startswith('{\n "version": 1')                     # still indent=1, like build.py writes
    cut = json.loads(text)
    items = {it["id"]: it for it in cut["scenes"][0]["items"]}
    assert items["c001"]["gain_db"] == 13 and items["c004"]["gain_db"] == 4 and "gain_db" not in items["c002"]
    assert cut["last_ids"] == {"c": 5}


def test_after_the_first_cut_gains_go_to_the_timeline():
    tl = {"edited": True, "clips": [{"id": "c001-1"}, {"id": "c001-2", "audio": {"gain_db": 3}}, {"id": "c0011"}, {"id": "b001", "track": "overlay"}]}
    assert levels.on_timeline(tl) and not levels.on_timeline({"lock": {"picture": False}})
    assert levels.clip_gains(tl, {"c001": 9, "b001": 5}) == [{"op": "set_clip_audio", "clip": "c001-1", "gain_db": 9}]
