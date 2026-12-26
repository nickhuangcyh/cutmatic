"""audio-master: talking ranges, the ducking curve, and mix → preview render → qc end to end."""

import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "skills" / "media" / "audio-master" / "scripts"
sys.path[:0] = [str(SCRIPTS), str(SCRIPTS / "_shared")]
from editkit import ducking as duck  # noqa: E402
from editkit import ffmpeg, timemap  # noqa: E402

needs_ffmpeg = pytest.mark.skipif(ffmpeg.find("ffmpeg") is None, reason="ffmpeg not installed")


def test_words_close_together_are_one_stretch_of_talking():
    assert duck.merge([(1, 2), (2.5, 3), (6, 7)]) == [(1, 3), (6, 7)]


def test_music_goes_down_before_the_first_word_and_comes_back_slowly():
    a = duck.duck_amount([(2.0, 4.0)], 10.0)
    at = lambda t: a[int(round(t * duck.RATE))]  # noqa: E731
    assert at(1.0) == 0 and at(2.0 - duck.PRE) == 1 and at(3.0) == 1
    assert 0 < at(2.0 - duck.PRE - duck.ATTACK / 2) < 1                     # going down
    end = 4.0 + duck.POST
    assert at(end - 0.02) == 1 and 0.4 < at(end + duck.RELEASE / 2) < 0.6 and at(end + duck.RELEASE + 0.1) == 0
    g = duck.gain_curve(a, 0.0, 10 * 48000, 48000, up_db=-4, down_db=-18)
    assert 20 * np.log10(g[48000]) == pytest.approx(-4) and 20 * np.log10(g[3 * 48000]) == pytest.approx(-18)


def test_speech_comes_from_voice_clips_only():
    tl = timemap.normalize({"settings": {}, "clips": [
        {"id": "v", "media": "A", "in": 0, "out": 5},
        {"id": "amb", "media": "B", "in": 0, "out": 5, "audio": {"role": "ambience"}},
        {"id": "nt", "media": "C", "in": 0, "out": 2}]})                       # voice clip, no transcript
    words = {"A": [{"id": "w1", "start": 1.0, "end": 1.5}], "B": [{"id": "w2", "start": 2.0, "end": 2.5}]}
    assert duck.speech_ranges(tl, words) == [(1.0, 1.5), (10.0, 12.0)]


def _write(path: Path, y: np.ndarray, sr: int = 48000):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(np.stack([y, y], 1), -1, 1) * 32767).astype("<i2").tobytes())


