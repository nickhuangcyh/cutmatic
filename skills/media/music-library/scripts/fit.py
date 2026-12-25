"""Fit a track to an exact length so it still ends on its own ending.

Lengthen: repeat a stretch between two matching bar boundaries (a loop). Shorten: jump
over such a stretch, or start the track later under a short fade-in. Either way the
ending section is played intact and lands exactly on the block's last frame, and every
join sits on a downbeat with a short crossfade. A track whose file runs on in silence
after its last sound (a fade-out padded to a round length) counts as ending at its last
sound: the silence is dropped, so the music is heard to the block's last frame.

`plan()` is pure (works on the analysis dict); `render()` assembles the audio with numpy.
"""

from __future__ import annotations

import math

import numpy as np

VERSION = 4           # bump when a plan or its rendering changes: placed blocks are refitted
XFADE = 0.04          # seconds of crossfade at a seam
FADE_IN = 0.8         # when the track starts later than its own beginning
MAX_OFFSET = 0.45     # start at most this share into the track
SHORT = 25.0          # blocks shorter than this take the track's last seconds (teasers)
EDGE = 0.03           # s; click-free edge of an excerpt cut on a downbeat
PAD_MAX = 0.5         # s of silence allowed after the ending instead of one more repeat
SILENT_TAIL = 0.5     # s; more silence than this after the last sound is dropped …
DECAY = 0.4           # … keeping this much after the last sound (its last breath of reverb)
SILENT_DB = -50.0     # dBFS RMS: quieter than this counts as silence in a rendered block
SILENT_MIN = 2.0      # s; a silent stretch this long in a rendered block is a fault


def audible_end(track: dict) -> float:
    """Where the track is last heard (`ending.last_sound` + a short decay); the file's end
    when there is no trailing silence to speak of or no `last_sound` in the analysis."""
    T = track["duration"]
    last = (track.get("ending") or {}).get("last_sound")
    if last is None or T - last <= SILENT_TAIL:
        return T
    return min(T, round(last + DECAY, 3))


def plan(track: dict, length: float, last: bool = False) -> dict:
    """The cheapest way to make the track last `length` seconds (see `plans`)."""
    return plans(track, length, last=last)[0]


def plans(track: dict, length: float, top: int = 4, last: bool = False) -> list[dict]:
    """Ways to make the track last `length` seconds, best first: spans of the source to play
    in order. The ranking uses the analysis only; `library.py fit` re-ranks the first few by
    measuring their seams in the rendered audio."""
    T = audible_end(track)               # trailing silence never counts: spans stop here
    beats = [b for b in track.get("beats") or [] if b < T]
    end_start = min((track.get("ending") or {}).get("start") or T, T)
    loops = track.get("loops") or []
    found: list[dict] = []

    def consider(spans, offset, seams, cost, how):
        found.append({"spans": spans, "offset": offset, "seams": seams, "cost": cost, "how": how})

    if length <= SHORT or not beats:
        off = max(0.0, T - length)
        short = [([[off, T]], off, "tail" if off else "whole", _energy(track, off, T),
                  0.0 if (track.get("ending") or {}).get("kind") == "ending" else 0.5)]
        bars = track.get("bars") or []
        if off and bars:
            # a teaser wants the track at full tilt: a stretch from a downbeat, ideally to one,
            # can beat the tail when the track only fades out or its last bars are quiet — but
            # not in the video's last block, which should end on the track's own ending
            for a in bars:
                if a + length > end_start + 1e-6:
                    break
                on_bar = min(abs(a + length - b) for b in bars + [T]) < 0.08
                short.append(([[a, a + length]], a, "excerpt from bar", _energy(track, a, a + length),
                              0.2 + (0.0 if on_bar else 0.3) + (2.0 if last else 0.0)))
        top_e = max(e for *_, e, _ in short)
        for spans, o, how, e, extra in short:
            found.append({"spans": spans, "offset": o, "seams": [], "how": how,
                          "cost": 0.3 * (top_e - e) + extra,
                          **({"fade_in": EDGE, "fade_out": EDGE} if how.startswith("excerpt") else {})})
    elif abs(length - T) <= 0.5:
        consider([[0.0, T]], 0.0, [], 0.0, "whole")
    elif length > T:
        for c in loops:
            if c["end"] > end_start + 1e-6:
                continue
            D = c["end"] - c["start"]
            need = (length - T) / D
            # one repeat fewer can still do when it leaves a moment of silence after the ending
            for k in sorted({math.ceil(need), math.floor(need)} - {0}):
                off = T + k * D - length
                if off < -PAD_MAX or off > MAX_OFFSET * T or off > c["start"] + 1e-6:
                    continue
                off = max(0.0, off)
                spans = [[0.0, c["end"]]] + [[c["start"], c["end"]] for _ in range(k - 1)] + [[c["start"], T]]
                cost = (1 - c["score"]) * 10 + 0.4 * (k - 1) + 0.04 * off
                consider(spans, off, [c["score"]] * k, cost, f"loop {c['bars']} bars ×{k + 1}")
    else:
        off = T - length
        if off <= MAX_OFFSET * T and off <= end_start:
            consider([[0.0, T]], off, [], 0.04 * off + 0.5, "start later")
        for c in loops:
            D = c["end"] - c["start"]
            if c["end"] > end_start + 1e-6 or D > T - length:
                continue
            off = T - D - length
            if off > MAX_OFFSET * T or off > c["start"]:
                continue
            spans = [[0.0, c["start"]], [c["end"], T]]
            cost = (1 - c["score"]) * 10 + 0.04 * off
            consider(spans, off, [c["score"]], cost, f"skip {c['bars']} bars")
    if not found:                       # nothing fits cleanly: repeat the track, fade at the end
        n = math.ceil(length / T)
        spans = [[0.0, T] for _ in range(n)]
        consider(spans, 0.0, [0.0] * (n - 1), 99.0, "repeat whole track (no clean loop)")
    # a plan that repeats one short stretch many times is never clean, however smooth its
    # seams: rank those after every plan that isn't, so a longer loop still gets rendered
    found.sort(key=lambda b: (not _not_repetitive(b["spans"], length), b["cost"]))
    dropped = round(track["duration"] - T, 3)
    return [_finish(b, length, beats, dropped) for b in found[:top]]


