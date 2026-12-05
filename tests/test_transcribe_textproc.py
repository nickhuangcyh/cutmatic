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


def test_fillers_and_stutter():
    s = {"text": "嗯 我 我 們 就是 這裡", "words": [{"text": t, "start": 0, "end": 0.1} for t in
                                               ["嗯", "我", "我", "們", "就是", "這裡"]]}
    textproc.flag_segments([s], "zh")
    assert s["words"][0].get("filler")           # 嗯
    assert s["words"][2].get("stutter")          # 我 我
    assert not s["words"][4].get("filler")       # 就是這裡 is not a filler
    assert set(s["flags"]) == {"filler", "stutter"}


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
