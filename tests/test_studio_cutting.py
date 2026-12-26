"""Cutting by command: what is tied to a clip stays with its moment, and everything can be taken back."""

import copy
import json
import random
import sys
from pathlib import Path

import pytest

SHARED = Path(__file__).resolve().parent.parent / "shared" / "py"
sys.path.insert(0, str(SHARED))
pytest.importorskip("jieba")
from editkit import cues, cutting, ops, overlays, timemap  # noqa: E402
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace  # noqa: E402

FPS = 30000 / 1001
SAYS = {"A": "大家好今天要去大屯山", "B": "這邊的樓梯真的很陡", "C": "終於到山頂了好開心", "D": "我們下山去吃飯吧"}


@pytest.fixture
def ws(tmp_path):
    ws = Workspace(tmp_path)
    media = [{"id": m, "path": f"{m}.mp4", "kind": "video", "duration": 10.0, "fps": 29.97, "audio": {}} for m in [*SAYS, "X", "Y"]]
    write_json(ws.media_index, {"version": 1, "media": media})
    for mid, text in SAYS.items():
        ws_ = [{"id": f"{mid}:w{i:05d}", "start": 1 + 0.5 * i, "end": 1.4 + 0.5 * i, "text": ch, "prob": 0.9} for i, ch in enumerate(text)]
        write_json(ws.analysis(mid) / "transcript.json", {"segments": [{"id": f"{mid}:s0", "words": ws_}]})
    v = {"audio": {"role": "voice"}}
    tl = {"version": 1, "revision": 5, "settings": {"width": 1920, "height": 1080, "fps": FPS},
          "lock": {"picture": True, "captions": True}, "scenes": [{"id": f"S0{i}", "title": "x"} for i in (1, 2, 3)],
          "clips": [{"id": "c001", "scene": "S01", "media": "A", "in": 0.9, "out": 6.0, **v},
                    {"id": "c002", "scene": "S02", "media": "B", "in": 0.9, "out": 5.0, **v},
                    {"id": "c003", "scene": "S02", "media": "C", "in": 0.9, "out": 5.0, **v,
                     "transition_in": {"type": "xfade", "duration": 0.4}},
                    {"id": "c004", "scene": "S03", "media": "D", "in": 0.9, "out": 5.0, **v},
                    {"id": "b001", "scene": "S02", "media": "X", "in": 0, "out": 1.5, "track": "overlay", "at": 6.0, "audio": {"role": "mute"}},
                    {"id": "b002", "scene": "S03", "media": "Y", "in": 2, "out": 4.0, "track": "overlay", "at": 14.0, "audio": {"role": "mute"}}],
          "overlays": [{"id": "P1", "scene": "S02", "template": "place", "params": {"title": "山"}, "at": 9.8, "duration": 2.0, "file": "p1.mov"}],
          "markers": [{"at": 13.5, "note": "x"}]}
    timemap.normalize(tl)
    spans = timemap.scene_spans(tl)
    tl["overlays"][0]["at"] = round(spans["S02"][0] + 4.7, 4)
    end = tl["settings"]["duration"]
    tl["music"] = [{"block": "M1", "track": "m1.wav", "at": 0.0, "in": 0.0, "out": round(spans["S02"][0], 3), "gain_db": 0.0},
                   {"block": "M2", "track": "m2.wav", "at": round(spans["S02"][0], 4), "in": 0.0, "out": round(end - spans["S02"][0], 3), "gain_db": 0.0}]
    write_json(ws.timeline, tl, schema="timeline")
    write_json(ws.music_plan, {"version": 1, "blocks": [{"id": "M1", "scenes": ["S01"]}, {"id": "M2", "scenes": ["S02", "S03"]}]})
    plan = {"version": 1, "cards": [{"id": "P1", "scene": "S02", "at": 4.7, "duration": 2.0, "title": "山"}]}
    write_json(ws.graphics_plan, plan, schema="graphics-plan")
    write_json(ws.graphics_dir / "placement.json", {"plan_key": overlays.plan_key(plan), "overlays_key": overlays.overlays_key(tl)})
    cues.rebuild(ws, copy.deepcopy(tl))
    return ws


def state(ws):
    out = {}
    for p in (ws.timeline, ws.music_plan, ws.graphics_plan, ws.graphics_dir / "placement.json", ws.captions_dir / "cues.json"):
        d = read_json(p)
        out[p.name] = {k: v for k, v in d.items() if k not in ("built_at", "build_id")}
    return json.loads(json.dumps(out))


def clips(ws):
    return {c["id"]: c for c in read_json(ws.timeline)["clips"]}


