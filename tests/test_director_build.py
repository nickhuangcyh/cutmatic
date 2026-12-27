"""vlog-director build.py: where cuts land, fillers, retakes, ids, transitions, B-roll."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "media" / "vlog-director" / "scripts"))
build = pytest.importorskip("build")


def W(i, s, e, t, **kw):
    return {"id": f"A:w{i:05d}", "start": s, "end": e, "text": t, **kw}


class FakeFootage:
    """Clip A: 'hello there um friends' / pause / 'second line' ; shot B:s001 0-10 s, best 6-8."""

    def __init__(self):
        words = [W(0, 1.0, 1.4, "hello"), W(1, 1.45, 1.8, "there"), W(2, 1.9, 2.3, "um", filler=True),
                 W(3, 2.35, 2.9, "friends"), W(4, 5.0, 5.4, "second"), W(5, 5.45, 5.9, "line"),
                 W(6, 6.0, 6.4, "extra")]
        self.sentences = {
            "A:s0000": {"id": "A:s0000", "media": "A", "start": 1.0, "end": 2.9, "text": "hello there um friends",
                        "words": words[:4], "flags": ["retake_candidate"], "retake_of": "A:s0001"},
            "A:s0001": {"id": "A:s0001", "media": "A", "start": 5.0, "end": 5.9, "text": "second line",
                        "words": words[4:6]},
            "A:s0002": {"id": "A:s0002", "media": "A", "start": 6.0, "end": 6.4, "text": "extra", "words": words[6:]},
        }
        self.words = {"A": words}
        self.media = {"A": {"duration": 20.0, "fps": 30, "display_width": 1920, "display_height": 1080},
                      "B": {"duration": 10.0, "fps": 30, "display_width": 1920, "display_height": 1080}}
        self.shots = {"B:s001": {"id": "B:s001", "media": "B", "start": 0.0, "end": 10.0}}
        self.quality = {"B:s001": {"usable": True, "best_range": [6.0, 8.0]}}
        self.describe, self.project = {}, {}
        self.assets = {"route-01": {"id": "route-01", "duration": 5.0, "fps": 30, "width": 1920, "height": 1080,
                                    "title": "路線 二子坪 → 西峰"}}
        self.playable = {**self.media, **self.assets}

    def resolve(self, ref):
        return ref

    def sid(self, ref):
        return ref

    def usable(self, sid):
        return self.quality.get(sid, {}).get("usable", True)


def test_cut_points_avoid_neighbouring_words_and_drop_fillers():
    fx = FakeFootage()
    runs = build.speech_runs(fx, ["A:s0000"])
    pieces = build.run_pieces(fx, runs[0], drop_fillers=True, tighten=True)
    spans = [(a, b, [w["text"] for w in ws]) for a, b, ws in pieces]
    # "um" removed: two pieces; the first ends before "um" starts, the second starts after it ends
    assert [s[2] for s in spans] == [["hello", "there"], ["friends"]]
    assert spans[0][1] <= 1.9 - build.GUARD + 1e-9 and spans[1][0] >= 2.3 + build.GUARD - 1e-9
    assert spans[0][0] == pytest.approx(0.9)            # LEAD before the first word


def test_sentence_out_point_stops_before_the_next_sentence():
    fx = FakeFootage()
    (a, b, _), = build.run_pieces(fx, build.speech_runs(fx, ["A:s0001"])[0], True, True)
    assert b <= 6.0 - build.GUARD + 1e-9                  # 'extra' starts at 6.0 and is not included


def test_close_sentences_join_into_one_take():
    fx = FakeFootage()
    runs = build.speech_runs(fx, ["A:s0001", "A:s0002"])
    assert len(runs) == 1 and len(runs[0]["segments"]) == 2
    assert len(build.speech_runs(fx, ["A:s0002", "A:s0001"])) == 2   # reversed order = jump cut


def test_compile_ids_broll_retake_warning_and_transition_safety():
    fx = FakeFootage()
    cut = {"scenes": [{"id": "S01", "title": "t", "items": [
        {"say": ["A:s0000"], "broll": [{"shot": "B:s001", "at": 0.5, "len": 1.0}]},
        {"shot": "B:s001", "len": 2.0},
        {"shot": "B:s001", "len": 2.0, "transition": "dip_black"},
        {"say": ["A:s0001"], "transition": "xfade"},
    ]}]}
    assert build.assign_ids(cut) is True
    ids = [it["id"] for it in cut["scenes"][0]["items"]]
    assert ids == ["c001", "c002", "c003", "c004"] and cut["scenes"][0]["items"][0]["broll"][0]["id"] == "b001"
    assert build.assign_ids(cut) is False                 # stable on the next build
    body, warnings = build.compile_cut(fx, cut)
    clips = {c["id"]: c for c in body["clips"]}
    assert set(clips) == {"c001", "c001-2", "c002", "c003", "c004", "b001"}
    assert clips["c002"]["in"] == pytest.approx(6.0) and clips["c002"]["out"] == pytest.approx(8.0)  # best range
    assert clips["b001"]["track"] == "overlay" and clips["b001"]["audio"]["role"] == "mute"
    assert clips["b001"]["at"] == pytest.approx(0.5)
    assert any("both takes used" in w for w in warnings)   # s0000 is an earlier take of s0001, and both are in
    assert clips["c003"]["transition_in"]["type"] == "dip_black"    # picture → picture: kept
    # c004's speech starts 0.1 s into the clip, so an xfade would fade the first word: demoted to a cut
    assert "transition_in" not in clips["c004"] and any("would fade speech" in w for w in warnings)


def test_transition_over_speech_becomes_a_cut():
    fx = FakeFootage()
    cut = {"scenes": [{"id": "S01", "title": "t", "items": [
        {"say": ["A:s0001"], "tighten": False}, {"say": ["A:s0000"], "transition": "xfade", "drop_fillers": False}]}]}
    build.assign_ids(cut)
    body, warnings = build.compile_cut(fx, cut)
    assert not any("transition_in" in c for c in body["clips"])
    assert any("would fade speech" in w for w in warnings)


@pytest.mark.parametrize("script", ["build", "catalog", "locate", "lock", "status", "footage", "levels"])
def test_scripts_start_on_their_own(script):
    """Each script must import its helpers itself (run as `uv run scripts/x.py`, nothing on sys.path)."""
    import subprocess

    path = Path(__file__).resolve().parents[1] / "skills/media/vlog-director/scripts" / f"{script}.py"
    code = f"import runpy, sys; sys.argv = [{str(path)!r}, '--help']; runpy.run_path({str(path)!r}, run_name='__main__')"
    r = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True)
    assert "ModuleNotFoundError" not in r.stderr, r.stderr


def test_catalog_retake_label_names_the_other_clip():
    catalog = pytest.importorskip("catalog")
    same = {"id": "M1:s0000", "flags": ["retake_candidate"], "retake_of": "M1:s0004"}
    other = {"id": "M1:s0000", "flags": ["retake_candidate", "low_confidence"], "retake_of": "M2:s0000"}
    assert catalog.flag_text(same) == " [retake: later take is s0004]"
    assert catalog.flag_text(other, lambda i: "X_" + i) == " [retake: later take is X_M2:s0000] [unclear]"


def test_max_len_keeps_a_sound_bite_ending_at_a_word_gap():
    fx = FakeFootage()
    cut = {"scenes": [{"id": "S00", "title": "teaser", "items": [
        {"id": "c001", "say": ["A:s0000"], "drop_fillers": False, "max_len": 1.2},
        {"id": "c002", "say": ["A:s0001"], "max_len": 5.0},
    ]}]}
    body, warnings = build.compile_cut(fx, cut)
    clips = {c["id"]: c for c in body["clips"]}
    assert clips["c001"]["in"] == pytest.approx(0.9)
    assert clips["c001"]["out"] == pytest.approx(1.87)          # after "there", clear of "um"
    assert clips["c001"]["out"] - clips["c001"]["in"] <= 1.2
    assert any(w.startswith("c001: cut to") and "there" in w for w in warnings)
    assert not any(w.startswith("c002") for w in warnings)        # fits whole: untouched


def test_hold_lets_the_shot_run_after_the_line_but_not_into_the_next_word():
    fx = FakeFootage()
    cut = {"scenes": [{"id": "S01", "title": "t", "items": [
        {"id": "c001", "say": ["A:s0000"], "hold": 1.5},     # next word "second" starts at 5.0
        {"id": "c002", "say": ["A:s0002"], "hold": 9.0},     # clip A ends at 20.0
    ]}]}
    body, warnings = build.compile_cut(fx, cut)
    clips = {c["id"]: c for c in body["clips"]}
    assert clips["c001-2"]["out"] == pytest.approx(2.9 + 1.5)   # the last piece (filler split it)
    assert clips["c002"]["out"] == pytest.approx(6.4 + 9.0)
    assert not warnings or all("hold" not in w for w in warnings)
    cut["scenes"][0]["items"][0]["hold"] = 4.0               # would run into "second"
    body, warnings = build.compile_cut(fx, cut)
    assert {c["id"]: c for c in body["clips"]}["c001-2"]["out"] == pytest.approx(5.0 - build.GUARD)
    assert any(w.startswith("c001: hold stopped") for w in warnings)


def test_asset_item_plays_a_generated_clip_muted():
    fx = FakeFootage()
    cut = {"scenes": [{"id": "S01", "title": "t", "items": [
        {"id": "c001", "shot": "B:s001", "len": 2.0},
        {"id": "c002", "asset": "route-01", "transition": "xfade"},
        {"id": "c003", "asset": "route-01", "len": 3.0},
    ]}]}
    body, warnings = build.compile_cut(fx, cut)
    clips = {c["id"]: c for c in body["clips"]}
    assert clips["c002"]["media"] == "route-01" and (clips["c002"]["in"], clips["c002"]["out"]) == (0.0, 5.0)
    assert clips["c002"]["audio"]["role"] == "mute" and clips["c002"]["transition_in"]["type"] == "xfade"
    assert clips["c003"]["out"] == 3.0 and clips["c003"]["reason"] == "路線 二子坪 → 西峰"
    with pytest.raises(build.CutError, match="unknown asset"):
        build.compile_cut(fx, {"scenes": [{"id": "S", "title": "t", "items": [{"id": "c1", "asset": "nope"}]}]})


def test_shot_in_out_are_relative_to_the_shot_and_stay_inside_it():
    fx = FakeFootage()
    assert build.shot_range(fx, "B:s001", None, 2.0, 99.0) == ("B", 2.0, 10.0)       # clamped to the shot
    with pytest.raises(build.CutError, match="seconds from the start of the shot"):
        build.shot_range(fx, "B:s001", None, 12.0, 14.0)


def test_max_len_without_a_pause_says_so_and_suggests_a_length():
    fx = FakeFootage()
    words = fx.sentences["A:s0000"]["words"]      # close every pause inside "hello there um friends"
    words[1]["start"], words[2]["start"], words[3]["start"] = 1.4, 1.8, 2.3
    words[1]["end"], words[2]["end"] = 1.8, 2.3
    cut = {"scenes": [{"id": "S", "title": "t", "items": [
        {"id": "c001", "say": ["A:s0000"], "drop_fillers": False, "max_len": 1.0}]}]}
    _, warnings = build.compile_cut(fx, cut)
    assert any("mid-phrase" in w for w in warnings)


def test_studio_edits_are_not_built_over(tmp_path):
    """Clips changed in video-studio: build.py refuses unless told to discard; levels always stay."""
    from editkit import ops
    from editkit.paths import Workspace
    ws = Workspace(tmp_path)
    ws.timeline.parent.mkdir(parents=True)
    tl = {"version": 1, "revision": 2, "settings": {"width": 1920, "height": 1080, "fps": 30}, "scenes": [],
          "lock": {"picture": False, "captions": False}, "clips": [{"id": "c001", "media": "A", "in": 0, "out": 2}]}
    ws.timeline.write_text(json.dumps(tl), encoding="utf-8")
    (ws.edit / "plan").mkdir()
    (ws.edit / "plan" / "cut.json").write_text('{"scenes": []}', encoding="utf-8")
    (ws.edit / "media").mkdir()
    ws.media_index.write_text('{"version": 1, "media": []}', encoding="utf-8")
    ops.apply(ws, [{"op": "set_clip_audio", "clip": "c001", "gain_db": -3}, {"op": "set_mix", "duck_db": 22}], by="user")
    build = Path(__file__).resolve().parent.parent / "skills" / "media" / "vlog-director" / "scripts" / "build.py"
    r = subprocess.run([sys.executable, str(build), "--root", str(tmp_path)], capture_output=True, text=True)
    assert r.returncode == 1 and "--discard-edits" in r.stdout, r.stdout + r.stderr


def test_broll_with_in_and_out_ends_with_its_item():
    fx = FakeFootage()
    cut = {"scenes": [{"id": "S01", "title": "t", "items": [
        {"say": ["A:s0001"], "broll": [{"shot": "B:s001", "at": 0.2, "in": 0.0, "out": 6.0}]},
        {"shot": "B:s001", "len": 2.0}]}]}
    build.assign_ids(cut)
    body, warnings = build.compile_cut(fx, cut)
    clips = {c["id"]: c for c in body["clips"]}
    end = clips["b001"]["at"] + clips["b001"]["out"] - clips["b001"]["in"]
    assert end == pytest.approx(clips["c002"]["at"], abs=0.002)          # not over the next item's picture
    assert any(w.startswith("b001") and "longer than what is left of c001" in w for w in warnings)


def test_talking_left_out_is_listed_but_not_replaced_takes():
    fx = FakeFootage()
    cut = {"scenes": [{"id": "S01", "items": [{"say": ["A:s0001"]}]}]}
    assert [s["id"] for s in build.left_out(fx, cut)] == ["A:s0002"]      # s0000 is an earlier take of s0001
    cut["scenes"][0]["items"] = [{"say": ["A:s0002"]}]
    assert [s["id"] for s in build.left_out(fx, cut)] == ["A:s0000", "A:s0001"]
    lines = build.left_out_report(fx, build.left_out(fx, cut), keep_all=True)
    assert "2 sentences, 3 s" in lines[0] and "keep_speech" in lines[0] and "second line" in "\n".join(lines)
    assert build.left_out_report(fx, [], keep_all=True) == []


def test_picture_left_after_the_last_word_is_named():
    fx = FakeFootage()
    cut = {"scenes": [{"id": "S01", "title": "t", "items": [{"say": ["A:s0001"]}, {"say": ["A:s0002"]}]}]}
    build.assign_ids(cut)
    body, _ = build.compile_cut(fx, cut)
    room = dict(build.picture_room(fx, body["clips"], cut))
    assert set(room) == {"c002"} and room["c002"] > 10                    # c001 is followed by a word at once
    cut["scenes"][0]["items"][1]["hold"] = 1.0                            # looked at: not listed again
    assert build.picture_room(fx, body["clips"], cut) == []
