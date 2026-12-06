import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "media" / "video-transcribe" / "scripts"))
textproc = pytest.importorskip("textproc")
pytest.importorskip("opencc")


def test_traditional_keeps_word_count_and_prefers_tai():
    words = ["台北", "大纵走", "软件", "很", "好用"]
    out = textproc.to_traditional(words)
    assert len(out) == len(words)
    assert out[0] == "台北"            # everyday 台, not formal 臺
    assert out[1] == "大縱走"
    assert out[2] == "軟體"            # vocabulary conversion (s2twp)


def test_glossary_spelling_wins():
    out = textproc.to_traditional(["后山", "步道"], terms=["后山"])
    assert out[0] == "后山"


def test_zh_punct_only_next_to_chinese():
    assert textproc.zh_punct(["好,", "我們走"]) == ["好，", "我們走"]
    assert textproc.zh_punct(["1,000", "m"]) == ["1,000", "m"]


def seg(text, probs, **kw):
    return {"text": text, "words": [{"text": t, "start": i * 0.3, "end": i * 0.3 + 0.25, "prob": p}
                                    for i, (t, p) in enumerate(zip(text.split() or [text], probs))], **kw}


def test_hallucinations():
    assert textproc.is_hallucination(seg("字幕由Amara.org社區提供", [0.9]))
    assert textproc.is_hallucination(seg("Thank you.", [0.05, 1.0]))           # stock phrase, low confidence
    assert not textproc.is_hallucination(seg("Thank you.", [0.9, 0.95]))       # clearly said
    assert textproc.is_hallucination(seg("analyzeSlashana Goklas", [0.2, 0.3]), expect_cjk=True)
    assert not textproc.is_hallucination(seg("OK 我們走", [0.9, 0.9]), expect_cjk=True)


def _words(spec):
    """spec: (text, start, end) -> transcript words."""
    return [{"text": t, "start": a, "end": b} for t, a, b in spec]


def test_fillers_and_stutter():
    s = {"text": "嗯 我 我 們 就是 這裡", "words": _words([("嗯", 0, .2), ("我", .5, .6), ("我", .9, 1.0),
                                                     ("們", 1.0, 1.1), ("就是", 1.2, 1.5), ("這裡", 1.5, 1.8)])}
    textproc.flag_segments([s], "zh")
    assert s["words"][0].get("filler")           # 嗯
    assert s["words"][2].get("stutter")          # 我… 我們 (a restart after a gap)
    assert not s["words"][4].get("filler")       # 就是這裡 is not a filler
    assert set(s["flags"]) == {"filler", "stutter"}


def test_sentence_particles_stay_unless_they_are_a_hesitation():
    s = {"text": "這邊超陡啊", "words": _words([("這邊", 0, .3), ("超", .3, .5), ("陡", .5, .7), ("啊", .7, .9)])}
    alone = {"text": "啊", "words": _words([("啊", 0, .4)])}
    opener = {"text": "啊 我忘了", "words": _words([("啊", 0, .3), ("我", .8, .9), ("忘了", .9, 1.2)])}
    said = {"text": "喔好", "words": _words([("喔", 0, .2), ("好", .25, .4)])}
    that = {"text": "那個步道", "words": _words([("那個", 0, .3), ("步道", .3, .6)])}
    textproc.flag_segments([s, alone, opener, said, that], "zh")
    assert not s["words"][3].get("filler") and "flags" not in s
    assert alone["words"][0].get("filler") and opener["words"][0].get("filler")
    assert not said["words"][0].get("filler") and not that["words"][0].get("filler")


def test_repeated_characters_in_one_breath_are_words_not_stutters():
    walk = {"text": "散步步道", "words": _words([("散", 0, .2), ("步", .2, .4), ("步", .4, .6), ("道", .6, .8)])}
    again = {"text": "繼續走走到", "words": _words([("繼續", 0, .4), ("走", .4, .6), ("走", .6, .8), ("到", .8, 1)])}
    three = {"text": "我我我們", "words": _words([("我", 0, .1), ("我", .1, .2), ("我", .2, .3), ("們", .3, .4)])}
    en = {"text": "the the road", "words": _words([("the", 0, .1), ("the", .1, .2), ("road", .2, .5)])}
    textproc.flag_segments([walk, again, three, en], "zh")
    assert "flags" not in walk and "flags" not in again
    assert three["words"][1].get("stutter") and three["words"][2].get("stutter")
    assert en["words"][1].get("stutter")


def test_retake_keeps_last_take():
    segs = [{"id": "a", "text": "今天我們要去爬七星山", "abs_start": 0.0},
            {"id": "b", "text": "好那我們出發", "abs_start": 10.0},
            {"id": "c", "text": "今天我們要去爬七星山，天氣很好", "abs_start": 30.0}]
    textproc.flag_retakes(segs)
    assert segs[0]["retake_of"] == "c" and "retake_candidate" in segs[0]["flags"]
    assert "retake_of" not in segs[2]


def test_resegment_on_punctuation_pause_and_length():
    def w(t, s, e):
        return {"text": t, "start": s, "end": e}
    words = [w("好，", 0, 0.3), w("出發了。", 0.3, 0.9), w("這裡", 1.0, 1.4), w("很美", 1.4, 1.8),
             w("然後", 3.0, 3.3), w("繼續", 3.3, 3.6)]
    groups = textproc.resegment(words)
    assert [[x["text"] for x in g] for g in groups] == [["好，", "出發了。"], ["這裡", "很美"], ["然後", "繼續"]]
    long_words = [w(f"字{i}，" if i % 5 == 4 else f"字{i}", i * 0.5, i * 0.5 + 0.45) for i in range(40)]
    assert all(g[-1]["end"] - g[0]["start"] <= 15.5 for g in textproc.resegment(long_words))
