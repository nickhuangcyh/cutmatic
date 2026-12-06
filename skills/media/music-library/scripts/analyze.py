"""Music analysis: tempo, beats, bars, sections, energy, ending, loop seams.

Pure functions over a mono float32 signal (librosa + numpy); no files are written here.
Everything an editor needs to *place* a track: where the bars are (cut and change on a
downbeat), how the energy moves (a flat, quiet track sits under talking), where the track
really ends (end a block on the song's own ending) and which bar boundaries can be joined
without an audible seam (to lengthen or shorten a track invisibly).
"""

from __future__ import annotations

import numpy as np

SR = 22050
HOP = 512
SPEECH_BAND = (300.0, 3400.0)
MIN_LOOP_BARS = 4
SEAM_GOOD = 0.80          # bar similarity (0..1) above which a jump is usually inaudible


def frames_to_time(f):
    return np.asarray(f) * HOP / SR


def analyze(y: np.ndarray, sr: int = SR) -> dict:
    import librosa

    duration = len(y) / sr
    oenv = librosa.onset.onset_strength(y=y, sr=sr, hop_length=HOP)
    tempo, beat_frames = librosa.beat.beat_track(onset_envelope=oenv, sr=sr, hop_length=HOP, start_bpm=110,
                                                 units="frames")
    tempo = float(np.atleast_1d(tempo)[0])
    beats = frames_to_time(beat_frames)
    beats, steady = _grid(beats, oenv, duration)
    beat_frames = np.round(beats * SR / HOP).astype(int)
    if len(beats) < 8:
        return {"duration": round(duration, 3), "bpm": None, "beats": [], "bars": [], "meter": None,
                "sections": [], "loops": [], **_energy_only(y, sr)}

    S = np.abs(librosa.stft(y, hop_length=HOP)) ** 2
    freqs = librosa.fft_frequencies(sr=sr)
    low = librosa.onset.onset_strength(S=librosa.power_to_db(S[freqs < 150]), sr=sr, hop_length=HOP)
    chroma = librosa.feature.chroma_stft(S=S, sr=sr, hop_length=HOP)
    mfcc = librosa.feature.mfcc(S=librosa.power_to_db(librosa.feature.melspectrogram(S=S, sr=sr)), n_mfcc=13)
    rms = librosa.feature.rms(S=np.sqrt(S), hop_length=HOP)[0]

    meter, phase = _downbeat_phase(beat_frames, low, chroma)
    bar_frames = beat_frames[phase::meter]
    bars = np.asarray(beats)[phase::meter]       # exact times; frames only index the features
    feats, bar_db = _bar_features(bar_frames, chroma, mfcc, rms, S.shape[1])
    sim = _similarity(feats)
    sections = _sections(sim, bars, duration)
    ending = _ending(y, sr, bars, bar_db)
    loops = _loops(sim, bars, bar_db, ending["start_bar"])

    band = (freqs >= SPEECH_BAND[0]) & (freqs <= SPEECH_BAND[1])
    speech_share = float(S[band].sum() / max(S.sum(), 1e-12))
    harm, perc = librosa.decompose.hpss(S)
    perc_share = float(perc.sum() / max((harm + perc).sum(), 1e-12))
    loud = bar_db[np.isfinite(bar_db)]
    body = loud[loud > loud.max() - 30] if len(loud) else loud
    return {
        "duration": round(duration, 3),
        "bpm": round(60.0 / _period(beats), 1),
        "steady_tempo": steady,
        "meter": meter,
        "beats": [round(float(b), 3) for b in beats],
        "bars": [round(float(b), 3) for b in bars],
        "bar_energy_db": [round(float(x), 1) for x in bar_db],
        "dynamics_db": round(float(np.percentile(body, 90) - np.percentile(body, 10)), 1) if len(body) else 0.0,
        "speech_band_share": round(speech_share, 3),
        "percussive_share": round(perc_share, 3),
        "onsets_per_s": round(float(len(librosa.onset.onset_detect(onset_envelope=oenv, sr=sr, hop_length=HOP))
                                    / max(duration, 1e-6)), 2),
        "intro_end": _intro_end(bars, bar_db),
        "sections": sections,
        "ending": ending,
        "loops": loops,
    }


def _period(beats) -> float:
    """Beat period by least squares over all beats (frame rounding averages out)."""
    d = np.diff(beats)
    return float(np.median(d)) if np.ptp(d) > 0.01 else float(d.mean())


