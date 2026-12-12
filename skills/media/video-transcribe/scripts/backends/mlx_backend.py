"""mlx-whisper: fastest local option on Apple Silicon (runs on the GPU via MLX)."""

from __future__ import annotations

import importlib.util

DEFAULT_MODEL = "mlx-community/whisper-large-v3-turbo"
FALLBACK_MODEL = "mlx-community/whisper-large-v3-mlx"  # slower but drops less fast speech; see transcribe.py


class MlxWhisper:
    name = "mlx-whisper"
    fallback_model = FALLBACK_MODEL

    def __init__(self, model: str | None = None):
        self.model = model or DEFAULT_MODEL

    def available(self) -> tuple[bool, str]:
        from . import is_apple_silicon
        if not is_apple_silicon():
            return False, "needs an Apple Silicon Mac"
        if importlib.util.find_spec("mlx_whisper") is None:
            return False, "mlx-whisper is not installed (it is declared in the script header; run with `uv run`)"
        return True, "ok"

    def transcribe(self, wav: str, language: str | None, prompt: str | None) -> tuple[list[dict], str]:
        import mlx_whisper

        r = mlx_whisper.transcribe(
            wav, path_or_hf_repo=self.model, language=language, initial_prompt=prompt or None,
            word_timestamps=True, condition_on_previous_text=False,
            hallucination_silence_threshold=2.0, verbose=None,
        )
        segs = []
        for s in r.get("segments", []):
            segs.append({
                "start": float(s["start"]), "end": float(s["end"]), "text": s["text"].strip(),
                "words": [{"start": float(w["start"]), "end": float(w["end"]), "text": w["word"].strip(),
                           "prob": float(w.get("probability", 0.0))} for w in s.get("words", []) if w["word"].strip()],
                "avg_logprob": s.get("avg_logprob"), "no_speech_prob": s.get("no_speech_prob"),
                "compression_ratio": s.get("compression_ratio"),
            })
        return segs, r.get("language") or language or "unknown"
