"""Speech-to-text backends behind one small interface (open for extension, closed for change).

Every backend turns a 16 kHz mono WAV into a list of raw segments:

    {"start": float, "end": float, "text": str,
     "words": [{"start": float, "end": float, "text": str, "prob": float | None}],
     "avg_logprob": float | None, "no_speech_prob": float | None, "compression_ratio": float | None}

To add a backend: create `backends/<name>.py` with a class that has `name`, `model`,
`available() -> (bool, str)` and `transcribe(wav, language, prompt) -> (segments, language)`,
then register it in BACKENDS below. Nothing else changes.
"""

from __future__ import annotations

import importlib
import platform
import sys

# name -> (module, class). Order = preference for "auto".
BACKENDS = {
    "mlx": ("backends.mlx_backend", "MlxWhisper"),
    "faster": ("backends.faster_backend", "FasterWhisper"),
    "groq": ("backends.groq_backend", "GroqWhisper"),
}


def is_apple_silicon() -> bool:
    return sys.platform == "darwin" and platform.machine() == "arm64"


def load(name: str, **kw):
    mod, cls = BACKENDS[name]
    return getattr(importlib.import_module(mod), cls)(**kw)


def choose(requested: str = "auto", **kw):
    """Return a ready backend. `auto` = local first (mlx on Apple Silicon, else faster-whisper).

    Cloud backends are never picked automatically: they upload the user's audio.
    """
    if requested != "auto":
        b = load(requested, **kw)
        ok, why = b.available()
        if not ok:
            raise RuntimeError(f"backend '{requested}' is not available: {why}")
        return b
    order = ["mlx", "faster"] if is_apple_silicon() else ["faster"]
    reasons = []
    for name in order:
        b = load(name, **kw)
        ok, why = b.available()
        if ok:
            return b
        reasons.append(f"{name}: {why}")
    raise RuntimeError("no local speech-to-text backend available — " + "; ".join(reasons))
