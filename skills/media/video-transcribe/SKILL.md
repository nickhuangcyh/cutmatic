---
name: video-transcribe
description: >-
  Transcribe the speech in raw video clips into word-timed text (every word gets a start/end time and a stable id) using local Whisper (mlx-whisper on Apple Silicon, faster-whisper elsewhere) or the Groq API, with Traditional Chinese output, proper-noun hints from a glossary, removal of Whisper's invented phrases on silence, and flags for filler words, stutters and retakes. Writes `.edit/analysis/<clip>/transcript.json` + a readable `transcript.txt`. Use this whenever someone wants to know what was said in their footage, find the talking parts, prepare captions/subtitles, spot "um"s and repeated takes, or says "轉逐字稿", "語音轉文字", "幫我聽素材在講什麼", "transcribe my clips". Part of the vlog editing pipeline: it runs on raw clips *before* editing; captions for the final cut are produced later by mapping these words, never by re-transcribing.
compatibility: Requires ffmpeg, uv and `.edit/media/index.json` from video-ingest. Local models download on first use (~1.6 GB). Groq needs GROQ_API_KEY and uploads audio.
---

# video-transcribe

Produces the words the whole edit is built on: the director reads them to choose
what to keep, and video-captions later maps the same words onto the final cut. So
transcription happens **once, on the raw clips**, with full context.

## Steps

1. `.edit/media/index.json` must exist (run video-ingest first).
2. First run on a machine: `uv run scripts/check_setup.py`. Tell the user the
   first transcription downloads a ~1.6 GB model.
3. **Give the model hints — this is the cheapest accuracy win.** If `.edit/project.json`
   exists, its `brief`, `language` and `glossary` are used automatically. If it does
   not, and the user mentioned names, places or jargon ("台北大縱走", "Osmo Pocket",
   a friend's name), create a minimal one first:
   ```json
   {"version": 1, "brief": "台北大縱走第二段登山 vlog", "language": "zh",
    "glossary": [{"term": "台北大縱走"}, {"term": "風櫃嘴"}]}
   ```
   Set `language` when the footage is in one known language: auto-detection on short
   clips sometimes guesses Japanese or Cantonese for Mandarin. Place names are the most
   common errors (二指坪 for 二子坪, 小遊坑 for 小油坑) and adding them to the glossary
   fixes them, so ask the user for the route or locations when the brief mentions a trip.
4. Run from the footage folder:
   ```bash
   uv run scripts/transcribe.py
   ```
   - Backends: `auto` (default) = mlx-whisper on Apple Silicon, faster-whisper elsewhere.
     `--backend groq` only when the user asks for it — it uploads their audio to Groq.
   - Unchanged clips are skipped; changing the glossary, language or backend re-runs them.
   - `--language zh`, `--media ID ...`, `--model ...`, `--force` as needed.
5. Report briefly: how many clips contain speech, detected languages, flags found
   (fillers, retakes), clips without audio, and anything dropped as a hallucination.
   Point to `transcript.txt` files for reading; don't paste whole transcripts.

## What the transcript contains

`.edit/analysis/<id>/transcript.json` (schema `references/schemas/transcript.schema.json`):

- `speech`: `[[start, end], ...]` where a human voice is detected (Silero VAD, bundled).
  Clips with no voice are not sent to Whisper at all — that is what stops Whisper from
  inventing "Thank you." over wind and music.
- `segments[]`: sentence-sized units (split at 。！？, pauses and long runs, independent of
  the backend) — `id` (`<media>:sNNNN`), `start`/`end` in **source seconds**, `text`,
  `words[]` (`id` = `<media>:wNNNNN`, `start`, `end`, `text`, `prob`), optional `flags`:
  - `filler` — 嗯/呃/欸/um/uh…; the word itself also carries `"filler": true`. Words that
    are also real words (那個 就是 然後 對) count only alone or repeated. Sentence particles
    (啊 喔 耶 啦 吧…) are the speaker's tone ("這邊超陡啊") and count only as a hesitation —
    a segment on their own, or opening one with a pause after.
  - `stutter` — a restart: a word repeated after a gap or three times ("我… 我們", "我我我們");
    Latin words repeated at all ("the the"). A Chinese character repeated in one breath is
    a word, not a stutter ("散步步道", "走走看", "遠遠的").

  These flags decide what the editor cuts out of the audio, so they lean towards keeping: a
  stutter left in is a small blemish, a syllable cut by mistake is an audible jump.
  - `retake_candidate` — an earlier attempt at a line said again later (possibly in the
    next clip); `retake_of` points at the later segment. Editors keep the last take.
  - `low_confidence` — average word probability under 0.45; worth a listen.
- `speech_ratio` — share of the clip with voice; ≥ 0.3 usually means a talking clip.
- `dropped[]` — segments removed with a `dropped_reason`: outside detected voice, known
  Whisper inventions ("字幕由Amara.org社區提供", "謝謝觀看"), stock phrases ("Thank you")
  with very low confidence, Latin gibberish in a Chinese clip, repetition loops. Check
  these if the user says words are missing.
- Chinese is converted to Taiwan Traditional with OpenCC `s2twp` (vocabulary too:
  软件 → 軟體), using everyday 台 rather than formal 臺, never changing the spelling of a
  glossary term, and with full-width punctuation. `caption_script: "zh-Hans"` in
  `project.json` keeps Simplified.

Word ids never change for a transcript, which is what lets caption corrections made
at review gate 3 survive later re-cuts.

## Limits

- Whisper is weak on overlapping voices, heavy wind and music; such clips get
  `low_confidence` or few words. Recognition errors are expected — they are fixed at
  the caption review gate, not by re-running with different settings repeatedly.
- No speaker labels yet (who said what).
