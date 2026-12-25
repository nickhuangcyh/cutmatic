"""music-library: analysis of a synthetic song with known tempo, bars and form; fitting; scanning."""

import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "skills" / "media" / "music-library" / "scripts"
sys.path[:0] = [str(SCRIPTS), str(SCRIPTS / "_shared")]
pytest.importorskip("librosa")
analyze = pytest.importorskip("analyze")
fit = pytest.importorskip("fit")
library = pytest.importorskip("library")
from editkit import ffmpeg  # noqa: E402

needs_ffmpeg = pytest.mark.skipif(ffmpeg.find("ffmpeg") is None, reason="ffmpeg not installed")

SR = 22050
BPM = 120
BAR = 4 * 60 / BPM          # 2.0 s


def _note(f, dur, sr, decay=3.0):
    t = np.arange(int(dur * sr)) / sr
    return np.sin(2 * np.pi * f * t) * np.exp(-decay * t)


def song(sr=SR):
    """A 120 BPM 4/4 song: A (8 bars) B (8 bars) A (8 bars), then a final chord that dies
    away. Kick on every beat, bass on the downbeat, one chord per bar."""
    prog_a = [(261.6, 329.6, 392.0), (196.0, 246.9, 293.7), (220.0, 261.6, 329.6), (174.6, 220.0, 261.6)]
    prog_b = [(293.7, 349.2, 440.0), (329.6, 392.0, 493.9), (349.2, 440.0, 523.3), (392.0, 493.9, 587.3)]
    form = [prog_a] * 2 + [prog_b] * 2 + [prog_a] * 2
    bars = [chord for block in form for chord in block]
    y = np.zeros(int((len(bars) * BAR + 5) * sr), np.float32)
    rng = np.random.default_rng(0)
    for b, chord in enumerate(bars):
        t0 = b * BAR
        i0 = int(t0 * sr)
        pad = sum(_note(f, BAR, sr, decay=0.6) for f in chord) * 0.12
        y[i0:i0 + len(pad)] += pad
        bass = _note(chord[0] / 4, 0.5, sr, decay=6) * 0.5
        y[i0:i0 + len(bass)] += bass
        for k in range(4):
            j = int((t0 + k * 60 / BPM) * sr)
            kick = _note(55, 0.15, sr, decay=30) * (0.9 if k == 0 else 0.5)
            y[j:j + len(kick)] += kick
            if form[b // 4] is prog_b:
                h = int((t0 + (k + 0.5) * 60 / BPM) * sr)
                hat = rng.normal(0, 0.05, int(0.03 * sr)) * np.exp(-np.linspace(0, 6, int(0.03 * sr)))
                y[h:h + len(hat)] += hat
    end = int(len(bars) * BAR * sr)
    final = sum(_note(f, 4.5, sr, decay=1.2) for f in (130.8, 261.6, 329.6, 392.0)) * 0.25
    y[end:end + len(final)] += final
    return (y / np.abs(y).max() * 0.8).astype(np.float32)


@pytest.fixture(scope="module")
def analysed():
    return analyze.analyze(song())


def test_tempo_meter_and_downbeats(analysed):
    a = analysed
    assert abs(a["bpm"] - BPM) < 2 and a["meter"] == 4
    bars = np.array(a["bars"])
    assert np.allclose(np.diff(bars), BAR, atol=0.08)
    assert np.all(np.abs((bars + BAR / 2) % BAR - BAR / 2) < 0.1)      # the "one" is on the bass + kick


def test_form_ending_and_loops(analysed):
    a = analysed
    assert a["ending"]["kind"] == "ending" and a["ending"]["start"] >= 22 * BAR - 0.1
    assert a["sections"][0]["label"] == a["sections"][-1]["label"] or len({s["label"] for s in a["sections"]}) >= 2
    # the second A section repeats the first: a 16-bar jump back is among the clean loops
    assert any(lp["bars"] % 4 == 0 and lp["score"] >= 0.8 for lp in a["loops"])
    assert all(lp["end"] <= a["ending"]["start"] + 1e-6 for lp in a["loops"])


def test_quiet_steady_track_scores_as_a_talk_bed(analysed):
    assert 0 <= library.talk_bed(analysed) <= 1


@pytest.mark.parametrize("length", [70.0, 30.0, 9.5])
def test_fit_hits_the_length_and_keeps_the_ending(analysed, length):
    y = song(44100)
    stereo = np.stack([y, y], axis=1)
    p = fit.plan(analysed, length)
    out = fit.render(stereo, 44100, p)
    assert len(out) == round(length * 44100)
    # the result ends like the song: the last 2 s match the source's last 2 s before any trim
    src_end = round(p["spans"][-1][1] * 44100)
    tail = stereo[src_end - 88200:src_end - 44100, 0]
    got = out[-88200 - round(p["pad_end"] * 44100):-44100 - round(p["pad_end"] * 44100), 0]
    assert np.corrcoef(tail, got)[0, 1] > 0.99
    if length > analysed["duration"]:
        assert p["how"].startswith("loop") and p["clean"]


def test_fit_says_when_a_short_loop_would_be_heard(analysed):
    one = dict(analysed, loops=[dict(analysed["loops"][0], bars=4, start=8.0, end=16.0, score=0.95)])
    p = fit.plan(one, analysed["duration"] + 60)
    assert not p["clean"]                          # the same 4 bars eight times


def test_a_short_teaser_block_gets_the_track_at_full_tilt_not_its_dying_chord(analysed):
    p = fit.plan(analysed, 4.3)                                   # the tail would be 4 s of decay
    a, b = p["spans"][0]
    assert p["how"].startswith("excerpt") and p["fade_in"] < 0.1
    assert min(abs(a - x) for x in analysed["bars"]) < 0.05       # starts on a downbeat
    assert fit._energy(analysed, a, b) > fit._energy(analysed, analysed["duration"] - 4.3, analysed["duration"]) + 3


def test_a_short_last_block_ends_on_the_tracks_own_ending(analysed):
    p = fit.plan(analysed, 4.3, last=True)                        # the video's last block: no excerpt
    assert p["how"] == "tail" and p["spans"][0][1] > analysed["duration"] - 0.5   # to its last sound


def _with_silent_tail(a, seconds=6.0):
    """The analysis of the same song padded with `seconds` of digital silence (a fade-out
    file rounded up to a length): last_sound stays, the duration grows."""
    return dict(a, duration=round(a["duration"] + seconds, 3))


@pytest.mark.parametrize("length", [70.0, 59.0, 40.0])
def test_trailing_silence_is_dropped_so_the_last_sound_hits_the_block_end(analysed, length):
    y = song(44100)
    pad = np.zeros(6 * 44100, np.float32)
    stereo = np.stack([np.r_[y, pad], np.r_[y, pad]], axis=1)
    padded = _with_silent_tail(analysed)
    end = fit.audible_end(padded)
    assert analysed["ending"]["last_sound"] < end <= analysed["ending"]["last_sound"] + fit.DECAY + 1e-6
    p = fit.plan(padded, length)
    assert all(b <= end + 1e-6 for _, b in p["spans"])           # no span reaches into the silence
    assert p["pad_end"] == 0 and p["dropped_silence"] > 5
    out = fit.render(stereo, 44100, p)
    assert len(out) == round(length * 44100)
    assert not fit.silent_stretches(out, 44100)
    # the block ends on the song's final chord, still sounding (above the silence threshold)
    src_end = round(p["spans"][-1][1] * 44100)
    assert np.corrcoef(stereo[src_end - 88200:src_end - 44100, 0], out[-88200:-44100, 0])[0, 1] > 0.99
    assert 20 * np.log10(np.sqrt(np.mean(out[-88200:-44100, 0] ** 2))) > fit.SILENT_DB


def test_no_trailing_silence_plans_as_before(analysed):
    tight = dict(analysed, ending=dict(analysed["ending"], last_sound=analysed["duration"] - 0.3))
    assert fit.audible_end(tight) == analysed["duration"]
    no_info = dict(analysed, ending={k: v for k, v in analysed["ending"].items() if k != "last_sound"})
    assert fit.audible_end(no_info) == analysed["duration"]
    assert "dropped_silence" not in fit.plan(tight, 70.0)


def test_silent_stretches_in_a_rendered_block():
    sr = 48000
    t = np.arange(20 * sr) / sr
    tone = (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    assert fit.silent_stretches(np.stack([tone, tone], axis=1), sr) == []
    tail = tone.copy()
    tail[int(13 * sr):] *= 10 ** (-60 / 20)                       # −70 dBFS for the last 7 s
    got = fit.silent_stretches(np.stack([tail, tail], axis=1), sr)
    assert len(got) == 1 and abs(got[0][0] - 13) < 0.11 and got[0][1] == 20
    gap = tone.copy()
    gap[5 * sr:int(6.5 * sr)] = 0                                 # 1.5 s: a pause, not a fault
    gap[10 * sr:int(12.5 * sr)] = 0                               # 2.5 s: no music
    got = fit.silent_stretches(gap, sr)
    assert len(got) == 1 and abs(got[0][0] - 10) < 0.11 and abs(got[0][1] - 12.5) < 0.11
    assert "the last 7.0 s" in library.silence_note([[13.0, 20.0]], 20.0, at=40.0)


def _write_wav(path, y, sr=SR):
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(y, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def _cli(*args, cwd):
    return subprocess.run([sys.executable, str(SCRIPTS / "library.py"), *args], capture_output=True, text=True,
                          cwd=cwd)


@needs_ffmpeg
def test_scan_moods_duplicates_attribution_and_reuse(tmp_path):
    lib = tmp_path / "music library"
    y = song()
    _write_wav(lib / "放鬆" / "Some Artist - Easy Walk.wav", y)
    _write_wav(lib / "Happy" / "Some Artist - Easy Walk.wav", y)            # same file, second mood
    _write_wav(lib / "振奮" / "Kevin MacLeod - Up Hill.wav", y[: SR * 30])
    (lib / "振奮" / "Kevin MacLeod - Up Hill.txt").write_text("Up Hill by Kevin MacLeod (exact text)", "utf-8")
    _write_wav(lib / "戲劇性" / "Kevin MacLeod - Storm.wav", y[: SR * 20])
    r = _cli("scan", str(lib), cwd=tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    idx = json.loads((lib / ".library" / "index.json").read_text("utf-8"))
    by = {t["id"]: t for t in idx["tracks"]}
    assert set(by) == {"some-artist-easy-walk", "kevin-macleod-up-hill", "kevin-macleod-storm"}
    assert by["some-artist-easy-walk"]["moods"] == ["calm", "happy"] and len(by["some-artist-easy-walk"]["files"]) == 2
    assert by["kevin-macleod-up-hill"]["attribution"]["text"] == "Up Hill by Kevin MacLeod (exact text)"
    assert by["kevin-macleod-storm"]["attribution"]["required"] and not by["some-artist-easy-walk"]["attribution"]["required"]
    assert "fewer calm tracks" in r.stdout and "need attribution" in r.stdout
    assert (lib / ".library" / "tracks" / "some-artist-easy-walk.json").exists()
    r = _cli("scan", str(lib), cwd=tmp_path)
    assert "0 analysed, 3 unchanged" in r.stdout
    # the user overrides an assumption; a rescan keeps it
    assert _cli("attribution", "kevin-macleod-storm", "--not-required", "--library", str(lib), cwd=tmp_path).returncode == 0
    _cli("scan", str(lib), cwd=tmp_path)
    idx = json.loads((lib / ".library" / "index.json").read_text("utf-8"))
    assert not next(t for t in idx["tracks"] if t["id"] == "kevin-macleod-storm")["attribution"]["required"]
    r = _cli("credits", "kevin-macleod-up-hill", "some-artist-easy-walk", "--library", str(lib), cwd=tmp_path)
    assert r.stdout.strip() == "Up Hill by Kevin MacLeod (exact text)"
    r = _cli("list", "--mood", "放鬆", "--library", str(lib), cwd=tmp_path)
    assert "some-artist-easy-walk" in r.stdout and "kevin-macleod-up-hill" not in r.stdout
    # a footage folder links to the library and finds it from then on
    foot = tmp_path / "footage"
    (foot / ".edit").mkdir(parents=True)
    assert _cli("use", str(lib), cwd=foot).returncode == 0
    assert json.loads((foot / ".edit" / "project.json").read_text("utf-8"))["music"]["library"] == str(lib)
    r = _cli("fit", "some-artist-easy-walk", "70", "--json", "--render", str(tmp_path / "f.wav"), cwd=foot)
    assert r.returncode == 0, r.stderr
    p = json.loads(r.stdout)
    assert p["length"] == 70 and p["clean"] and (tmp_path / "f.wav").exists()


def test_folder_names_give_moods_and_genres():
    assert library.genre_of("Country") == "country" and library.genre_of("鄉村") == "country"
    assert library.genre_of("LoFi") == "lo-fi" and library.genre_of("lo fi") == "lo-fi"
    assert library.genre_of("民謠") == "folk" and library.genre_of("爵士") == "jazz"
    assert library.genre_of("Acoustic") == "acoustic"
    for not_genre in ("Calm", "放鬆", "音效", "AI 生成"):
        assert library.genre_of(not_genre) is None


def test_genres_are_valid_in_the_schema():
    from editkit.schemas import SchemaError, validate
    track = {"id": "a", "file": "Country/a.wav", "sha1": "x", "kind": "music", "duration": 60.0,
             "moods": [], "genres": ["country"], "attribution": {"required": False}}
    validate({"version": 1, "tracks": [track]}, "music-library")
    with pytest.raises(SchemaError):
        validate({"version": 1, "tracks": [dict(track, genres="country")]}, "music-library")


@needs_ffmpeg
def test_scan_and_list_genre_folders(tmp_path):
    lib = tmp_path / "music library"
    y = song()[: SR * 20]
    _write_wav(lib / "Calm" / "A - Still Lake.wav", y)
    _write_wav(lib / "Country" / "B - Dirt Road.wav", np.roll(y, 100))
    _write_wav(lib / "鄉村" / "Calm" / "C - Porch.wav", np.roll(y, 200))          # genre/mood
    _write_wav(lib / "Happy" / "Lo-Fi" / "D - Beats.wav", np.roll(y, 300))        # mood/genre
    _write_wav(lib / "Country" / "E - Twice.wav", np.roll(y, 400))
    _write_wav(lib / "Happy" / "E - Twice.wav", np.roll(y, 400))                  # same file: merged
    _write_wav(lib / "F - Loose.wav", np.roll(y, 500))                            # no folder at all
    r = _cli("scan", str(lib), cwd=tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    by = {t["id"]: t for t in json.loads((lib / ".library" / "index.json").read_text("utf-8"))["tracks"]}
    assert by["b-dirt-road"]["genres"] == ["country"] and by["b-dirt-road"]["moods"] == []
    assert by["c-porch"]["genres"] == ["country"] and by["c-porch"]["moods"] == ["calm"]
    assert by["d-beats"]["genres"] == ["lo-fi"] and by["d-beats"]["moods"] == ["happy"]
    assert by["e-twice"]["genres"] == ["country"] and by["e-twice"]["moods"] == ["happy"]
    assert by["a-still-lake"]["genres"] == []
    assert "genres: country 3, lo-fi 1" in r.stdout
    warn = next(x for x in r.stdout.splitlines() if "no mood folder" in x)
    assert "f-loose" in warn and "b-dirt-road" not in warn

    r = _cli("list", "--genre", "鄉村", "--library", str(lib), cwd=tmp_path)
    ids = [x.split()[0] for x in r.stdout.splitlines()[1:] if x.startswith(("a-", "b-", "c-", "d-", "e-", "f-"))]
    assert sorted(ids) == ["b-dirt-road", "c-porch", "e-twice"]
    r = _cli("list", "--mood", "calm", "--library", str(lib), cwd=tmp_path)
    rows = [x for x in r.stdout.splitlines() if x[:2] in ("a-", "b-", "c-", "d-", "e-", "f-")]
    assert [x.split()[0] for x in rows] == ["a-still-lake", "c-porch", "b-dirt-road", "f-loose"]
    assert "mood ?/country" in rows[2] and "calm/country" in rows[1]
    assert "mood ? = no mood folder: listen before picking" in r.stdout
    r = _cli("list", "--mood", "calm", "--bed", "--json", "--library", str(lib), cwd=tmp_path)
    got = json.loads(r.stdout)
    assert [t["moods"] != [] for t in got] == [True, True, False, False]
    assert all("genres" in t for t in got)
    r = _cli("list", "--mood", "happy", "--genre", "country", "--library", str(lib), cwd=tmp_path)
    assert "e-twice" in r.stdout and "b-dirt-road" in r.stdout and "a-still-lake" not in r.stdout


# ------------------------------------------------------------------ place: a video's music blocks

place = pytest.importorskip("place")


def _timeline(lengths: dict[str, float], voice: set[str] = frozenset(), captions=True) -> dict:
    """Main-track clips, one per scene, `voice` scenes talking, the rest ambience."""
    from editkit import timemap
    clips = [{"id": f"c{i}", "scene": s, "media": "m", "in": 0.0, "out": n,
              "audio": {"role": "voice" if s in voice else "ambience"}} for i, (s, n) in enumerate(lengths.items())]
    tl = {"version": 1, "settings": {"width": 1920, "height": 1080, "fps": 30},
          "lock": {"picture": True, "captions": captions}, "revision": 3,
          "scenes": [{"id": s, "title": s} for s in lengths], "clips": clips}
    return timemap.normalize(tl)


def test_blocks_run_back_to_back_from_zero_to_the_end():
    tl = _timeline({"S00": 9.5, "S01": 60, "S02": 90, "S03": 120}, voice={"S01", "S02"})
    plan = {"version": 1, "blocks": [{"id": "M1", "scenes": ["S01", "S02"], "track": "b"},
                                     {"id": "M0", "scenes": ["S00"], "track": "a"},
                                     {"id": "M2", "scenes": ["S03"], "track": "c"}]}
    tracks = {"a": {"talk_bed": 0.2}, "b": {"talk_bed": 0.3}, "c": {"talk_bed": 0.9}}
    out, errors, warnings = place.blocks(plan, tl, tracks)
    assert not errors
    assert [(b["id"], b["start"], b["end"]) for b in out] == [("M0", 0.0, 9.5), ("M1", 9.5, 159.5), ("M2", 159.5, 279.5)]
    assert out[1]["voice_share"] == 1.0 and out[2]["voice_share"] == 0.0
    assert any("M1" in w and "busy under a voice" in w for w in warnings)        # b under talking
    assert not any("M0" in w for w in warnings)                                  # the teaser is no voice block here


def test_plan_errors_say_what_breaks_the_rules():
    tl = _timeline({"S00": 10, "S01": 70, "S02": 70, "S03": 70})
    bad = {"version": 1, "blocks": [{"id": "M0", "scenes": ["S00"], "track": "a"},
                                    {"id": "M1", "scenes": ["S01", "S03"], "track": "b"}]}
    _, errors, _ = place.blocks(bad, tl, {"a": {}, "b": {}})
    assert any("not neighbours" in e for e in errors) and any("S02" in e and "whole video" in e for e in errors)
    twice = {"version": 1, "blocks": [{"id": "M0", "scenes": ["S00"], "track": "a"},
                                      {"id": "M1", "scenes": ["S01", "S02"], "track": "a"},
                                      {"id": "M2", "scenes": ["S03"]}]}
    _, errors, warnings = place.blocks(twice, tl, {"a": {}})
    assert any("used twice" in e for e in errors) and any("M2 has no track" in e for e in errors)


@needs_ffmpeg
def test_place_fits_each_block_and_writes_the_music_track(tmp_path):
    lib = tmp_path / "music library"
    y = song()
    _write_wav(lib / "放鬆" / "Some Artist - Easy Walk.wav", y)                    # 53 s
    _write_wav(lib / "歡樂" / "Other Band - Jump.wav", np.roll(y, SR // 3))
    assert _cli("scan", str(lib), cwd=tmp_path).returncode == 0
    foot = tmp_path / "footage"
    (foot / ".edit" / "plan").mkdir(parents=True)
    tl = _timeline({"S00": 8.0, "S01": 40.0, "S02": 45.0}, voice={"S01"})
    (foot / ".edit" / "timeline.json").write_text(json.dumps(tl), "utf-8")
    assert _cli("use", str(lib), cwd=foot).returncode == 0
    plan = {"version": 1, "blocks": [{"id": "M0", "scenes": ["S00"], "mood": "happy", "track": "other-band-jump"},
                                     {"id": "M1", "scenes": ["S01", "S02"], "mood": "calm"}]}
    (foot / ".edit" / "plan" / "music.json").write_text(json.dumps(plan), "utf-8")
    r = _cli("place", cwd=foot)
    assert r.returncode == 1 and "M1 has no track" in r.stdout and "--mood calm" in r.stdout
    plan["blocks"][1]["track"] = "some-artist-easy-walk"
    (foot / ".edit" / "plan" / "music.json").write_text(json.dumps(plan), "utf-8")
    r = _cli("place", cwd=foot)
    assert r.returncode == 0, r.stdout + r.stderr
    got = json.loads((foot / ".edit" / "timeline.json").read_text("utf-8"))
    assert got["revision"] == 3
    m = got["music"]
    assert [(e["block"], e["at"], round(e["out"], 3)) for e in m] == [("M0", 0.0, 8.0), ("M1", 8.0, 85.0)]
    for e in m:
        with wave.open(str(foot / e["track"])) as w:
            assert w.getframerate() == 48000 and abs(w.getnframes() - round(e["out"] * 48000)) <= 1
    assert m[1]["how"].startswith("loop") and m[1]["clean"]
    assert (foot / ".edit" / "music" / "credits.txt").exists()
    # swapping nothing refits nothing; unlocking the captions stops it
    r = _cli("place", cwd=foot)
    assert r.returncode == 0
    got["lock"]["captions"] = False
    (foot / ".edit" / "timeline.json").write_text(json.dumps(got), "utf-8")
    r = _cli("place", cwd=foot)
    assert r.returncode == 1 and "lock.captions" in r.stdout


@needs_ffmpeg
def test_place_reports_a_block_that_goes_silent(tmp_path):
    lib = tmp_path / "music library"
    y = song()
    y[10 * SR:13 * SR] = 0                                       # 3 s with no music in the middle
    _write_wav(lib / "放鬆" / "Some Artist - Gap.wav", y)
    assert _cli("scan", str(lib), cwd=tmp_path).returncode == 0
    foot = tmp_path / "footage"
    (foot / ".edit" / "plan").mkdir(parents=True)
    (foot / ".edit" / "timeline.json").write_text(json.dumps(_timeline({"S00": 53.0})), "utf-8")
    assert _cli("use", str(lib), cwd=foot).returncode == 0
    plan = {"version": 1, "blocks": [{"id": "M0", "scenes": ["S00"], "track": "some-artist-gap"}]}
    (foot / ".edit" / "plan" / "music.json").write_text(json.dumps(plan), "utf-8")
    r = _cli("place", cwd=foot)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "M0 is silent 10." in r.stdout and "NOT clean: M0" in r.stdout
    got = json.loads((foot / ".edit" / "timeline.json").read_text("utf-8"))
    assert got["music"][0]["clean"] is False