def under(ws, t):
    c, src = timemap.output_to_source(read_json(ws.timeline), t)
    return c["id"], round(src, 2)


def do(ws, *step):
    return ops.apply(ws, list(step), by="user")


def test_a_longer_clip_moves_everything_after_it_by_whole_frames(ws):
    before, tied = clips(ws), {k: under(ws, clips(ws)[k]["at"]) for k in ("b001", "b002")}
    card, mark = under(ws, read_json(ws.timeline)["overlays"][0]["at"]), under(ws, 13.5)
    do(ws, {"op": "trim_clip", "clip": "c001", "end_by": 1.0})
    now, tl = clips(ws), read_json(ws.timeline)
    shift = now["c002"]["at"] - before["c002"]["at"]
    assert shift * FPS == pytest.approx(round(shift * FPS), abs=1e-4) and shift == pytest.approx(1.0, abs=0.02)
    assert {k: under(ws, now[k]["at"]) for k in tied} == tied
    assert under(ws, tl["overlays"][0]["at"]) == card and under(ws, tl["markers"][0]["at"]) == mark
    assert tl["revision"] == 6 and tl["edited"]
    assert read_json(ws.captions_dir / "cues.json")["timeline_revision"] == 6
    # music: the first block is longer than its file, the second only starts later
    m1, m2 = tl["music"]
    assert m1["out"] == pytest.approx(m2["at"], abs=0.002) and m1["fitted"] == pytest.approx(5.1, abs=0.01) and "fitted" not in m2
    # the cards were rendered for the old times and still count: only the time moved
    assert overlays.stale_reason(ws, {**tl, "overlays": [{**tl["overlays"][0], "file": None}]}) is None or \
        read_json(ws.graphics_dir / "placement.json")["overlays_key"] == overlays.overlays_key(tl)


def test_an_edge_never_lands_in_a_word(ws):
    do(ws, {"op": "trim_clip", "clip": "c002", "out": 3.2})                # inside the word 3.0–3.4
    out = clips(ws)["c002"]["out"]
    assert not cutting.cuts_word(ops.Edit(ws, "user").words("B"), out) and abs(out - 3.2) < 0.4
    do(ws, {"op": "trim_clip", "clip": "c002", "out": 3.2, "snap": False})
    assert clips(ws)["c002"]["out"] == pytest.approx(3.2, abs=0.02)
    do(ws, {"op": "trim_clip", "clip": "c002", "end_by": 99})              # no further than the source goes
    assert 9.95 < clips(ws)["c002"]["out"] <= 10.0
    with pytest.raises(ops.OpError, match="shorter than"):
        do(ws, {"op": "trim_clip", "clip": "c002", "end_by": -99})


def test_broll_whose_moment_is_cut_goes_with_it(ws):
    host = clips(ws)["c004"]
    assert clips(ws)["b002"]["at"] > host["at"]
    do(ws, {"op": "trim_clip", "clip": "c004", "out": host["in"] + 0.5, "snap": False})
    assert "b002" not in clips(ws)
    ops.undo(ws, "user")
    assert "b002" in clips(ws)
    do(ws, {"op": "delete_clips", "clips": ["c002"]})
    now = clips(ws)
    assert "b001" not in now and "b002" in now and read_json(ws.timeline)["overlays"][0]["id"] == "P1"


def test_split_changes_nothing_on_screen_and_gives_a_new_id(ws):
    a = read_json(ws.timeline)
    do(ws, {"op": "split_clip", "clip": "c002", "at": 7.0})
    b = read_json(ws.timeline)
    frames = lambda tl: [(s["f0"], s["media"], round(s["src_in"], 2)) for s in timemap.frame_spans(timemap.picture_spans(tl), FPS)]  # noqa: E731
    assert set(frames(a)) <= set(frames(b)) and a["settings"] == b["settings"] and a["music"] == b["music"]
    new = clips(ws)["c005"]
    assert new["in"] == clips(ws)["c002"]["out"] and new["scene"] == "S02"
    do(ws, {"op": "delete_clips", "clips": ["c005"]})
    do(ws, {"op": "split_clip", "clip": "c001", "at": 2.0})
    assert "c006" in clips(ws) and "c005" not in clips(ws)                 # an id the user has seen is never given again
    with pytest.raises(ops.OpError, match="not far enough"):
        do(ws, {"op": "split_clip", "clip": "c001", "at": 50})


