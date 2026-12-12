"""Groq API (hosted whisper-large-v3-turbo). Fast and cheap, but uploads the audio.

Only used when the user explicitly picks `--backend groq` and has GROQ_API_KEY set.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path

URL = "https://api.groq.com/openai/v1/audio/transcriptions"
DEFAULT_MODEL = "whisper-large-v3-turbo"
FALLBACK_MODEL = "whisper-large-v3"  # slower but drops less fast speech; see transcribe.py
MAX_BYTES = 24 * 1024 * 1024


class GroqWhisper:
    name = "groq"
    fallback_model = FALLBACK_MODEL

    def __init__(self, model: str | None = None):
        self.model = model or DEFAULT_MODEL

    def available(self) -> tuple[bool, str]:
        if not os.environ.get("GROQ_API_KEY"):
            return False, "GROQ_API_KEY is not set"
        return True, "ok"

    def transcribe(self, wav: str, language: str | None, prompt: str | None) -> tuple[list[dict], str]:
        import httpx
        from editkit import ffmpeg  # FLAC keeps uploads ~4x smaller than WAV

        with tempfile.TemporaryDirectory() as td:
            flac = Path(td) / "audio.flac"
            subprocess.run([ffmpeg.require(), "-loglevel", "error", "-y", "-i", wav, "-c:a", "flac", str(flac)], check=True)
            if flac.stat().st_size > MAX_BYTES:
                raise RuntimeError("clip is too long for one Groq request (25 MB); use a local backend for it")
            data = {"model": self.model, "response_format": "verbose_json",
                    "timestamp_granularities[]": ["word", "segment"]}
            if language:
                data["language"] = language
            if prompt:
                data["prompt"] = prompt[:800]
            with open(flac, "rb") as f:
                r = httpx.post(URL, headers={"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"},
                               data=data, files={"file": ("audio.flac", f, "audio/flac")}, timeout=300)
        if r.status_code != 200:
            raise RuntimeError(f"Groq API error {r.status_code}: {r.text[:300]}")
        body = r.json()
        words = [{"start": float(w["start"]), "end": float(w["end"]), "text": w["word"].strip(), "prob": None}
                 for w in body.get("words", []) if w["word"].strip()]
        segs = []
        for s in body.get("segments", []):
            st, en = float(s["start"]), float(s["end"])
            segs.append({
                "start": st, "end": en, "text": s["text"].strip(),
                "words": [w for w in words if st - 0.05 <= (w["start"] + w["end"]) / 2 <= en + 0.05],
                "avg_logprob": s.get("avg_logprob"), "no_speech_prob": s.get("no_speech_prob"),
                "compression_ratio": s.get("compression_ratio"),
            })
        return segs, body.get("language") or language or "unknown"


if __name__ == "__main__":  # pragma: no cover
    print(json.dumps({"url": URL, "model": DEFAULT_MODEL}))
