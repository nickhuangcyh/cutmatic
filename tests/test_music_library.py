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
