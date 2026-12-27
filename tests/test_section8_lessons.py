"""What an edit of a night ride taught: names that match nothing must stop, a replaced file must not
keep its old proxy or audio, a dark scene is not log, a card must not cover a face, and the person's
best moment is searched in all the footage."""

import importlib
import os
import sys
import types
from datetime import UTC, datetime
from pathlib import Path

import pytest

MEDIA_DIR = Path(__file__).resolve().parent.parent / "skills" / "media"
sys.path.insert(0, str(MEDIA_DIR.parent.parent / "shared" / "py"))
from editkit import channel, ffmpeg  # noqa: E402
from editkit.jsonio import write_json  # noqa: E402
from editkit.paths import Workspace, pick_media  # noqa: E402

FF = ffmpeg.find("ffmpeg")
needs_ffmpeg = pytest.mark.skipif(not FF, reason="needs ffmpeg")


def script(skill: str, name: str):
    sys.path.insert(0, str(MEDIA_DIR / skill / "scripts"))
    return importlib.import_module(name)


# ---------------------------------------------------------------- shared

CLIPS = [{"id": "DJI_20261224142730_0019_D", "path": "DJI_20261224142730_0019_D.MP4"},
         {"id": "DJI_20261224180030_0106_D", "path": "DJI_20261224180030_0106_D.MP4"},
         {"id": "VO01", "path": "voiceover/VO01.m4a"}]


@pytest.mark.parametrize("name, want", [("DJI_0106", 1), ("DJI_20261224180030_0106_D", 1), ("vo01.M4A", 2),
                                        ("DJI_20261224142730_0019_D.MP4", 0)])
def test_media_by_id_short_id_or_file_name(name, want):
    assert pick_media(CLIPS, [name]) == [CLIPS[want]]


def test_media_that_matches_nothing_stops_the_run():
    assert pick_media(CLIPS, None) == CLIPS
    with pytest.raises(SystemExit, match="DJI_9999"):
        pick_media(CLIPS, ["DJI_0019", "DJI_9999"])
    with pytest.raises(SystemExit, match="own argument"):      # an unquoted $VAR in zsh is one word
        pick_media(CLIPS, ["DJI_0019 DJI_0106"])


def test_remembered_folders_that_are_gone_are_no_hint(tmp_path):
    here, gone = tmp_path / "channel", tmp_path / "music"
    here.mkdir()
    channel.remember("channel", str(here))
    channel.remember("music_library", str(gone))
    assert channel.defaults() == {"channel": str(here)}
    channel.remember("channel", str(here))                      # an unplugged drive's folder stays recorded
    gone.mkdir()
    assert channel.defaults()["music_library"] == str(gone)


# ---------------------------------------------------------------- a replaced file

def tone(path: Path, hz: int, sec: float = 1.0) -> None:
    ffmpeg.run(["-f", "lavfi", "-i", f"sine=frequency={hz}:duration={sec}", "-c:a", "aac", str(path)])


@needs_ffmpeg
def test_replaced_voiceover_is_heard_again(tmp_path):
    transcribe = script("video-transcribe", "transcribe")
    ws = Workspace(tmp_path)
    m = {"id": "VO01", "path": "VO01.m4a", "fingerprint": "1:1"}
    tone(tmp_path / "VO01.m4a", 300)
    first = transcribe.audio_file(ws, m).read_bytes()
    made = transcribe.audio_file(ws, m).stat().st_mtime_ns
    assert transcribe.audio_file(ws, m).stat().st_mtime_ns == made            # unchanged: used again
    tone(tmp_path / "VO01.m4a", 900)
    assert transcribe.audio_file(ws, {**m, "fingerprint": "1:2"}).read_bytes() != first


@needs_ffmpeg
def test_replaced_clip_gets_a_new_proxy(tmp_path, monkeypatch):
    ingest = script("video-ingest", "ingest")

    def run(*args):
        monkeypatch.setattr(sys, "argv", ["ingest.py", "--root", str(tmp_path), *args])
        assert not ingest.main()

    def clip(color):
        ffmpeg.run(["-f", "lavfi", "-i", f"color={color}:s=320x180:r=30:d=1", "-pix_fmt", "yuv420p",
                    str(tmp_path / "A001.mp4")])
    proxy = tmp_path / ".edit" / "proxies" / "A001.mp4"
    clip("red")
    run()
    first = proxy.read_bytes()
    run("--force", "--no-proxy")
    assert proxy.read_bytes() == first                          # a new inventory never deletes good proxies
    clip("blue")
    os.utime(tmp_path / "A001.mp4", (2_000_000_000, 2_000_000_000))
    run()
    assert proxy.read_bytes() != first