def _finish(best, length, beats, dropped=0.0) -> dict:
    spans = [list(s) for s in best["spans"]]
    off = best["offset"]
    if off > 0:                          # start on the nearest beat, not mid-beat
        snapped = min(beats, key=lambda b: abs(b - off)) if beats else off
        if snapped <= spans[0][1] - 1:
            off = snapped
        spans[0][0] = off
    total = sum(b - a for a, b in spans)
    tail = round(length - total, 3)      # < 0: trim the end (its decay); > 0: silence after the end
    fade_out = 0.0
    if tail < 0:
        spans[-1][1] += tail
        fade_out = min(1.5, max(0.3, -tail))
    if best["how"].startswith("repeat"):
        spans[-1][1] = spans[-1][0] + (length - sum(b - a for a, b in spans[:-1]))
        fade_out, tail = 2.0, 0.0
    if dropped and not fade_out:         # cut in the decay after the last sound: no click
        fade_out = min(0.3, DECAY)
    if "fade_in" in best:                # an excerpt starts and stops on the beat: no long fades
        return {
            "length": round(length, 3), "how": best["how"], "spans": [[round(a, 3), round(b, 3)] for a, b in spans],
            "fade_in": best["fade_in"], "fade_out": best["fade_out"], "pad_end": 0.0, "seam_scores": [],
            "cost": round(best["cost"], 3), "clean": best["cost"] < 3,
        }
    return {
        "length": round(length, 3),
        "how": best["how"],
        "spans": [[round(a, 3), round(b, 3)] for a, b in spans],
        "fade_in": FADE_IN if spans[0][0] > 0.05 else 0.0,
        "fade_out": round(fade_out, 3),
        "pad_end": round(max(0.0, tail), 3),
        "seam_scores": [round(s, 3) for s in best["seams"]],
        "cost": round(best["cost"], 3),
        **({"dropped_silence": dropped} if dropped else {}),
        "clean": best["cost"] < 3 and all(s >= 0.8 for s in best["seams"]) and _not_repetitive(spans, length),
    }


def _energy(track: dict, a: float, b: float) -> float:
    """Loudness (dB) of [a, b] from the bar loudness: power mean, weighted by how much of
    each bar falls inside (a second of silence after the last chord barely counts)."""
    bars, E = track.get("bars") or [], track.get("bar_energy_db") or []
    edges = list(bars) + [track["duration"]]
    num = den = 0.0
    for i, e in enumerate(E[:len(bars)]):
        w = max(0.0, min(b, edges[i + 1]) - max(a, edges[i]))
        num, den = num + w * 10 ** (e / 10), den + w
    return 10 * math.log10(num / den) if num > 0 else -60.0


