"""When is someone talking, and how loud is the music at each moment.

Talking comes from the transcript's word timings mapped onto the output (not from the
waveform), so wind, footsteps and ambience never pump the music. Words closer than
HOLD apart are one stretch of talking: the music stays down between sentences instead
of bobbing up in every breath.
"""

from __future__ import annotations

import numpy as np
from editkit import audio, timemap

PRE = 0.15      # s the music is already down before the first word
POST = 0.35     # s it stays down after the last word
HOLD = 1.2      # s; shorter gaps between words keep the music down
ATTACK = 0.3    # s to go down (ends at PRE before the word)
RELEASE = 0.8   # s to come back up
RATE = 100      # envelope frames per second


def speech_ranges(tl: dict, words_by_media: dict[str, list[dict]]) -> list[tuple[float, float]]:
    """Output ranges of talking: the words of voice clips; a voice clip without a transcript
    counts as talking throughout."""
    voice = {c["id"] for c in tl["clips"] if audio.role_of(c) == "voice"}
    ranges = [(w["out_start"], w["out_end"]) for w in timemap.map_words(tl, words_by_media) if w["clip"] in voice]
    for win in timemap.audio_windows(tl):
        if win.clip_id in voice and win.media not in words_by_media:
            ranges.append((win.out_at, win.to_output(win.src_out)))
    return merge(ranges)


def merge(ranges: list[tuple[float, float]], hold: float = HOLD) -> list[tuple[float, float]]:
    out: list[list[float]] = []
    for a, b in sorted(ranges):
        if out and a - out[-1][1] < hold:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def duck_amount(ranges: list[tuple[float, float]], seconds: float) -> np.ndarray:
    """0..1 per envelope frame (RATE per second): 1 = music fully down for talking."""
    n = int(np.ceil(seconds * RATE)) + 1
    down = np.zeros(n, bool)
    for a, b in ranges:
        down[max(0, int((a - PRE) * RATE)):min(n, int(np.ceil((b + POST) * RATE)))] = True
    idx = np.arange(n)
    big = 10 ** 9
    # frames to the next "down" frame (look ahead for the attack) and since the last one (release)
    nxt = np.where(down, idx, big)
    nxt = np.minimum.accumulate(nxt[::-1])[::-1]
    prv = np.where(down, idx, -big)
    prv = np.maximum.accumulate(prv)
    ahead = np.clip(1 - (nxt - idx) / (ATTACK * RATE), 0, 1)
    after = np.clip(1 - (idx - prv) / (RELEASE * RATE), 0, 1)
    return np.maximum(ahead, after)


def gain_curve(amount: np.ndarray, t0: float, n: int, sr: int, up_db: float, down_db: float) -> np.ndarray:
    """Linear gain for samples t0 .. t0 + n/sr: `up_db` where nobody talks, `down_db` while talking."""
    t = t0 + np.arange(n) / sr
    d = np.interp(t * RATE, np.arange(len(amount)), amount)
    return (10 ** ((up_db + (down_db - up_db) * d) / 20)).astype(np.float32)
