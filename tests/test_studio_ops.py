"""Edit commands (editkit.ops): one step is all or nothing, undo gives the files back exactly,
and nobody's later change is thrown away."""

import json
import subprocess
import sys
import threading
from pathlib import Path

import pytest

SHARED = Path(__file__).resolve().parent.parent / "shared" / "py"
sys.path.insert(0, str(SHARED))
pytest.importorskip("jieba")
from editkit import audio, cues, filelock, mixing, ops, timemap  # noqa: E402
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace  # noqa: E402

LINE_A, LINE_B = "今天要去大屯山竹峰", "天氣很好我們出發"


@pytest.fixture
def ws(tmp_path):
    ws = Workspace(tmp_path)

    def words(mid, text):
        return [{"id": f"{mid}:w{i:05d}", "start": 0.5 + 0.2 * i, "end": 0.7 + 0.2 * i, "text": ch, "prob": 0.9}
                for i, ch in enumerate(text)]
    for mid, text in (("A", LINE_A), ("B", LINE_B)):
        p = ws.analysis(mid) / "transcript.json"
        p.parent.mkdir(parents=True)
        p.write_text(json.dumps({"segments": [{"id": f"{mid}:s0", "words": words(mid, text)}]}), encoding="utf-8")
    write_json(ws.timeline, {
        "version": 1, "revision": 3, "settings": {"width": 1920, "height": 1080, "fps": 30},
        "lock": {"picture": True, "captions": True}, "scenes": [{"id": "S01", "title": "x"}],
        "clips": [{"id": "c001", "scene": "S01", "media": "A", "in": 0, "out": 3, "audio": {"role": "voice"}},
                  {"id": "c002", "scene": "S01", "media": "B", "in": 0, "out": 3, "audio": {"role": "voice", "gain_db": 4}}],
        "music": [{"block": "M1", "track": ".edit/music/a.wav", "at": 0.0, "gain_db": 0.0},
                  {"block": "M2", "track": ".edit/music/b.wav", "at": 3.0, "gain_db": 0.0}]}, schema="timeline")
    write_json(ws.music_plan, {"version": 1, "blocks": [{"id": "M1", "scenes": ["S01"]}, {"id": "M2", "scenes": ["S01"]}]})
    cues.rebuild(ws, timemap.normalize(read_json(ws.timeline)))
    return ws


def files(ws):
    skip = ('"built_at"', '"build_id"')
    out = {}
    for p in (ws.timeline, ws.music_plan, cues.corrections_path(ws), ws.captions_dir / "cues.json", ws.captions_dir / "captions.srt"):
        out[p.name] = "\n".join(x for x in p.read_text(encoding="utf-8").splitlines() if not x.strip().startswith(skip)) \
            if p.exists() else None
    return out


def lines(ws):
    return {c["id"]: c["text"] for c in read_json(ws.captions_dir / "cues.json")["cues"]}


EVERY = [
    [{"op": "set_mix", "music_up_db": 8, "duck_db": 22}],
    [{"op": "set_mix", "voice": "strong"}],
    [{"op": "set_clip_audio", "clip": "c002", "gain_db": -3}],
    [{"op": "set_clip_audio", "clip": "c001", "role": "mute"}],
    [{"op": "set_music_gain", "block": "M2", "gain_db": -6}],
    [{"op": "set_caption", "id": "k0001", "text": "今天要去大屯山主峰"}],
    [{"op": "set_caption", "id": "k0001", "text": "今天要去 / 大屯山主峰"}],
    [{"op": "set_caption", "id": "k0002", "text": ""}],
    [{"op": "set_mix", "ambience_db": 20}, {"op": "set_caption", "id": "k0002", "text": "天氣很好 出發！"}],
]


@pytest.mark.parametrize("step", EVERY, ids=lambda s: "+".join(o["op"] for o in s))
def test_every_command_undoes_and_redoes_exactly(ws, step):
    before = files(ws)
    entry = ops.apply(ws, step, by="user")
    after = files(ws)
    assert entry["n"] == 1 and after != before
    ops.undo(ws, "agent")
    assert files(ws) == before
    ops.redo(ws, "user")
    assert files(ws) == after


def test_a_long_history_walks_back_step_by_step(ws):
    seen = [files(ws)]
    for step in [*EVERY[:3], *EVERY[4:7]]:
        ops.apply(ws, step, by="agent")
        seen.append(files(ws))
    for want in reversed(seen[:-1]):
        ops.undo(ws, "user")
        assert files(ws) == want
    with pytest.raises(ops.OpError, match="nothing to undo"):
        ops.undo(ws, "user")
    ops.redo(ws, "user")
    assert files(ws) == seen[1]
    ops.apply(ws, EVERY[4], by="user")                  # a new step ends the redo line
    with pytest.raises(ops.OpError, match="nothing to redo"):
        ops.redo(ws, "user")


def test_a_step_is_all_or_nothing(ws):
    before = files(ws)
    for bad, why in (({"op": "set_clip_audio", "clip": "c999", "gain_db": 1}, "no clip c999"),
                     ({"op": "set_mix", "duck_db": 200}, "maximum"), ({"op": "set_mix", "duck": 20}, "set_mix"),
                     ({"op": "rm -rf"}, "unknown command"), ({"op": "set_caption", "id": "k0099", "text": "x"}, "no caption"),
                     ({"op": "set_music_gain", "block": "M9", "gain_db": 1}, "no music block")):
        with pytest.raises(ops.OpError, match=why):
            ops.apply(ws, [{"op": "set_mix", "duck_db": 25}, bad], by="agent")
        assert files(ws) == before and ops.log(ws) == []


