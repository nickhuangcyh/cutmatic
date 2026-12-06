import pytest
from editkit import timemap


def tl(clips):
    return timemap.normalize({"settings": {"width": 1920, "height": 1080, "fps": 30}, "clips": clips})


def test_normalize_sequential_and_duration():
    t = tl([
        {"id": "a", "media": "A", "in": 10, "out": 12},
        {"id": "b", "media": "B", "in": 0, "out": 3},
    ])
    assert [c["at"] for c in t["clips"]] == [0, 2]
    assert t["settings"]["duration"] == 5


def test_transition_overlaps_previous_clip():
    t = tl([
        {"id": "a", "media": "A", "in": 0, "out": 4},
        {"id": "b", "media": "B", "in": 0, "out": 4, "transition_in": {"type": "xfade", "duration": 0.5}},
    ])
    assert t["clips"][1]["at"] == 3.5
    assert t["settings"]["duration"] == 7.5


def test_speed_changes_duration():
    t = tl([{"id": "a", "media": "A", "in": 0, "out": 4, "speed": 2.0}])
    assert t["settings"]["duration"] == 2


def test_overlay_requires_at_and_extends_end():
    with pytest.raises(ValueError):
        tl([{"id": "o", "media": "B", "in": 0, "out": 2, "track": "overlay"}])
    t = tl([
        {"id": "a", "media": "A", "in": 0, "out": 3},
        {"id": "o", "media": "B", "in": 5, "out": 7, "track": "overlay", "at": 2},
    ])
    assert t["settings"]["duration"] == 4


def test_rejects_inverted_clip():
    with pytest.raises(ValueError):
        tl([{"id": "a", "media": "A", "in": 5, "out": 5}])


def test_source_to_output_and_back():
    t = tl([
        {"id": "a", "media": "A", "in": 10, "out": 12},
        {"id": "b", "media": "A", "in": 20, "out": 25},
    ])
    assert timemap.source_to_output(t, "A", 21) == [3.0]
    assert timemap.source_to_output(t, "A", 15) == []
    clip, src = timemap.output_to_source(t, 3.0)
    assert clip["id"] == "b" and src == 21


def test_overlay_is_muted_so_voice_maps_through():
    t = tl([
        {"id": "a", "media": "A", "in": 0, "out": 10},
        {"id": "o", "media": "B", "in": 0, "out": 3, "track": "overlay", "at": 2},
    ])
    assert timemap.source_to_output(t, "B", 1) == []
    assert timemap.source_to_output(t, "A", 3) == [3.0]


def test_j_cut_makes_audio_heard_early():
    t = tl([
        {"id": "a", "media": "A", "in": 0, "out": 5},
        {"id": "b", "media": "B", "in": 10, "out": 15, "audio": {"role": "voice", "j_cut": 1.0}},
    ])
    # source 9.5 of B is before its picture in-point but inside the J-cut window
    assert timemap.source_to_output(t, "B", 9.5) == [4.5]


def test_map_words_keeps_ids_and_drops_cut_words():
    t = tl([
        {"id": "a", "media": "A", "in": 1.0, "out": 3.0},
        {"id": "b", "media": "A", "in": 6.0, "out": 8.0},
    ])
    words = {"A": [
        {"id": "A:0", "start": 1.0, "end": 1.4, "text": "我們"},
        {"id": "A:1", "start": 2.9, "end": 3.5, "text": "到了"},   # mostly cut -> dropped
        {"id": "A:2", "start": 4.0, "end": 4.5, "text": "嗯"},     # outside -> dropped
        {"id": "A:3", "start": 6.2, "end": 6.8, "text": "京都"},
    ]}
    mapped = timemap.map_words(t, words)
    assert [w["id"] for w in mapped] == ["A:0", "A:3"]
    assert mapped[1]["out_start"] == pytest.approx(2.2)
    assert mapped[1]["clip"] == "b"


def test_recut_preserves_word_identity():
    words = {"A": [{"id": "A:7", "start": 6.2, "end": 6.8, "text": "伏見稻荷"}]}
    before = timemap.map_words(tl([{"id": "x", "media": "A", "in": 6, "out": 8}]), words)
    after = timemap.map_words(tl([
        {"id": "y", "media": "B", "in": 0, "out": 4},
        {"id": "x", "media": "A", "in": 6, "out": 8},
    ]), words)
    assert before[0]["id"] == after[0]["id"] == "A:7"
    assert after[0]["out_start"] == pytest.approx(before[0]["out_start"] + 4)


def test_cut_points():
    t = tl([
        {"id": "a", "media": "A", "in": 0, "out": 2},
        {"id": "b", "media": "B", "in": 0, "out": 3},
        {"id": "o", "media": "C", "in": 0, "out": 1, "track": "overlay", "at": 3},
    ])
    assert timemap.cut_points(t) == [2.0, 3.0, 4.0]


def test_picture_spans_overlay_and_gap():
    from editkit import timemap
    tl = {"settings": {"width": 1280, "height": 720, "fps": 30}, "clips": [
        {"id": "a", "media": "A", "in": 10.0, "out": 16.0},
        {"id": "b", "media": "B", "in": 0.0, "out": 4.0},
        {"id": "r", "media": "R", "in": 5.0, "out": 7.0, "track": "overlay", "at": 2.0},
        {"id": "late", "media": "R", "in": 0.0, "out": 1.0, "track": "overlay", "at": 11.0},
    ]}
    timemap.normalize(tl)
    spans = timemap.picture_spans(tl)
    got = [(s["clip"], s["start"], s["end"], s["src_in"]) for s in spans]
    assert got == [("a", 0.0, 2.0, 10.0), ("r", 2.0, 4.0, 5.0), ("a", 4.0, 6.0, 14.0),
                   ("b", 6.0, 10.0, 0.0), (None, 10.0, 11.0, 0.0), ("late", 11.0, 12.0, 0.0)]


def test_picture_spans_transition_incoming_wins():
    from editkit import timemap
    tl = {"settings": {}, "clips": [
        {"id": "a", "media": "A", "in": 0.0, "out": 4.0},
        {"id": "b", "media": "B", "in": 2.0, "out": 6.0, "transition_in": {"type": "xfade", "duration": 1.0}},
    ]}
    timemap.normalize(tl)
    got = [(s["clip"], s["start"], s["end"], s["src_in"]) for s in timemap.picture_spans(tl)]
    assert got == [("a", 0.0, 3.0, 0.0), ("b", 3.0, 7.0, 2.0)]


def test_scene_spans_cover_each_scenes_main_clips_only():
    tl = timemap.normalize({"clips": [
        {"id": "a", "scene": "S00", "media": "m", "in": 0, "out": 4},
        {"id": "b", "scene": "S01", "media": "m", "in": 10, "out": 16},
        {"id": "o", "scene": "S01", "track": "overlay", "media": "n", "in": 0, "out": 30, "at": 5},
        {"id": "c", "scene": "S01", "media": "m", "in": 20, "out": 23, "transition_in": {"type": "xfade", "duration": 1}},
    ]})
    assert timemap.scene_spans(tl) == {"S00": (0.0, 4.0), "S01": (4.0, 12.0)}
