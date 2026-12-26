---
name: audio-master
description: >-
  Mix and master a vlog's sound from its locked edit — clean up the voice (rumble, wind hiss, uneven levels), keep natural sound quietly under the music, duck the background music under talking (from the transcript's word timings, so wind and footsteps never pump it) and bring it up where nobody talks, then master the whole film to YouTube loudness (−14 LUFS, true peak −3 dBTP in the master so the rendered file stays ≤ −1). Writes `.edit/audio/mix.wav` with a report of levels and measurements, and the cleaned stems. Use this whenever the sound of an edited video needs finishing: "混音", "配樂講話時壓低", "人聲太小聲", "音樂太大聲蓋過講話", "響度標準化", "duck the music", "master the audio", "make it -14 LUFS", or as gate 4 of the vlog pipeline once the music is placed. Not for choosing or fitting music (music-library) and not for cutting the edit (vlog-director).
compatibility: Needs uv and ffmpeg (loudnorm, ebur128, afftdn, acompressor — all in a standard build). Reads `.edit/timeline.json` (captions locked), the transcripts and the music blocks placed by music-library.
---

# audio-master

The sound department of the vlog pipeline. It changes no edit decision: it takes the
locked timeline — which clips are voice, which are natural sound (ambience), where each
music block sits — and makes one finished soundtrack.

## Steps

1. First run on a machine: `uv run scripts/check_setup.py`.
2. In the footage folder: `uv run scripts/mix.py`. It refuses until the captions are
   locked (gate 3): the picture and the music must not move after the mix. Without
   music on the timeline it mixes voice and natural sound only and says so — if music was
   intended, run music-library `place` first.
3. Read what it prints and tell the user in plain words:
   - the loudness it reached (−14 LUFS, true peak) — this is what YouTube plays at, so
     the video won't be turned down or sound quiet next to others;
   - how far the voice stays above the music while talking (aimed at 18 dB);
   - every warning (e.g. a loud, busy music block where the voice only clears it by a
     few dB → lower that block's `gain_db` in `.edit/plan/music.json`, place, mix again).
4. Next: video-render `--preview`, then video-qc on the preview. The user judges the mix
   by watching the preview (gate 4) — numbers don't replace ears.

## How it mixes (the user's choices, 2026-12)

| | Level (relative to the voice) | Why |
|---|---|---|
| Voice | reference, cleaned lightly | high-pass 80 Hz, light noise reduction that tracks wind, gentle compression — natural, never "underwater" |
| Music while talking | −18 dB (`--duck`) | heard as mood, never competing with words |
| Music where nobody talks | −4 dB (`--music-up`) | the music leads in scenery and walking shots |
| Natural sound (ambience clips) | −12 dB (`--ambience`) | wind, steps, birds stay quietly under the music for presence |

- **Talking** = the words of voice clips mapped onto the output; words less than 1.2 s
  apart are one stretch, so the music doesn't bob up between sentences. It goes down
  0.3 s before the first word and comes back over 0.8 s after the last.
- Every music block is first set by its loud bars (90th percentile of its 3-second
  loudness), so a loud track and a quiet one sit alike and a fading ending or quiet intro
  can't push the loud bars over the voice; a block's `gain_db` (music.json) nudges it.
- **Mastering**: two-pass loudnorm to −14 LUFS with true peak −3 dBTP, linear (the
  whole mix moves together, the balance above stays). AAC encoding raises peaks by
  0.5–1.5 dB (measured: −1.5 → −1.1 on an 11-min vlog, −2.0 → −0.5 on a voiceover in a
  23-min one), so −3 in `mix.wav` keeps the rendered file under video-qc's limit of
  ≤ −1.0 dBTP, which it measures on the render, not on the mix.
- If the user wants it different ("音樂再小聲一點", "講話時音樂再大聲一點", "人聲處理強一點"),
  rerun with `--duck`, `--music-up`, `--ambience` or `--voice strong|none`. The choice is
  stored on the timeline (`mix`) and stays until it is changed; give the option again to
  change it back. With video-studio installed the user sets the same levels by ear first
  (or you do with its `studio.py op`), and one mix at the end is enough.
- **Channel defaults**: where this video has no choice of its own, the levels come from
  the linked channel's `edit.mix` (youtube-metadata `metadata.py channel edit --set
  mix.duck_db=22`), else the table above. The script prints each level with its source
  (flag, kept from the earlier mix, channel, default) and `mix.json` records it in
  `settings.source`. If the user wants a level for every video of the series, save it to
  the channel rather than passing the flag each time.
- "Voice over music while talking" is measured where the voice actually sounds (pauses
  between sentences excluded), so it reads close to `--duck`.

## Files

- `.edit/audio/mix.wav` — 48 kHz, 24-bit stereo, as long as the timeline.
- `.edit/audio/mix.json` — schema `references/schemas/mix.schema.json`: the timeline
  revision and `audio_key` it was made from (video-render refuses a stale mix), settings,
  measured loudness / true peak / range, voice-over-music while talking, warnings.
- `.edit/audio/stems/voice.wav`, `ambience.wav` — cleaned, unmixed, for an editor.