def _not_repetitive(spans, length) -> bool:
    """The same stretch heard more than three times, or repeats filling over half the
    result, is audible as a loop even when every seam is clean."""
    seen: dict[tuple, int] = {}
    for a, b in spans[1:-1]:
        seen[(a, b)] = seen.get((a, b), 0) + 1
    repeated = sum((b - a) * n for (a, b), n in seen.items())
    return all(n + 1 <= 3 for n in seen.values()) and repeated <= 0.5 * length


def bars_out(spans: list[list[float]], bars: list[float]) -> list[float]:
    """Where the source bar lines fall in the result (seams excluded)."""
    out, pos = [], 0.0
    for a, b in spans:
        out += [pos + t - a for t in bars if a + 0.2 < t < b - 0.2]
        pos += b - a
    return out


def render(stereo: np.ndarray, sr: int, p: dict) -> np.ndarray:
    """Assemble the plan from decoded audio (frames × 2) with crossfades at the seams."""
    x = int(round(XFADE * sr))
    out = None
    for k, (a, b) in enumerate(p["spans"]):
        i0, i1 = int(round(a * sr)), int(round(b * sr))
        pre = x // 2 if k > 0 else 0
        post = x - x // 2 if k + 1 < len(p["spans"]) else 0
        seg = stereo[max(0, i0 - pre):min(len(stereo), i1 + post)].astype(np.float32)
        if out is None:
            out = seg
            continue
        n = min(x, len(out), len(seg))
        # equal-gain, not equal-power: both sides are the same music on the same beat, so they
        # add in phase — an equal-power fade would bump the level ~3 dB and can clip
        w = np.linspace(0, 1, n, dtype=np.float32)[:, None]
        mixed = out[-n:] * (1 - w) + seg[:n] * w
        out = np.concatenate([out[:-n], mixed, seg[n:]])
    if p["fade_in"]:
        n = min(len(out), int(p["fade_in"] * sr))
        out[:n] *= np.linspace(0, 1, n, dtype=np.float32)[:, None]
    if p["fade_out"]:
        n = min(len(out), int(p["fade_out"] * sr))
        out[-n:] *= np.linspace(1, 0, n, dtype=np.float32)[:, None]
    want = int(round(p["length"] * sr))
    if len(out) < want:
        out = np.concatenate([out, np.zeros((want - len(out), out.shape[1]), np.float32)])
    return out[:want]


def silent_stretches(audio: np.ndarray, sr: int, db: float = SILENT_DB,
                     min_len: float = SILENT_MIN) -> list[list[float]]:
    """Stretches of at least `min_len` s quieter than `db` dBFS RMS (0.1 s windows) in rendered
    audio (frames × channels, or mono): [[start, end], …] in seconds from its start."""
    x = audio.mean(axis=1) if audio.ndim > 1 else audio
    win = max(1, int(0.1 * sr))
    n = len(x) // win
    if not n:
        return []
    frames = x[:n * win].astype(np.float64).reshape(n, win)
    quiet = 20 * np.log10(np.sqrt((frames ** 2).mean(axis=1)) + 1e-12) < db
    if len(x) > n * win:                 # the last partial window
        rest = x[n * win:].astype(np.float64)
        quiet = np.r_[quiet, 20 * np.log10(np.sqrt((rest ** 2).mean()) + 1e-12) < db]
    out, i = [], 0
    while i < len(quiet):
        if not quiet[i]:
            i += 1
            continue
        j = i
        while j < len(quiet) and quiet[j]:
            j += 1
        a, b = i * win / sr, min(j * win, len(x)) / sr
        if b - a >= min_len - 1e-6:
            out.append([round(a, 2), round(b, 2)])
        i = j
    return out


def seam_jumps(mono: np.ndarray, sr: int, p: dict, bars_out: list[float] | None = None) -> list[float]:
    """Objective seam check: spectral change across each seam in the result, relative to
    the typical change across this track's own bar lines (1.0 = as smooth as a bar line)."""
    import librosa
    S = np.abs(librosa.stft(mono, n_fft=2048, hop_length=512))
    flux = np.r_[0, np.sqrt((np.diff(np.log1p(S), axis=1).clip(min=0) ** 2).sum(axis=0))]
    t = np.arange(len(flux)) * 512 / sr
    seams, pos = [], 0.0
    for a, b in p["spans"][:-1]:
        pos += b - a
        seams.append(pos)
    if not seams:
        return []
    ref_at = [c for c in (bars_out or []) if c > 0.5] or list(np.arange(2.0, t[-1] - 2, 2.0))
    win = lambda c: flux[(t >= c - 0.06) & (t <= c + 0.06)].max(initial=0)  # noqa: E731
    ref = np.median([win(c) for c in ref_at]) + 1e-9
    return [round(float(win(c) / ref), 2) for c in seams]