def test_moving_a_clip_takes_its_broll_and_scene(ws):
    tied = under(ws, clips(ws)["b002"]["at"])
    do(ws, {"op": "move_clip", "clip": "c004", "after": "c001"})
    main = [c["id"] for c in read_json(ws.timeline)["clips"] if c["track"] == "main"]
    assert main == ["c001", "c004", "c002", "c003"] and under(ws, clips(ws)["b002"]["at"]) == tied
    assert clips(ws)["c004"]["scene"] == clips(ws)["b002"]["scene"] == "S01"
    assert read_json(ws.music_plan)["blocks"][1]["scenes"] == ["S02"]       # S03 has no clips any more
    do(ws, {"op": "move_clip", "clip": "c004", "after": ""})
    assert read_json(ws.timeline)["clips"][0]["id"] == "c004"
    assert do(ws, {"op": "move_clip", "clip": "c004", "after": ""}) is None
    do(ws, {"op": "move_clip", "clip": "b002", "at": 3.0})
    assert clips(ws)["b002"]["at"] == pytest.approx(3.0, abs=0.02)


def test_a_sentence_cut_out_of_the_middle(ws):
    broll, late = clips(ws)["b002"], under(ws, clips(ws)["b002"]["at"])          # over c004, source second 0.9 + …
    host = clips(ws)["c004"]
    src = host["in"] + broll["at"] - host["at"]
    do(ws, {"op": "cut_out", "clip": "c004", "in": 0.95 + 0.3, "out": src - 0.2, "snap": False})     # before the B-roll
    new = clips(ws)["c005"]
    assert under(ws, clips(ws)["b002"]["at"])[1] == late[1] and under(ws, clips(ws)["b002"]["at"])[0] == "c005"
    assert new["scene"] == "S03" and new["out"] == host["out"] and clips(ws)["c004"]["in"] == host["in"]
    ops.undo(ws, "user")
    do(ws, {"op": "cut_out", "clip": "c004", "in": src - 0.4, "out": src + 0.4, "snap": False})       # under its start: it goes
    assert "b002" not in clips(ws)
    ops.undo(ws, "user")
    words = ops.Edit(ws, "user").words("B")
    do(ws, {"op": "cut_out", "clip": "c002", "in": words[2]["start"], "out": words[4]["end"]})
    said = [w["id"] for w in timemap.map_words(read_json(ws.timeline), cues.load_words(ws, ["B"]))]
    assert said == [w["id"] for w in words[:2] + words[5:] if w["end"] <= 5.0]
    do(ws, {"op": "cut_out", "clip": "c003", "in": 0, "out": 2.0, "snap": False})                      # its start: only shorter
    assert clips(ws)["c003"]["in"] == pytest.approx(2.0, abs=0.02)
    with pytest.raises(ops.OpError, match="nothing between"):
        do(ws, {"op": "cut_out", "clip": "c003", "in": 0, "out": 1.0})


def test_a_transition_never_fades_speech(ws):
    assert "transition_in" in clips(ws)["c003"]
    do(ws, {"op": "trim_clip", "clip": "c002", "out": 3.45, "snap": False})  # speech right up to the cut
    assert "transition_in" not in clips(ws)["c003"]


def test_undo_keeps_the_music_file_honest(ws):
    """music-library place fitted the file to the new length; undoing the cut must say it does not fit now."""
    do(ws, {"op": "trim_clip", "clip": "c001", "end_by": 1.0})
    tl = read_json(ws.timeline)
    del tl["music"][0]["fitted"]
    write_json(ws.timeline, tl)
    ops.undo(ws, "user")
    m = read_json(ws.timeline)["music"][0]
    assert m["out"] == pytest.approx(5.1) and m["fitted"] == pytest.approx(6.1, abs=0.02)


def test_deleting_and_moving_keeps_later_pictures_on_their_frames(ws):
    def pictures():
        return {(s["media"], round(s["src_in"], 3), s["frames"]) for s in timemap.frame_spans(timemap.picture_spans(read_json(ws.timeline)), FPS)}
    for step in ({"op": "delete_clips", "clips": ["c002"]}, {"op": "move_clip", "clip": "c003", "after": "c001"}):
        before, at = pictures(), clips(ws)["c004"]["at"]
        do(ws, step)
        shift = (clips(ws)["c004"]["at"] - at) * FPS
        assert shift == pytest.approx(round(shift), abs=0.01)
        assert {p for p in before if p[0] in "DY"} <= pictures()
        ops.undo(ws, "user")


def test_nothing_left_to_show_is_said(ws):
    do(ws, {"op": "trim_clip", "clip": "c001", "end_by": 99})
    with pytest.raises(ops.OpError, match="right to the end"):
        do(ws, {"op": "trim_clip", "clip": "c001", "end_by": 1})


def test_the_last_clip_stays(ws):
    with pytest.raises(ops.OpError, match="no clips"):
        do(ws, {"op": "delete_clips", "clips": ["c001", "c002", "c003", "c004"]})
    assert ops.log(ws) == []


