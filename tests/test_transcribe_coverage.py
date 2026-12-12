"""Coverage check (re-run with the bigger model) and hand-added lines (patch.py) of video-transcribe."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "media" / "video-transcribe" / "scripts"))
pytest.importorskip("opencc")
transcribe = pytest.importorskip("transcribe")
patch = pytest.importorskip("patch")
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace  # noqa: E402

MEDIA = "DJI_0113"


def seg(words, sid="s0000"):
    """words: (start, end) pairs -> a transcript segment."""
    return {"id": f"{MEDIA}:{sid}", "start": words[0][0], "end": words[-1][1], "text": "x" * len(words),
            "words": [{"id": f"{MEDIA}:w{i:05d}", "start": a, "end": b, "text": "x"} for i, (a, b) in enumerate(words)]}


# ---- coverage maths -------------------------------------------------------------------------------

def test_word_spans_bridge_short_pauses_only():
    spans = transcribe.word_spans([seg([(0.0, 0.2), (0.4, 0.6), (1.5, 1.8)])])
    assert spans == [[0.0, 0.6], [1.5, 1.8]]


def test_coverage_is_share_of_detected_speech():
    speech = [[0.0, 2.0], [3.0, 5.0]]
    assert transcribe.coverage([seg([(0.0, 2.0), (3.0, 5.0)])], speech) == 1.0
    assert transcribe.coverage([seg([(0.0, 1.0)])], speech) == 0.25
    assert transcribe.coverage([], speech) == 0.0
    assert transcribe.coverage([], []) is None          # no voice: nothing to judge
    # words outside detected voice don't count
    assert transcribe.coverage([seg([(2.0, 3.0)])], speech) == 0.0


def test_needs_fallback_threshold_and_minimum_speech():
    long = [[0.0, 5.0]]
    assert transcribe.needs_fallback(transcribe.COVERAGE_MIN - 0.01, long)
    assert not transcribe.needs_fallback(transcribe.COVERAGE_MIN, long)
    assert not transcribe.needs_fallback(0.1, [[0.0, 1.0]])   # too little voice to judge
    assert not transcribe.needs_fallback(None, [])


# ---- fallback with mocked backends ----------------------------------------------------------------

class FakeBackend:
    name = "fake"
    fallback_model = "big"

    def __init__(self, model=None, words=None):
        self.model = model or "small"
        self.words = words if words is not None else ([(0.0, 1.0)] if self.model == "small" else [(0.0, 4.0)])

    def available(self):
        return True, "ok"

    def transcribe(self, wav, language, prompt):
        ws = [{"start": a, "end": b, "text": "好", "prob": 0.9} for a, b in self.words]
        return [{"start": ws[0]["start"], "end": ws[-1]["end"], "text": "好" * len(ws), "words": ws,
                 "avg_logprob": -0.2, "no_speech_prob": 0.01}], "zh"


def test_bigger_backend_same_type_or_none():
    big = transcribe.bigger_backend(FakeBackend())
    assert isinstance(big, FakeBackend) and big.model == "big"
    assert transcribe.bigger_backend(FakeBackend(model="big")) is None


def test_every_real_backend_names_a_bigger_model():
    import backends
    for key in backends.BACKENDS:
        cls = type(backends.load(key))
        assert cls.fallback_model and cls.fallback_model != cls().model


def test_pick_keeps_higher_coverage():
    first, better, worse = {"model": "small", "coverage": 0.3}, {"model": "big", "coverage": 0.9}, {"model": "big", "coverage": 0.2}
    res, info = transcribe.pick(first, better, "big")
    assert res is better and info["kept"] == "retry"
    assert info["first_coverage"] == 0.3 and info["retry_coverage"] == 0.9
    res, info = transcribe.pick(first, worse, "big")
    assert res is first and info["kept"] == "first"
    res, info = transcribe.pick(first, None, "big", "out of memory")
    assert res is first and info["error"] == "out of memory" and info["retry_coverage"] is None


def make_ws(tmp_path):
    ws = Workspace(tmp_path)
    write_json(ws.media_index, {"version": 1, "media": [
        {"id": MEDIA, "path": "DJI_0113.MP4", "kind": "video", "duration": 10.0, "audio": True}]})
    return ws


def test_rerun_low_coverage_writes_better_result(tmp_path):
    ws = make_ws(tmp_path)
    m = read_json(ws.media_index)["media"][0]
    speech = [[0.0, 4.0]]
    small = FakeBackend()
    first = transcribe.run_clip(small, m, tmp_path / "a.wav", speech, "zh", "", "zh-Hant", [])
    assert first["coverage"] == 0.25 and transcribe.needs_fallback(first["coverage"], speech)
    reran = transcribe.rerun_low_coverage(ws, [(m, tmp_path / "a.wav", speech, first)], small,
                                          "zh", "", "zh-Hant", [], "sig")
    doc = read_json(ws.analysis(MEDIA) / "transcript.json", schema="transcript")
    assert doc["model"] == "big" and doc["coverage"] == 1.0
    assert doc["fallback"] == {"first_model": "small", "first_coverage": 0.25, "retry_model": "big",
                               "retry_coverage": 1.0, "kept": "retry"}
    assert reran[0][0] == MEDIA


# ---- patch.py: hand-added lines -------------------------------------------------------------------

def test_split_words():
    assert patch.split_words("在這邊躲雨") == ["在", "這", "邊", "躲", "雨"]
    assert patch.split_words("drink some water.") == ["drink", "some", "water."]
    assert patch.split_words("OK，我們走！") == ["OK，", "我", "們", "走！"]


def test_parse_span():
    assert patch.parse_span("1.0-2.6") == (1.0, 2.6)
    with pytest.raises(ValueError):
        patch.parse_span("2.6-1.0")


def transcript_doc():
    return {"version": 1, "media": MEDIA, "language": "zh", "backend": "fake", "model": "small",
            "segments": [seg([(0.0, 0.5)], "s0000"), seg([(3.0, 3.5)], "s0001")], "dropped": []}


def test_add_orders_ids_and_validates(tmp_path):
    ws = make_ws(tmp_path)
    path = ws.analysis(MEDIA) / "transcript.json"
    doc = transcript_doc()
    s = patch.add_line(doc, 1.0, 2.6, "在這邊躲雨")
    assert [x["id"] for x in doc["segments"]] == [f"{MEDIA}:s0000", f"{MEDIA}:s9000", f"{MEDIA}:s0001"]
    assert s["added_by"] == "user-confirmed" and s["text"] == "在這邊躲雨"
    assert [w["id"] for w in s["words"]] == [f"{MEDIA}:w{n}" for n in range(90000, 90005)]
    assert s["words"][0]["start"] == 1.0 and s["words"][-1]["end"] == 2.6
    assert all(abs((w["end"] - w["start"]) - 0.32) < 1e-6 for w in s["words"])
    s2 = patch.add_line(doc, 0.0, 0.6, "補充水分")
    assert s2["id"].endswith(":s9001") and s2["words"][0]["id"].endswith(":w90005")
    assert [x["id"][-5:] for x in doc["segments"]] == ["s0000", "s9001", "s9000", "s0001"]
    patch.save(path, doc)
    read_json(path, schema="transcript")
    txt = (path.with_name("transcript.txt")).read_text(encoding="utf-8")
    assert "[00:01.0-00:02.6] 在這邊躲雨" in txt and "補充水分" in txt


def test_remove_only_added_lines():
    doc = transcript_doc()
    patch.add_line(doc, 1.0, 2.6, "在這邊躲雨")
    with pytest.raises(ValueError):
        patch.remove_line(doc, "s0000")
    with pytest.raises(LookupError):
        patch.remove_line(doc, "s9999")
    patch.remove_line(doc, "s9000")
    assert [x["id"] for x in doc["segments"]] == [f"{MEDIA}:s0000", f"{MEDIA}:s0001"]


def test_resolve_media_by_file_name(tmp_path):
    ws = make_ws(tmp_path)
    assert patch.resolve_media(ws, "DJI_0113.MP4") == (MEDIA, 10.0)
    assert patch.resolve_media(ws, "dji_0113") == (MEDIA, 10.0)
    with pytest.raises(LookupError):
        patch.resolve_media(ws, "nope")


def test_retranscribe_keeps_added_lines(tmp_path):
    ws = make_ws(tmp_path)
    m = read_json(ws.media_index)["media"][0]
    path = ws.analysis(MEDIA) / "transcript.json"
    doc = transcript_doc()
    patch.add_line(doc, 6.0, 7.0, "躲雨")
    patch.save(path, doc)
    res = transcribe.run_clip(FakeBackend(), m, tmp_path / "a.wav", [[0.0, 1.0]], "zh", "", "zh-Hant", [])
    transcribe.write_doc(ws, m, res, [[0.0, 1.0]], "fake", "", "sig")
    out = json.loads(path.read_text(encoding="utf-8"))
    assert [s.get("added_by") for s in out["segments"]] == [None, "user-confirmed"]
    assert out["segments"][1]["words"][0]["id"] == f"{MEDIA}:w90000"