# ---------------------------------------------------------------- night is not log

@pytest.mark.parametrize("low, peak, guess", [(0.11, 0.98, "rec709"),      # a night street with lamps
                                              (0.20, 0.80, "dlogm"),       # log holds back both ends
                                              (0.11, 0.70, "dlogm")])      # dark, but nothing bright to tell by
def test_flat_night_footage_is_not_log(monkeypatch, low, peak, guess):
    ingest = script("video-ingest", "ingest")
    monkeypatch.setattr(ingest, "frame_stats", lambda *a, **k: [
        {"sat": 0.017, "spread": 0.19, "low": low, "peak": peak * 0.85}, {"sat": 0.017, "spread": 0.19, "low": low, "peak": peak},
        {"sat": 0.016, "spread": 0.18, "low": low + 0.03, "peak": peak * 0.9}])
    v = {"pix_fmt": "yuv420p10le", "color_transfer": "bt709", "color_primaries": "bt709"}
    got = ingest.guess_color(v, "DJI OsmoPocket4", Path("x.mp4"), 10.0)
    assert got["guess"] == guess and got["confidence"] < 0.6      # still listed as uncertain: someone looks


def test_render_says_how_to_correct_a_wrong_colour_guess():
    render = script("video-render", "render")
    index = {"DJI_20261224180030_0106_D": {"color": {"guess": "dlogm", "confidence": 0.5}},
             "DJI_20261224180030_0107_D": {"color": {"guess": "hlg", "confidence": 1.0}}}
    text = render.proxy_warning(set(index), index)
    assert "softer" in text and "--assume-color rec709 --media DJI_0106" in text and "--media DJI_0107" not in text


# ---------------------------------------------------------------- a card over a face

def test_card_box_matches_the_rendered_card():
    faces, cards = script("video-motion-graphics", "cardfaces"), script("video-motion-graphics", "cards")
    place = cards.templates()["place"]
    # measured on the rendered cards of a 1920-wide stage
    for title, sub, right in (("馬場町紀念公園", "第 12.3 km", 681), ("萬壽橋", "我的起點", 415),
                              ("35 km", "2 小時 42 分 · YouBike 55 元", 730)):
        box = faces.card_box(place, {"title": title, "text_subtitle": sub}, 1920, 1080)
        assert box == pytest.approx((120, 763, right, 930), abs=16)
    half = faces.card_box(place, {"title": "萬壽橋", "text_subtitle": "我的起點"}, 960, 540)
    assert half == pytest.approx((60, 381, 208, 465), abs=8)
    assert faces.card_box({"id": "title"}, {"title": "x"}, 1920, 1080) is None


def test_covered_face_warns_with_the_first_clear_start():
    faces = script("video-motion-graphics", "cardfaces")
    assert faces.covered((0, 0, 100, 100), (50, 50, 100, 100)) == pytest.approx(0.25)
    card = {"id": "P2", "at": 10.0, "duration": 2.0}
    hidden = {10 + k / 2: 0.2 if k < 5 else 0.0 for k in range(12)}        # a face until 12.0 s
    text = faces.advice(card, 20.0, hidden)
    assert "covers 20%" in text and "2.5 s later" in text
    assert "without a face" in faces.advice(card, 13.0, hidden)               # the scene ends first
    assert faces.advice(card, 20.0, dict.fromkeys(hidden, 0.01)) is None


def test_no_rough_cut_is_a_hint_not_an_error(tmp_path):
    faces, cards = script("video-motion-graphics", "cardfaces"), script("video-motion-graphics", "cards")
    got = faces.warnings_for(Workspace(tmp_path), 3, [{"id": "P1", "template": "place"}], cards.templates(), {})
    assert len(got) == 1 and got[0].startswith("hint:")