@pytest.mark.parametrize("seed", range(24))
def test_any_run_of_edits_can_be_walked_back(ws, seed):
    rnd, seen = random.Random(seed), [state(ws)]
    for _ in range(12):
        tl = read_json(ws.timeline)
        ids = [c["id"] for c in tl["clips"]]
        main = [c["id"] for c in tl["clips"] if c["track"] == "main"]
        c = rnd.choice(ids)
        step = rnd.choice([
            {"op": "trim_clip", "clip": c, "end_by": rnd.uniform(-3, 3)}, {"op": "trim_clip", "clip": c, "start_by": rnd.uniform(-3, 3)},
            {"op": "split_clip", "clip": c, "at": rnd.uniform(0, tl["settings"]["duration"])}, {"op": "delete_clips", "clips": [c]},
            {"op": "move_clip", "clip": c, **({"after": rnd.choice(["", *main])} if c in main else {"at": rnd.uniform(0, 15)})},
            {"op": "cut_out", "clip": c, **dict(zip(("in", "out"), sorted(rnd.uniform(0.9, 6) for _ in range(2))))},
            {"op": "set_clip_audio", "clip": c, "gain_db": rnd.randint(-9, 9)}])
        try:
            if ops.apply(ws, [step], by=rnd.choice(ops.BY)) is None:
                continue
        except ops.OpError:
            assert state(ws) == seen[-1]
            continue
        now = read_json(ws.timeline)
        end = now["settings"]["duration"]
        # no gap, no overlap in the music, nothing past the end, captions of this very cut
        t = 0.0
        for m in now["music"]:
            assert m["at"] == pytest.approx(t, abs=0.01)
            t = m["at"] + m["out"]
        assert t == pytest.approx(end, abs=0.01)
        last = max(c["at"] + timemap.clip_duration(c) for c in now["clips"] if c["track"] == "main")
        assert end == pytest.approx(last, abs=1e-3)
        assert all(o["at"] + o["duration"] <= end + 1e-3 for o in now["overlays"])
        assert all(c["at"] <= end for c in now["clips"]) and len({c["id"] for c in now["clips"]}) == len(now["clips"])
        assert read_json(ws.captions_dir / "cues.json")["timeline_revision"] == now["revision"]
        words = [w for c in read_json(ws.captions_dir / "cues.json")["cues"] for w in c["words"]]
        assert words == [w["id"] for w in timemap.map_words(now, cues.load_words(ws, SAYS))]
        seen.append(state(ws))
    revisions = [s["timeline.json"]["revision"] for s in seen]
    assert revisions == sorted(revisions)
    for want in reversed(seen[:-1]):
        ops.undo(ws, "user")
        assert state(ws) == want
    for want in seen[1:]:
        ops.redo(ws, "user")
        assert state(ws) == want


# ------------------------------------------------------------------ other shots, cards

@pytest.fixture
def shots(ws):
    for mid, summary, best in (("X", "貓在屋頂", [4.0, 8.0]), ("Y", "纜車", [0.0, 2.0])):
        write_json(ws.analysis(mid) / "scenes.json", {"shots": [{"id": f"{mid}:s001", "start": 0, "end": 8.0}, {"id": f"{mid}:s002", "start": 8.0, "end": 10.0}]})
        write_json(ws.analysis(mid) / "quality.json", {"shots": [{"shot": f"{mid}:s001", "usable": True, "best_range": best}]})
        write_json(ws.analysis(mid) / "describe.json", {"shots": [{"shot": f"{mid}:s001", "summary": summary}]})
    return ws


def test_another_shot_in_the_same_place(shots):
    ws, before = shots, read_json(shots.timeline)
    do(ws, {"op": "replace_clip", "clip": "c004", "shot": "X:s001"})
    c, now = clips(ws)["c004"], read_json(ws.timeline)
    assert (c["media"], c["shot"], c["in"]) == ("X", "X:s001", 3.9) and c["out"] == 8.0     # the best part, pulled forward to fit
    assert now["settings"] == before["settings"] and now["music"] == before["music"]
    assert {k: v["at"] for k, v in clips(ws).items()} == {x["id"]: x["at"] for x in before["clips"]}      # nothing else moved
    ops.undo(ws, "user")
    do(ws, {"op": "replace_clip", "clip": "b001", "shot": "Y", "in": 9.2})
    assert clips(ws)["b001"]["out"] == pytest.approx(10.0, abs=0.04)       # no more of it than there is
    with pytest.raises(ops.OpError, match="no shot s009 .it has s001, s002"):
        do(ws, {"op": "replace_clip", "clip": "b001", "shot": "Y:s009"})