def _level_at(path: Path, freq: float, a: float, b: float, sr: int = 48000) -> float:
    """Level (dB) of one frequency between a and b seconds."""
    raw = subprocess.run([ffmpeg.require("ffmpeg"), "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32)[int(a * sr):int(b * sr)]
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    f = np.fft.rfftfreq(len(x), 1 / sr)
    return 20 * np.log10(spec[np.abs(f - freq) < 5].max() + 1e-9)


@needs_ffmpeg
def test_mix_preview_and_qc_end_to_end(tmp_path):
    sr = 48000
    t = np.arange(10 * sr) / sr
    talk = ((t > 1.0) & (t < 2.5)) | ((t > 6.0) & (t < 7.5))
    voice = 0.3 * np.sin(2 * np.pi * 220 * t) * talk
    _write(tmp_path / "voice.wav", voice)
    subprocess.run([ffmpeg.require("ffmpeg"), "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    "testsrc2=s=640x360:r=30", "-i", str(tmp_path / "voice.wav"), "-t", "10", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", str(tmp_path / "v.mov")], check=True)
    _write(tmp_path / ".edit" / "music" / "M0-tone.wav", 0.2 * np.sin(2 * np.pi * 2000 * t))
    edit = tmp_path / ".edit"
    (edit / "media").mkdir(parents=True)
    (edit / "media" / "index.json").write_text(json.dumps({"version": 1, "media": [
        {"id": "v", "path": "v.mov", "kind": "video", "duration": 10.0, "fingerprint": "v",
         "audio": {"codec": "pcm_s16le", "channels": 2, "sample_rate": 48000}}]}))
    (edit / "analysis" / "v").mkdir(parents=True)
    (edit / "analysis" / "v" / "transcript.json").write_text(json.dumps({"segments": [{"words": [
        {"id": "w1", "start": 1.0, "end": 2.5, "text": "一"}, {"id": "w2", "start": 6.0, "end": 7.5, "text": "二"}]}]}))
    tl = {"version": 1, "revision": 2, "settings": {"width": 640, "height": 360, "fps": 30},
          "lock": {"picture": True, "captions": False}, "scenes": [{"id": "S01", "title": "x"}],
          "clips": [{"id": "c1", "scene": "S01", "media": "v", "in": 0, "out": 10}],
          "music": [{"block": "M0", "source": "tone", "track": ".edit/music/M0-tone.wav", "at": 0, "in": 0,
                     "out": 10, "duck_under_voice": True}]}
    (edit / "timeline.json").write_text(json.dumps(tl))
    run = lambda script, *a: subprocess.run(  # noqa: E731
        [sys.executable, str(REPO / "skills/media" / script), "--root", str(tmp_path), *a],
        capture_output=True, text=True)
    r = run("audio-master/scripts/mix.py")
    assert r.returncode == 1 and "lock.captions" in r.stdout                 # gate 3 first
    tl["lock"]["captions"] = True
    (edit / "timeline.json").write_text(json.dumps(tl))
    r = run("video-render/scripts/render.py", "--preview")
    assert r.returncode == 1 and "audio-master" in r.stdout                  # no mix yet
    r = run("audio-master/scripts/mix.py")
    assert r.returncode == 0, r.stdout + r.stderr
    mix = json.loads((edit / "audio" / "mix.json").read_text())
    assert abs(mix["measured"]["integrated_lufs"] + 14) <= 0.5 and mix["measured"]["true_peak_dbtp"] <= -1.2
    # pauses not counted; plain RMS of a 220 Hz voice tone over a 2 kHz music tone reads a few dB
    # above the 18 dB set in loudness units (K-weighting favours 2 kHz)
    assert 17 <= mix["measured"]["voice_over_music_db"] <= 24
    with wave.open(str(edit / "audio" / "mix.wav")) as w:
        assert w.getnframes() == 10 * sr
    # the music (2 kHz) is 14 dB lower while talking than where nobody talks
    wav = edit / "audio" / "mix.wav"
    assert _level_at(wav, 2000, 4.0, 5.0) - _level_at(wav, 2000, 1.3, 2.3) == pytest.approx(14, abs=1.0)

    r = run("video-render/scripts/render.py", "--preview")
    assert r.returncode == 0, r.stdout + r.stderr
    r = run("video-qc/scripts/qc.py", str(edit / "render" / "preview.mp4"))
    report = json.loads((edit / "qc" / "preview.json").read_text())
    by = {c["id"]: c for c in report["checks"]}
    assert by["loudness"]["passed"] and by["true_peak"]["passed"] and by["audio_clipping"]["passed"], by
    assert by["mix_up_to_date"]["passed"] and report["mode"] == "preview"
    # moving the music makes the mix stale: render refuses, qc says so
    tl["music"][0]["gain_db"] = -3
    (edit / "timeline.json").write_text(json.dumps(tl))
    r = run("video-render/scripts/render.py", "--preview")
    assert r.returncode == 1 and "out of date" in r.stdout
    run("video-qc/scripts/qc.py", str(edit / "render" / "preview.mp4"))
    report = json.loads((edit / "qc" / "preview.json").read_text())
    assert not {c["id"]: c for c in report["checks"]}["mix_up_to_date"]["passed"]
    # the user's "music lower while I talk" survives the next mix that doesn't mention it
    r = run("audio-master/scripts/mix.py", "--duck", "22")
    assert r.returncode == 0, r.stdout + r.stderr
    r = run("audio-master/scripts/mix.py")
    settings = json.loads((edit / "audio" / "mix.json").read_text())["settings"]
    assert settings["duck_db"] == 22 and settings["music_up_db"] == 4 and "duck 22" in r.stderr
    # a new mix after the render makes the preview stale even though the timeline didn't change
    assert run("video-render/scripts/render.py", "--preview").returncode == 0
    assert run("audio-master/scripts/mix.py", "--duck", "20").returncode == 0
    run("video-qc/scripts/qc.py", str(edit / "render" / "preview.mp4"))
    report = json.loads((edit / "qc" / "preview.json").read_text())
    check = {c["id"]: c for c in report["checks"]}["mix_up_to_date"]
    assert not check["passed"] and "mixed again" in check["details"]


def test_mix_settings_come_from_flag_then_this_video_then_channel_then_default():
    mix = pytest.importorskip("mix")
    chan = {"duck_db": 22, "music_up_db": 8}
    v, s = mix.resolve_settings({}, {}, {})
    assert v == mix.DEFAULTS and set(s.values()) == {"default"}
    v, s = mix.resolve_settings({}, {}, chan)
    assert (v["duck"], s["duck"], v["music_up"], s["music_up"]) == (22.0, "channel", 8.0, "channel")
    assert s["ambience"] == "default"
    prev = {"duck_db": 15.0, "music_up_db": 4.0, "ambience_db": 12.0, "voice": "light",
            "source": {"duck_db": "flag", "music_up_db": "default", "ambience_db": "default", "voice": "default"}}
    v, s = mix.resolve_settings({"voice": "strong"}, prev, chan)
    assert (v["duck"], s["duck"]) == (15.0, "video")              # chosen on this video before
    assert (v["music_up"], s["music_up"]) == (8.0, "channel")     # the earlier default doesn't hide the channel
    assert (v["voice"], s["voice"]) == ("strong", "flag")
    v, s = mix.resolve_settings({"duck": 10.0}, {**prev, "source": {"duck_db": "video"}}, chan)
    assert (v["duck"], s["duck"]) == (10.0, "flag")
    # an old mix.json without sources: values that differ from the default were the user's
    v, s = mix.resolve_settings({}, {"duck_db": 20.0, "music_up_db": 4.0}, chan)
    assert (s["duck"], s["music_up"]) == ("video", "channel")
    assert "duck 22 (channel)" in mix.describe_settings(*mix.resolve_settings({}, {}, chan))
