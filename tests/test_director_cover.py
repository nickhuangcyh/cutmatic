"""vlog-director build.py: `cover` (B-roll hides the speaker), `at_word` (B-roll on a word), repeated lines."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "media" / "vlog-director" / "scripts"))
build = pytest.importorskip("build")


def W(media, i, s, e, t, **kw):
    return {"id": f"{media}:w{i:05d}", "start": s, "end": e, "text": t, **kw}


class FakeFootage:
    """VO: a 10 s voiceover line, one word per second ("我們 在 車上 吃 便利 商店 的 泡芙 很 好吃").
    Shots: B (0-4 s), C (0-6 s, then C:s002 6-12 s follows on), D (0-2 s, nothing after it)."""

    def __init__(self, talk=None):
        texts = ["我們", "在", "車上", "吃", "便利", "商店", "的", "泡芙", "很", "好吃"]
        words = [W("VO", i, 0.2 + i, 0.2 + i + 0.7, t) for i, t in enumerate(texts)]
        self.sentences = {"VO:s0000": {"id": "VO:s0000", "media": "VO", "start": 0.2, "end": 9.9,
                                       "text": "".join(texts), "words": words}}
        self.words = {"VO": words}
        self.media = {"VO": {"duration": 12.0}, "B": {"duration": 4.0}, "C": {"duration": 12.0},
                      "D": {"duration": 2.0}}
        self.shots = {"B:s001": {"id": "B:s001", "media": "B", "start": 0.0, "end": 4.0},
                      "C:s001": {"id": "C:s001", "media": "C", "start": 0.0, "end": 6.0},
                      "C:s002": {"id": "C:s002", "media": "C", "start": 6.0, "end": 12.0},
                      "D:s001": {"id": "D:s001", "media": "D", "start": 0.0, "end": 2.0}}
        self.quality, self.describe, self.project, self.assets = {}, {}, {}, {}
        self.playable = dict(self.media)
        for mid, lines in (talk or {}).items():          # extra talking clips: {media: [sentence text, …]}
            ws, t = [], 0.0
            for k, line in enumerate(lines):
                seg_words = []
                for ch in line:
                    seg_words.append(W(mid, len(ws), t, t + 0.2, ch))
                    ws.append(seg_words[-1])
                    t += 0.25
                self.sentences[f"{mid}:s{k:04d}"] = {"id": f"{mid}:s{k:04d}", "media": mid, "start": seg_words[0]["start"],
                                                     "end": seg_words[-1]["end"], "text": line, "words": seg_words}
                t += 3.0
            self.words[mid] = ws
            self.media[mid] = {"duration": t + 1}
        self.playable = dict(self.media)

    def resolve(self, ref):
        return ref

    def sid(self, ref):
        return ref

    def usable(self, sid):
        return True


def build_one(fx, item):
    cut = {"scenes": [{"id": "S01", "title": "t", "items": [item]}]}
    build.assign_ids(cut)
    body, warnings = build.compile_cut(fx, cut)
    return {c["id"]: c for c in body["clips"]}, warnings


def item_span(clips):
    main = clips["c001"]
    return main["at"], main["at"] + main["out"] - main["in"]


def visible_speaker(clips):
    """Seconds of the item where no B-roll is on top."""
    start, end = item_span(clips)
    over = sorted((c["at"], c["at"] + c["out"] - c["in"]) for c in clips.values() if c.get("track") == "overlay")
    t, shown = start, 0.0
    for a, b in over:
        shown += max(0.0, a - t)
        t = max(t, b)
    return shown + max(0.0, end - t)


def test_cover_closes_small_gaps_and_stretches_the_last_shot_to_the_end():
    fx = FakeFootage()
    clips, warnings = build_one(fx, {"say": ["VO:s0000"], "cover": True, "broll": [
        {"shot": "C:s001", "at": 0.15, "len": 3.0},       # 0.15 s late: pulled back to the start
        {"shot": "B:s001", "at": 3.3, "len": 3.0},        # 0.15 s gap after the first: closed
        {"shot": "C:s001", "at": 6.3, "in": 0.0, "out": 2.0},   # ends 1.6 s early: stretched to the end
    ]})
    start, end = item_span(clips)
    assert clips["b001"]["at"] == pytest.approx(start)
    assert visible_speaker(clips) == pytest.approx(0.0, abs=1e-6)
    assert clips["b003"]["at"] + clips["b003"]["out"] - clips["b003"]["in"] == pytest.approx(end)
    assert not [w for w in warnings if "speaker shows" in w]


def test_cover_runs_into_the_next_shot_of_the_same_clip_and_warns_when_nothing_is_left():
    fx = FakeFootage()
    clips, _ = build_one(fx, {"say": ["VO:s0000"], "cover": True,
                              "broll": [{"shot": "C:s001", "at": 0.0, "in": 2.0, "out": 6.0}]})
    assert clips["b001"]["out"] > 6.0                    # went on into C:s002, which follows directly
    assert visible_speaker(clips) == pytest.approx(0.0, abs=1e-6)

    clips, warnings = build_one(fx, {"say": ["VO:s0000"], "cover": True, "broll": [
        {"shot": "D:s001", "at": 0.0, "len": 2.0},        # D is only 2 s long: can't reach the end
        {"shot": "B:s001", "at": 5.0, "len": 0.3}]})      # too short: skipped
    assert any("too close to the end" in w and "cover stretches" in w for w in warnings)
    shown = [w for w in warnings if "of the speaker shows at" in w]
    assert shown and shown[-1].startswith("c001:") and "end of the item" in shown[-1]


def test_cover_warns_with_the_output_timecode_of_a_big_gap():
    fx = FakeFootage()
    _, warnings = build_one(fx, {"say": ["VO:s0000"], "cover": True, "broll": [
        {"shot": "B:s001", "at": 0.0, "len": 2.0}, {"shot": "C:s001", "at": 3.0, "len": 6.9}]})
    gap = [w for w in warnings if "speaker shows" in w]
    assert len(gap) == 1 and "c001: 1.0 s of the speaker shows at 00:02.0" in gap[0]


def test_without_cover_only_a_flash_short_gap_is_closed():
    fx = FakeFootage()
    clips, warnings = build_one(fx, {"say": ["VO:s0000"], "broll": [
        {"shot": "B:s001", "at": 0.0, "len": 2.0}, {"shot": "C:s001", "at": 2.04, "len": 2.0},
        {"shot": "D:s001", "at": 5.0, "len": 1.0}]})
    assert clips["b001"]["out"] - clips["b001"]["in"] == pytest.approx(2.04)   # one-frame flash closed
    assert clips["b002"]["out"] - clips["b002"]["in"] == pytest.approx(2.0)    # a real gap is left alone
    assert not [w for w in warnings if "speaker shows" in w]


def test_at_word_puts_the_broll_where_the_word_is_said():
    fx = FakeFootage()
    clips, warnings = build_one(fx, {"say": ["VO:s0000"], "broll": [
        {"shot": "B:s001", "at_word": "泡芙", "len": 1.5},
        {"shot": "D:s001", "at_word": "VO:w00004", "len": 1.0},      # 便利
        {"shot": "C:s001", "at_word": "麥茶", "at": 1.0, "len": 1.0}]})
    start, _ = item_span(clips)
    pao = fx.words["VO"][7]
    assert clips["b001"]["at"] == pytest.approx(start + pao["start"] - clips["c001"]["in"] - build.WORD_LEAD)
    assert clips["b002"]["at"] == pytest.approx(start + fx.words["VO"][4]["start"] - clips["c001"]["in"] - build.WORD_LEAD)
    assert clips["b003"]["at"] == pytest.approx(start + 1.0)              # not heard: falls back to `at`
    assert any(w.startswith("b003: at_word “麥茶” is not heard in c001") for w in warnings)


def test_at_word_follows_the_word_after_a_dropped_word():
    fx = FakeFootage()
    clips, _ = build_one(fx, {"say": ["VO:s0000"], "drop_words": ["VO:w00003", "VO:w00004"],
                              "broll": [{"shot": "B:s001", "at_word": "泡芙", "len": 1.0}]})
    later = [c for k, c in clips.items() if k.startswith("c001-")][0]   # the piece after the jump cut
    want = later["at"] + fx.words["VO"][7]["start"] - later["in"] - build.WORD_LEAD
    assert clips["b001"]["at"] == pytest.approx(want)


def test_repeated_self_introduction_is_flagged_once_with_every_place():
    fx = FakeFootage(talk={
        "A": ["大家好我是小明今天要去機場"], "M": ["大家好我是小明現在在飯店"], "N": ["大家好我是小明我們出發"],
        "P": ["這間飯店整體體驗起來是還蠻不錯的"], "Q": ["我覺得整體體驗起來是還蠻不錯的"],
        "R": ["給大家看一下這個"], "T": ["給大家看一下那邊"], "U": ["大家好我是小明"]})
    cut = {"scenes": [
        {"id": "S00", "title": "預告", "items": [{"say": ["U:s0000"]}]},
        {"id": "S01", "title": "t", "items": [{"say": [f"{m}:s0000"]} for m in "AMNPQRT"]}]}
    build.assign_ids(cut)
    _, warnings = build.compile_cut(fx, cut)
    rep = [w for w in warnings if w.startswith("repeated line")]
    intro = [w for w in rep if "大家好我是小明" in w]
    assert len(intro) == 1 and all(i in intro[0] for i in ("c002", "c003", "c004"))
    assert "c001" not in intro[0]                                   # the teaser may reuse a line
    assert any("整體體驗起來是還蠻不錯的" in w and "c005" in w and "c006" in w for w in rep)
    assert not any("給大家看一下" in w for w in rep)                  # a common phrase, not a repeat
    assert len(rep) == 2


def test_repeated_lines_ignores_short_shared_bits():
    words = lambda s: [{"text": ch} for ch in s]  # noqa: E731
    assert build.repeated_lines([("c001", "S01", 0.0, words("今天天氣很好")), ("c002", "S01", 5.0, words("明天天氣很好"))]) == []
    two = build.repeated_lines([("c001", "S01", 0.0, [{"text": w} for w in "we are going to the lake".split()]),
                                ("c002", "S02", 9.0, [{"text": w} for w in "now we are going to see".split()])])
    assert len(two) == 1 and "we are going to" in two[0]


def test_place_names_said_again_are_not_repeated_lines():
    words = lambda s: [{"text": ch} for ch in s]  # noqa: E731
    items = [("c001", "S01", 0.0, words("我們走石門古道上觀景平台")), ("c002", "S02", 60.0, words("石門古道上觀景平台到了"))]
    assert build.repeated_lines(items)
    assert build.repeated_lines(items, ["石門古道", "觀景平台"]) == []
    again = [("c001", "S01", 0.0, words("石門古道真的非常非常難走")), ("c002", "S02", 9.0, words("石門古道真的非常非常難走"))]
    assert build.repeated_lines(again, ["石門古道"])