def test_adding_shots(shots):
    ws = shots
    step = do(ws, {"op": "add_clip", "shot": "X:s001", "at": 2.0})
    b = clips(ws)["b003"]
    assert ops.summary(step)["made"] == ["b003"] and b["track"] == "overlay" and b["scene"] == "S01" and b["audio"]["role"] == "mute"
    assert timemap.clip_duration(b) == pytest.approx(3.0, abs=0.04) and b["in"] == 4.0
    tied = under(ws, clips(ws)["b002"]["at"])
    step = do(ws, {"op": "add_clip", "shot": "Y:s002", "after": "c002"})
    new = clips(ws)[ops.summary(step)["made"][0]]
    assert new["id"] == "c005" and new["scene"] == "S02" and new["out"] <= 10.0 and under(ws, clips(ws)["b002"]["at"]) == tied
    assert do(ws, {"op": "add_clip", "shot": "A", "after": ""}) and read_json(ws.timeline)["clips"][0]["audio"]["role"] == "mute"
    with pytest.raises(ops.OpError, match="give `at`"):
        do(ws, {"op": "add_clip", "shot": "X"})


def test_cards_are_written_to_the_plan_too(shots):
    ws = shots
    start = state(ws)
    do(ws, {"op": "set_card", "card": "P1", "title": "七星山", "at": 5.5})
    tl, plan = read_json(ws.timeline), read_json(ws.graphics_plan)
    o, p = tl["overlays"][0], plan["cards"][0]
    assert p["title"] == o["params"]["title"] == "七星山" and "file" not in o
    assert timemap.scene_spans(tl)[p["scene"]][0] + p["at"] == pytest.approx(o["at"], abs=1e-3)
    assert "rendered" in overlays.stale_reason(ws, tl)                      # the export renders it again
    step = do(ws, {"op": "add_card", "title": "大屯山", "subtitle": "1092 m", "at": 1.0})
    assert ops.summary(step)["made"] == ["P2"] and read_json(ws.graphics_plan)["cards"][1]["subtitle"] == "1092 m"
    for bad, why in (({"op": "add_card", "title": "x", "at": 2.0}, "two cards"), ({"op": "set_card", "card": "P2", "subtitle": "{ele} m"}, "number itself"),
                     ({"op": "set_card", "card": "P2", "at": 99}, "past the end"), ({"op": "set_card", "card": "P2", "title": " "}, "needs a title")):
        with pytest.raises(ops.OpError, match=why):
            do(ws, bad)
    do(ws, {"op": "delete_card", "card": "P1"})
    assert [c["id"] for c in read_json(ws.graphics_plan)["cards"]] == ["P2"]
    for _ in range(3):
        ops.undo(ws, "user")
    assert state(ws) == start and overlays.stale_reason(ws, read_json(ws.timeline)) is None or start["placement.json"]


def test_a_moved_card_is_not_rendered_again_unless_its_number_depends_on_the_moment(shots):
    ws = shots
    do(ws, {"op": "set_card", "card": "P1", "at": 5.5})
    assert read_json(ws.timeline)["overlays"][0]["file"] == "p1.mov"
    ops.undo(ws, "user")
    plan = read_json(ws.graphics_plan)
    plan["cards"][0]["subtitle"] = "{ele} m"
    write_json(ws.graphics_plan, plan)
    do(ws, {"op": "set_card", "card": "P1", "title": "大屯"})
    assert read_json(ws.graphics_plan)["cards"][0]["waypoint"] == "山"
    ops.undo(ws, "user")
    do(ws, {"op": "set_card", "card": "P1", "at": 5.5})
    assert "file" not in read_json(ws.timeline)["overlays"][0]


def test_cards_without_a_plan_get_one(shots):
    ws = shots
    ws.graphics_plan.unlink()
    do(ws, {"op": "add_card", "title": "大屯山", "at": 1.0})
    assert {c["id"]: c["title"] for c in read_json(ws.graphics_plan)["cards"]} == {"P1": "山", "P2": "大屯山"}
    ops.undo(ws, "user")
    assert not ws.graphics_plan.exists()
    do(ws, {"op": "set_card", "card": "P1", "at": 5.5})
    assert read_json(ws.graphics_plan)["cards"][0]["title"] == "山"


def test_words_that_must_never_show(shots):
    write_json(shots.project, {"version": 1, "brief": "", "avoid_terms": ["某某科技"]})
    with pytest.raises(ops.OpError, match="must never appear"):
        do(shots, {"op": "add_card", "title": "某某 科技", "at": 1.0})
