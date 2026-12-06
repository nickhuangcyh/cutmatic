# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=1.26"]
# ///
"""Write a small synthetic music library (like a YouTube Audio Library download) into DIR.

    uv run make_library.py DIR

Mood folders in Chinese, "Artist - Title.wav" names, one file in two folders, a Kevin MacLeod
track (needs a credit), one short track, a busy loud track and a steady quiet one.
"""

import sys
import wave
from pathlib import Path

import numpy as np

SR = 44100


def note(f, dur, decay):
    t = np.arange(int(dur * SR)) / SR
    return np.sin(2 * np.pi * f * t) * np.exp(-decay * t)


def track(bpm, form, busy=False, swell=False, seed=0):
    """form: list of 4-bar chord blocks (each a list of 4 triads)."""
    beat = 60 / bpm
    bar = 4 * beat
    bars = [c for block in form for c in block]
    rng = np.random.default_rng(seed)
    y = np.zeros(int((len(bars) * bar + 5) * SR), np.float32)
    for b, chord in enumerate(bars):
        t0 = b * bar
        gain = 0.4 + 0.6 * b / len(bars) if swell else 1.0
        i0 = int(t0 * SR)
        pad = sum(note(f, bar, 0.6) for f in chord) * 0.12 * gain
        y[i0:i0 + len(pad)] += pad
        bass = note(chord[0] / 4, beat, 6) * 0.5 * gain
        y[i0:i0 + len(bass)] += bass
        for k in range(4):
            j = int((t0 + k * beat) * SR)
            kick = note(55, 0.15, 30) * (0.9 if k == 0 else 0.5) * gain
            y[j:j + len(kick)] += kick
            if busy:
                for s in (0.25, 0.5, 0.75):
                    h = int((t0 + (k + s) * beat) * SR)
                    hat = rng.normal(0, 0.08, int(0.03 * SR)) * np.exp(-np.linspace(0, 6, int(0.03 * SR)))
                    y[h:h + len(hat)] += hat * gain
                lead = note(chord[2] * 2, beat * 0.9, 3) * 0.25 * gain
                y[j:j + len(lead)] += lead
    end = int(len(bars) * bar * SR)
    final = sum(note(f / 2, 4.5, 1.2) for f in bars[0]) * 0.3
    y[end:end + len(final)] += final
    return y / np.abs(y).max() * 0.8


A = [(261.6, 329.6, 392.0), (196.0, 246.9, 293.7), (220.0, 261.6, 329.6), (174.6, 220.0, 261.6)]
B = [(293.7, 349.2, 440.0), (329.6, 392.0, 493.9), (349.2, 440.0, 523.3), (392.0, 493.9, 587.3)]
C = [(220.0, 277.2, 329.6), (246.9, 311.1, 370.0), (196.0, 246.9, 293.7), (220.0, 277.2, 329.6)]

LIB = {
    "放鬆/Quiet Hours - Morning Trail.wav": track(96, [A, A, B, B, A, A, B, A], seed=1),      # 80 s, steady
    "放鬆/Quiet Hours - Ridge Line.wav": track(110, [A, B, A, B, C, A, B, A, B, A], seed=2),
    "歡樂/Sunny Band - Hop Along.wav": track(132, [A, B, A, C, A, B, A, C, A], busy=True, seed=3),
    "振奮/Lift Off - Higher.wav": track(124, [A, A, B, C, A, B, C, A], swell=True, seed=4),
    "戲劇性/Kevin MacLeod - Storm Front.wav": track(100, [C, B, C, B, A, C], busy=True, swell=True, seed=5),
    "輕快/Sunny Band - Short Walk.wav": track(120, [A, B, A], seed=6),                       # 26 s
}


def write(path: Path, y):
    path.parent.mkdir(parents=True, exist_ok=True)
    stereo = np.stack([y, y], axis=1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(stereo, -1, 1) * 32767).astype("<i2").tobytes())


def main():
    root = Path(sys.argv[1])
    for rel, y in LIB.items():
        write(root / rel, y)
    write(root / "輕快" / "Quiet Hours - Morning Trail.wav", LIB["放鬆/Quiet Hours - Morning Trail.wav"])


if __name__ == "__main__":
    main()
