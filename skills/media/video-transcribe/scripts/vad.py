"""Voice activity detection with Silero VAD v5 (ONNX, bundled in assets/models/).

Whisper invents text over silence, wind and music ("Thank you.", "謝謝觀看"). Knowing
where a human voice actually is lets us drop those segments, and gives the director
reliable "someone is talking here" intervals.
"""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

MODEL = Path(__file__).resolve().parent.parent / "assets" / "models" / "silero_vad.onnx"
SR = 16000
CHUNK = 512          # samples per step at 16 kHz (32 ms)
CONTEXT = 64         # samples of the previous chunk the v5 model expects in front


def read_wav(path: str) -> np.ndarray:
    with wave.open(path, "rb") as w:
        if w.getframerate() != SR or w.getnchannels() != 1 or w.getsampwidth() != 2:
            raise ValueError("expected 16 kHz mono 16-bit WAV")
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0


def speech_probs(audio: np.ndarray) -> np.ndarray:
    import onnxruntime as ort

    opts = ort.SessionOptions()
    opts.inter_op_num_threads = opts.intra_op_num_threads = 1
    sess = ort.InferenceSession(str(MODEL), sess_options=opts, providers=["CPUExecutionProvider"])
    state = np.zeros((2, 1, 128), dtype=np.float32)
    ctx = np.zeros((1, CONTEXT), dtype=np.float32)
    sr = np.array(SR, dtype=np.int64)
    n = int(np.ceil(len(audio) / CHUNK))
    pad = np.pad(audio, (0, n * CHUNK - len(audio)))
    out = np.empty(n, dtype=np.float32)
    for i in range(n):
        x = pad[i * CHUNK:(i + 1) * CHUNK][None, :]
        p, state = sess.run(None, {"input": np.concatenate([ctx, x], axis=1), "state": state, "sr": sr})
        ctx = x[:, -CONTEXT:]
        out[i] = p[0, 0]
    return out


def speech_intervals(wav: str, threshold: float = 0.5, min_speech: float = 0.25,
                     min_silence: float = 0.3, pad: float = 0.1) -> list[list[float]]:
    """[[start, end], ...] in seconds where someone is speaking (Silero's usual hysteresis)."""
    audio = read_wav(wav)
    if len(audio) == 0:
        return []
    probs = speech_probs(audio)
    step = CHUNK / SR
    neg = threshold - 0.15
    out, start, silence_since = [], None, None
    for i, p in enumerate(probs):
        t = i * step
        if p >= threshold:
            silence_since = None
            if start is None:
                start = t
        elif start is not None and p < neg:
            if silence_since is None:
                silence_since = t
            if t - silence_since >= min_silence:
                if silence_since - start >= min_speech:
                    out.append([start, silence_since])
                start, silence_since = None, None
    if start is not None:
        end = len(probs) * step
        if end - start >= min_speech:
            out.append([start, end])
    dur = len(audio) / SR
    return [[round(max(0.0, s - pad), 3), round(min(dur, e + pad), 3)] for s, e in out]


def overlap(a0: float, a1: float, intervals: list[list[float]]) -> float:
    """Fraction of [a0, a1] covered by intervals."""
    if a1 <= a0:
        return 0.0
    cov = sum(max(0.0, min(a1, e) - max(a0, s)) for s, e in intervals)
    return min(1.0, cov / (a1 - a0))
