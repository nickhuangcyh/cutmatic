"""faster-whisper (CTranslate2): local backend for Linux, Windows and Intel Macs."""

from __future__ import annotations

import importlib.util

DEFAULT_MODEL = "large-v3-turbo"
FALLBACK_MODEL = "large-v3"  # slower but drops less fast speech; see transcribe.py


class FasterWhisper:
    name = "faster-whisper"
    fallback_model = FALLBACK_MODEL

    def __init__(self, model: str | None = None):
        self.model = model or DEFAULT_MODEL
        self._m = None

    def available(self) -> tuple[bool, str]:
        if importlib.util.find_spec("faster_whisper") is None:
            return False, "faster-whisper is not installed (declared in the script header; run with `uv run`)"
        return True, "ok"

    def transcribe(self, wav: str, language: str | None, prompt: str | None) -> tuple[list[dict], str]:
        from faster_whisper import WhisperModel

        if self._m is None:
            self._m = WhisperModel(self.model, device="auto", compute_type="auto")
        it, info = self._m.transcribe(
            wav, language=language, initial_prompt=prompt or None, word_timestamps=True,
            condition_on_previous_text=False, vad_filter=True,
        )
        segs = []
        for s in it:
            segs.append({
                "start": float(s.start), "end": float(s.end), "text": s.text.strip(),
                "words": [{"start": float(w.start), "end": float(w.end), "text": w.word.strip(),
                           "prob": float(w.probability)} for w in (s.words or []) if w.word.strip()],
                "avg_logprob": s.avg_logprob, "no_speech_prob": s.no_speech_prob,
                "compression_ratio": s.compression_ratio,
            })
        return segs, info.language or language or "unknown"