# ---------------------------------------------------------------- the person in all the footage

def test_best_moment_of_every_second_and_never_too_many():
    T = script("video-thumbnail", "thumbnail")
    rows = [{"t": k / 3, "score": (k % 3 == 1) + k / 100} for k in range(30)]        # 10 s at 3 fps
    got = T.best_moments(rows, 1, 16)
    assert len(got) == 10 and all(r["score"] >= 1 for r in got) and got == sorted(got, key=lambda r: r["t"])
    assert len(T.best_moments(rows, 1, 4)) == 4 and T.best_moments([], 1, 4) == []
    front = [0, 0, 100, 120, 30, 50, 70, 50, 50, 70]
    side = [0, 0, 100, 120, 30, 50, 70, 50, 68, 70]
    assert T.frontal(front) == 1 and T.frontal(side) < 0.2


# ---------------------------------------------------------------- a second hearing

def test_second_hearing_with_and_without_the_glossary():
    listen = script("video-transcribe", "listen")
    seen = []

    def fake(wav, language, prompt):
        seen.append(prompt)
        return [{"text": "到社子島了" if prompt else "到這裡島了"}], "zh"
    got = listen.hearings(types.SimpleNamespace(transcribe=fake), Path("a.wav"), "zh", "社子島", "zh-Hant", [])
    assert got == [("with glossary", "到社子島了"), ("without", "到這裡島了")] and seen == ["社子島", ""]


# ---------------------------------------------------------------- Shorts

def test_short_uses_the_films_place_names():
    K = script("video-shorts", "shortskit")
    names = {"社子島": {"en": "Shezi Island", "ja": ""}}
    sh = {"id": "S1", "meta": {"title": "摸黑騎到社子島", "description": "完整版", "localizations": {
        "en": {"title": "Riding to Shezidao in the dark", "description": ""}, "ja": {"title": "社子島へ", "description": ""}}}}
    got = K.name_warnings(sh, names)
    assert len(got) == 1 and "S1 title" in got[0] and "en Shezi Island" in got[0]
    sh["meta"]["localizations"]["en"]["title"] = "To shezi island in the dark"
    assert K.name_warnings(sh, names) == []
    # hashtags and a short name inside a longer one are no findings
    names |= {"台北大縱走": {"en": "Taipei Grand Trail"}, "大縱走": {"en": "Grand Trail"}}
    sh["meta"].update(description="台北大縱走最後一段 #社子島")
    sh["meta"]["localizations"]["en"]["description"] = "The last section #TaipeiGrandTrail"
    assert K.name_warnings(sh, names) == []


def test_plan_shows_when_a_scene_was_filmed(tmp_path):
    shorts = script("video-shorts", "shorts")
    ws = Workspace(tmp_path)

    def at(h, m, day=24):
        return datetime(2026, 12, day, h, m).astimezone().astimezone(UTC).isoformat()
    write_json(ws.media_index, {"version": 1, "media": [
        {"id": "A", "path": "A.MP4", "creation_time": at(14, 18), "creation_time_source": "metadata"},
        {"id": "B", "path": "B.MP4", "creation_time": at(18, 6), "creation_time_source": "metadata"},
        {"id": "VO01", "path": "voiceover/VO01.m4a", "creation_time": at(9, 0, 26), "creation_time_source": "metadata"}]})
    tl = {"clips": [{"scene": "S01", "media": "A"}, {"scene": "S01", "media": "B"}, {"scene": "S01", "media": "VO01"},
                    {"scene": "S02", "media": "B"}, {"scene": "S03", "asset": "end-01"}]}
    assert [shorts.filmed_between(ws, tl, s) for s in ("S01", "S02", "S03")] == ["14:18–18:06", "18:06", ""]


# ---------------------------------------------------------------- describe

def test_describe_refuses_an_unknown_clip(tmp_path, monkeypatch):
    describe = script("video-describe", "describe")
    ws = Workspace(tmp_path)
    write_json(ws.media_index, {"version": 1, "media": CLIPS})
    monkeypatch.setattr(sys, "argv", ["describe.py", "--root", str(tmp_path), "prepare", "--media", "DJI_9999"])
    with pytest.raises(SystemExit, match="DJI_9999"):
        describe.main()