def test_nothing_changed_is_no_step(ws):
    assert ops.apply(ws, [{"op": "set_clip_audio", "clip": "c002", "gain_db": 4, "role": "voice"}], by="user") is None
    assert ops.apply(ws, [{"op": "set_caption", "id": "k0001", "text": lines(ws)["k0001"]}], by="user") is None


def test_undo_never_throws_away_a_later_change_made_elsewhere(ws):
    ops.apply(ws, [{"op": "set_mix", "duck_db": 20}], by="user")
    ops.apply(ws, [{"op": "set_music_gain", "block": "M1", "gain_db": -2}], by="user")
    tl = read_json(ws.timeline)
    tl["music"][0]["gain_db"] = -9                       # another program
    tl["clips"][0]["reason"] = "kept"
    write_json(ws.timeline, tl)
    with pytest.raises(ops.OpError, match="changed again"):
        ops.undo(ws, "user")
    assert read_json(ws.timeline)["music"][0]["gain_db"] == -9
    ops.undo(ws, "user")                                 # the step before it still can
    tl = read_json(ws.timeline)
    assert "mix" not in tl and tl["clips"][0]["reason"] == "kept" and tl["music"][0]["gain_db"] == -9


def test_two_captions_in_one_step_and_a_fix_inside_a_split(ws):
    ops.apply(ws, [{"op": "set_caption", "id": "k0001", "text": "今天要去 / 大屯山竹峰"}], by="agent")
    got = lines(ws)
    second = next(k for k, v in got.items() if v == "大屯山竹峰")
    ops.apply(ws, [{"op": "set_caption", "id": second, "text": "大屯山主峰"},
                   {"op": "set_caption", "id": "k0002", "text": "天氣很好"}], by="user")
    assert lines(ws) == {"k0001": "今天要去", second: "大屯山主峰", "k0002": "天氣很好"}


def test_edited_review_is_not_overwritten(ws):
    p = ws.captions_dir / "review.md"
    p.write_text(p.read_text(encoding="utf-8").replace("竹峰", "主峰"), encoding="utf-8")
    with pytest.raises(ops.OpError, match="review.md"):
        ops.apply(ws, [{"op": "set_caption", "id": "k0002", "text": "天氣很好"}], by="user")
    ops.apply(ws, [{"op": "set_mix", "duck_db": 20}], by="user")        # levels do not touch it
    assert "主峰" in p.read_text(encoding="utf-8")


def test_levels_reach_the_mix_and_its_key(ws):
    tl = read_json(ws.timeline)
    key = audio.audio_key(tl)
    ops.apply(ws, [{"op": "set_mix", "duck_db": 24}], by="user")
    now = read_json(ws.timeline)
    assert audio.audio_key(now) != key and now["revision"] == 3          # the picture is the same version
    v, src = mixing.resolve_settings({}, {"duck_db": 20.0, "source": {"duck_db": "video"}}, {"duck_db": 22.0}, now["mix"])
    assert (v["duck"], src["duck"]) == (24.0, "video")
    assert mixing.resolve_settings({"duck": 10.0}, {}, {}, now["mix"])[0]["duck"] == 10.0
    ops.apply(ws, [{"op": "set_mix", "duck_db": None}], by="user")
    assert audio.audio_key(read_json(ws.timeline)) == key


def test_user_and_agent_at_the_same_time_both_count(ws):
    def many(clip, by):
        for g in range(1, 9):
            ops.apply(ws, [{"op": "set_clip_audio", "clip": clip, "gain_db": -g}], by=by)
    ts = [threading.Thread(target=many, args=a) for a in (("c001", "user"), ("c002", "agent"))]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert [c["audio"]["gain_db"] for c in read_json(ws.timeline)["clips"]] == [-8, -8]
    assert [e["n"] for e in ops.log(ws)] == list(range(1, 17))


def test_the_lock_holds_across_programs(ws):
    code = (f"import sys,time; sys.path.insert(0,{str(SHARED)!r})\nfrom editkit.filelock import editing\n"
            f"from editkit.paths import Workspace\nwith editing(Workspace({str(ws.root)!r})): print('in',flush=True); time.sleep(1.5)")
    p = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True)
    p.stdout.readline()
    with pytest.raises(filelock.Busy), filelock.editing(ws, wait=0.2):
        pass
    p.wait()
    with filelock.editing(ws, wait=0.2):
        pass


def test_a_log_line_cut_short_is_skipped(ws):
    ops.apply(ws, [{"op": "set_mix", "duck_db": 20}], by="user")
    with open(ops.log_path(ws), "a", encoding="utf-8") as f:
        f.write('{"n": 2, "by": "us\n')
    ops.apply(ws, [{"op": "set_mix", "duck_db": 21}], by="user")
    ops.undo(ws, "user")
    assert read_json(ws.timeline)["mix"] == {"duck_db": 20}


def test_muting_a_clip_takes_its_captions_and_undo_brings_them_back(ws):
    before = lines(ws)
    ops.apply(ws, [{"op": "set_clip_audio", "clip": "c001", "role": "mute"}], by="user")
    assert list(lines(ws)) == ["k0002"]
    ops.undo(ws, "user")
    assert lines(ws) == before
