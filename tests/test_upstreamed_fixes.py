"""Fixes made while editing a real 23-min trip vlog, brought back into the skills:
ids never reused after a delete, words dropped by hand, and note captions where nobody speaks."""

import sys
from pathlib import Path

import pytest

MEDIA = Path(__file__).resolve().parent.parent / "skills" / "media"
sys.path[:0] = [str(MEDIA / "vlog-director" / "scripts"), str(MEDIA / "video-captions" / "scripts"),
                str(MEDIA / "video-captions" / "scripts" / "_shared")]
build = pytest.importorskip("build")
captions = pytest.importorskip("captions")

from test_director_build import FakeFootage  # noqa: E402


def items(cut):
    return cut["scenes"][0]["items"]


def test_a_deleted_id_is_never_given_to_a_new_item():
    # The user learns ids from the rough cut; reusing c003 for a different shot confused them.
    cut = {"scenes": [{"id": "S01", "title": "t", "items": [
        {"shot": "B:s001"}, {"shot": "B:s001"}, {"shot": "B:s001", "broll": []}]}]}
    build.assign_ids(cut)
    assert [it["id"] for it in items(cut)] == ["c001", "c002", "c003"]
    del items(cut)[2]                                   # the user: "c003 剪掉不要用"
    items(cut).append({"shot": "B:s001"})               # later: a new shot
    build.assign_ids(cut)
    assert items(cut)[-1]["id"] == "c004"
    assert cut["last_ids"]["c"] == 4


def test_drop_words_removes_a_word_like_a_filler():
    fx = FakeFootage()
    run = build.speech_runs(fx, ["A:s0001"])[0]           # "second line"
    kept = [w["text"] for _, _, ws in build.run_pieces(fx, run, True, True, frozenset({"A:w00004"})) for w in ws]
    assert kept == ["line"]


def tl(*clips):
    return {"clips": [dict(c, **{"speed": c.get("speed", 1.0)}) for c in clips]}


def test_note_caption_follows_its_source_moment_and_yields_to_speech():
    timeline = tl({"id": "c010", "media": "M", "in": 10.0, "out": 20.0, "at": 100.0})
    cues = [{"start": 104.0, "end": 106.0, "text": "好滑", "words": ["M:w00001"], "clips": ["c010"], "low": False}]
    notes = [{"id": "n0001", "media": "M", "src": 12.0, "len": 3.0, "text": "(滑倒了...)"}]
    out = captions.cues.add_notes(cues, timeline, notes)
    note = next(c for c in out if c.get("note"))
    assert note["start"] == pytest.approx(102.0)        # 12 s into the clip, which starts at 100 s in the cut
    assert note["end"] <= 104.0 - 0.04 + 1e-9          # cut short before the next spoken caption
    assert note["words"] == ["note:n0001"]


def test_note_whose_moment_was_cut_is_skipped():
    timeline = tl({"id": "c010", "media": "M", "in": 10.0, "out": 20.0, "at": 100.0})
    notes = [{"id": "n0001", "media": "M", "src": 25.0, "len": 2.0, "text": "(沒剪進來)"}]
    assert captions.cues.add_notes([], timeline, notes) == []