def _grid(beats, oenv, duration) -> tuple[np.ndarray, bool]:
    """Library music is mostly played to a click: when the detected beats fit one tempo
    (most within 35 ms), replace them with that exact grid, extended to the whole track
    and nudged onto the onsets — the tracker drops beats at the start and wobbles where the
    texture changes. A track that speeds up or slows down keeps its detected beats."""
    d = np.diff(beats)
    p0 = float(d[np.abs(d - np.median(d)) < 0.1 * np.median(d)].mean())
    # The period and phase most beats agree with: a 0.3 % period error drifts a whole beat
    # over a 3-minute track, so search the period finely and count beats on each grid (the
    # tracker can slip onto the off-beats for a while; those beats just don't count).
    tol = 0.035
    best_n, slope, phase = -1, p0, 0.0
    for p in p0 * np.linspace(0.98, 1.02, 801):
        ph = np.sort(beats % p)
        ext = np.r_[ph, ph + p]
        n = np.searchsorted(ext, ext[:len(ph)] + 2 * tol) - np.arange(len(ph))
        i = int(np.argmax(n))
        if n[i] > best_n:
            best_n, slope, phase = int(n[i]), p, (ph[i] + tol) % p
    x = (beats - phase) / slope
    inl = np.abs(x - np.round(x)) * slope < 0.035
    if inl.mean() < 0.6:
        return beats, False
    k = np.round(x)
    slope, icpt = np.polyfit(k[inl], beats[inl], 1)
    first = icpt - np.floor(icpt / slope) * slope
    grid = np.arange(first, duration - 0.05, slope)
    # nudge the whole grid onto the onset envelope (one shared offset, ±40 ms)
    t = frames_to_time(np.arange(len(oenv)))
    best, shift = -1.0, 0.0
    for d in np.arange(-0.04, 0.0401, 0.005):
        idx = np.clip(np.round((grid + d) * SR / HOP).astype(int), 0, len(oenv) - 1)
        v = float(oenv[idx].sum())
        if v > best:
            best, shift = v, d
    grid = grid + shift
    grid = grid[(grid >= 0) & (grid < t[-1])]
    return grid, True


def _energy_only(y, sr):
    rms = float(np.sqrt(np.mean(y.astype(np.float64) ** 2)))
    return {"bar_energy_db": [], "dynamics_db": 0.0, "speech_band_share": None, "percussive_share": None,
            "onsets_per_s": None, "intro_end": 0.0, "ending": {"kind": "unknown", "start": None, "start_bar": None,
                                                              "rms_db": round(20 * np.log10(rms + 1e-9), 1)}}


def _downbeat_phase(beat_frames, low, chroma) -> tuple[int, int]:
    """Meter and which beat is the "one": the kick (low onsets) and chord changes land there."""
    n = len(beat_frames)
    lows = low[np.minimum(beat_frames, len(low) - 1)]
    ch = chroma[:, np.minimum(beat_frames, chroma.shape[1] - 1)]
    change = np.r_[0, np.linalg.norm(np.diff(ch, axis=1), axis=0)]
    z = lambda v: (v - v.mean()) / (v.std() + 1e-9)  # noqa: E731
    score_beat = z(lows) + z(change)
    best = (-np.inf, 4, 0)
    for meter in (4, 3):
        for p in range(meter):
            on = score_beat[p::meter]
            off = np.delete(score_beat, np.arange(p, n, meter))
            s = on.mean() - off.mean() - (0.15 if meter == 3 else 0.0)   # 4/4 unless 3/4 is clearly better
            if s > best[0]:
                best = (s, meter, p)
    return best[1], best[2]


def _bar_features(bar_frames, chroma, mfcc, rms, n_frames):
    edges = list(bar_frames) + [n_frames]
    rows, db = [], []
    for a, b in zip(edges[:-1], edges[1:]):
        b = max(b, a + 1)
        c = chroma[:, a:b].mean(axis=1)
        m = mfcc[1:, a:b].mean(axis=1)
        r = rms[a:b].mean()
        rows.append(np.r_[c / (np.linalg.norm(c) + 1e-9), m / (np.linalg.norm(m) + 1e-9)])
        db.append(20 * np.log10(r + 1e-9))
    return np.array(rows), np.array(db)


def _similarity(feats):
    """Bar-to-bar similarity 0..1. Features are standardised across the track first, so
    "similar" means similar *for this track* — raw chroma/MFCC vectors of any two bars of
    the same song are nearly parallel and would all look alike."""
    z = (feats - feats.mean(axis=0)) / (feats.std(axis=0) + 1e-9)
    z /= np.linalg.norm(z, axis=1, keepdims=True) + 1e-9
    return np.clip((z @ z.T + 1) / 2, 0, 1)


