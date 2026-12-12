"""vlog-director levels.py: a near-mic voice burst over quiet speech is flagged, clean ranges avoid it."""

import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "media" / "vlog-director" / "scripts"))
levels = pytest.importorskip("levels")

SR = levels.SR


def speechband_noise(seconds, db, seed):
    """White noise band-limited to ~300-3400 Hz at about `db` dBFS RMS."""
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    spec = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / SR)
    spec[(f < 300) | (f > 3400)] = 0
    x = np.fft.irfft(spec, n)
    return x / np.sqrt(np.mean(x ** 2)) * 10 ** (db / 20)


def far_voice(seconds, seed):
    """The vlogger a few metres away: -40 dBFS phrases of 0.5 s with 0.25 s pauses, over a -65 dBFS floor."""
    x = speechband_noise(seconds, -65, seed)
    for i in range(int(seconds / 0.75)):
        a = int(i * 0.75 * SR)
        x[a:a + SR // 2] += speechband_noise(0.5, -40, seed * 100 + i)
    return x


def clip():
    """12 s of the far vlogger; a passer-by next to the mic at -15 dBFS from 4 to 7 s."""
    x = far_voice(12, 1)
    x[4 * SR:7 * SR] += speechband_noise(3, -15, 2)
    return x


def test_band_levels_measure_speech_band_and_ignore_rumble():
    lv = levels.band_levels(speechband_noise(2, -30, 3), 0.25)
    assert len(lv) == 8 and all(abs(d - -30) < 1.5 for d in lv)
    t = np.arange(2 * SR) / SR
    rumble = 0.3 * np.sin(2 * np.pi * 60 * t)          # loud wind/handling rumble, below the band
    assert max(levels.band_levels(rumble, 0.25)) < -60


def test_burst_is_flagged_and_clean_ranges_avoid_it():
    x = clip()
    res = levels.analyse(levels.band_levels(x, 0.25), 0.25, 0.0, len(x) / SR)
    assert res["typical_db"] == pytest.approx(-40, abs=2)
    assert [(r["start"], r["end"]) for r in res["loud"]] == [(4.0, 7.0)]
    assert res["blips"] == []
    assert res["clean"] == [[0.0, 3.75], [7.25, 12.0]]


def test_short_bump_is_a_blip_and_no_clean_range_means_drop():
    x = far_voice(3, 4)
    x[int(1.0 * SR):int(1.25 * SR)] += speechband_noise(0.25, -15, 5)
    res = levels.analyse(levels.band_levels(x, 0.25), 0.25, 0.0, 3.0)
    assert res["loud"] == [] and [(r["start"], r["end"]) for r in res["blips"]] == [(1.0, 1.25)]
    assert res["clean"] == [[1.5, 3.0]]                 # 0–0.75 is too short
    y = far_voice(2, 6)
    y[int(0.5 * SR):int(1.5 * SR)] += speechband_noise(1, -15, 7)
    assert levels.analyse(levels.band_levels(y, 0.25), 0.25, 0.0, 2.0)["clean"] == []


def test_window_only_narrows_the_view():
    x = clip()
    res = levels.analyse(levels.band_levels(x, 0.25), 0.25, 0.0, len(x) / SR)
    w = levels.window(res, 2.0, 9.0)
    assert [(r["start"], r["end"]) for r in w["loud"]] == [(4.0, 7.0)]
    assert w["clean"] == [[2.0, 3.75], [7.25, 9.0]]
    assert w["typical_db"] == res["typical_db"]