def _sections(sim, bars, duration):
    """Section boundaries from a checkerboard novelty over the bar self-similarity."""
    n = len(bars)
    k = 4
    nov = np.zeros(n)
    for i in range(k, n - k):
        a, b = sim[i - k:i, i - k:i].mean(), sim[i:i + k, i:i + k].mean()
        cross = sim[i - k:i, i:i + k].mean()
        nov[i] = (a + b) / 2 - cross
    cut = [0]
    thr = max(0.05, float(np.percentile(nov, 85)))
    for i in range(1, n):
        if nov[i] >= thr and nov[i] == nov[max(0, i - 4):i + 5].max() and i - cut[-1] >= 4:
            cut.append(i)
    out = []
    edges = cut + [n]
    for s, e in zip(edges[:-1], edges[1:]):
        out.append({"start": round(float(bars[s]), 3), "end": round(float(bars[e]) if e < n else duration, 3),
                    "bars": int(e - s)})
    # label repeats: a section like an earlier one gets its letter
    labels: list[str] = []
    for i, (s, e) in enumerate(zip(edges[:-1], edges[1:])):
        lab = None
        for j in range(i):
            s2, e2 = edges[j], edges[j + 1]
            m = min(e - s, e2 - s2)
            if m and np.mean([sim[s + t, s2 + t] for t in range(m)]) > 0.9:
                lab = labels[j]
                break
        labels.append(lab or chr(ord("A") + len(set(labels))))
    for o, lab in zip(out, labels):
        o["label"] = lab
    return out


def _intro_end(bars, bar_db) -> float:
    """First bar where the track reaches its body loudness (median minus 3 dB)."""
    if not len(bar_db):
        return 0.0
    target = np.median(bar_db) - 3
    for t, d in zip(bars, bar_db):
        if d >= target:
            return round(float(t), 3)
    return 0.0


def _ending(y, sr, bars, bar_db) -> dict:
    """How the track ends: `ending` (a final chord / hit that dies away), `fade` (a long
    fade-out) or `cut`. `start` is the downbeat where the ending begins — keep everything from
    there on intact so a shortened or lengthened track still ends like the song."""
    win = int(0.25 * sr)
    env = np.array([np.sqrt(np.mean(y[i:i + win].astype(np.float64) ** 2)) for i in range(0, len(y), win)])
    db = 20 * np.log10(env + 1e-9)
    peak = db.max()
    audible = np.nonzero(db > peak - 45)[0]
    last = (audible[-1] + 1) * 0.25 if len(audible) else len(y) / sr
    body = np.median(bar_db) if len(bar_db) else peak
    # walk back from the end while bars are clearly quieter than the body
    k = len(bar_db) - 1
    while k > 0 and bar_db[k] < body - 6:
        k -= 1
    fade_bars = len(bar_db) - 1 - k
    tail = len(y) / sr - last
    bar_len = float(np.median(np.diff(bars))) if len(bars) > 1 else 2.0
    if fade_bars * bar_len >= 6:
        kind = "fade"
    elif db[-1] < peak - 30 or tail > 0.3:
        kind = "ending"
    else:
        kind = "cut"
    # the ending starts at the last section-ish change: 2 bars before the final decay
    start_bar = max(0, min(len(bars) - 1, k + 1 - (2 if kind == "ending" else 0)))
    return {"kind": kind, "start": round(float(bars[start_bar]), 3) if len(bars) else None,
            "start_bar": int(start_bar), "last_sound": round(float(last), 3)}


def _loops(sim, bars, bar_db, end_bar) -> list[dict]:
    """Bar boundaries i < j where playback can jump from j back to i (lengthen) or from i
    forward to j (shorten) without a seam: the bars on both sides of the jump match."""
    n = len(bars)
    out = []
    last = end_bar if end_bar else n - 1
    for i in range(1, last):
        for j in range(i + MIN_LOOP_BARS, last + 1):
            if j >= n:
                break
            after = sim[i, j]
            before = sim[i - 1, j - 1]
            score = (after + before) / 2
            if abs(bar_db[i] - bar_db[j]) > 3 or abs(bar_db[i - 1] - bar_db[j - 1]) > 3:
                continue
            if (j - i) % 4:
                score -= 0.05          # phrases are 4/8 bars; a 5-bar loop breaks the phrasing
            if score >= SEAM_GOOD:
                out.append({"from": int(i), "to": int(j), "start": round(float(bars[i]), 3),
                            "end": round(float(bars[j]), 3), "bars": int(j - i), "score": round(float(score), 3)})
    out.sort(key=lambda x: -x["score"])
    keep: list[dict] = []
    for c in out:                      # drop near-duplicates of a better candidate
        if all(abs(c["from"] - k["from"]) + abs(c["to"] - k["to"]) > 2 for k in keep):
            keep.append(c)
        if len(keep) >= 24:
            break
    return keep
