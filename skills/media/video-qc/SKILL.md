---
name: video-qc
description: Measure a rendered video against the technical acceptance thresholds and write `.edit/qc/<render>.json` — never changes anything. Checks that the render matches the current timeline revision, duration (±1 frame), resolution, frame rate, audio present and in sync, no unintended black picture, no frozen picture and no word cut off mid-speech, naming the timeline clips behind each problem and which skill should fix it; on a preview or final render also loudness (−14 LUFS), true peak, clipping and whether the sound is the current mix; colour checks are listed for a later phase. Use this after every render and before showing a render to the user, or when someone asks "is the video OK", "check the render", "有沒有黑畫面/卡住", "檢查成片規格". Part of the vlog editing pipeline (after video-render); a failed report blocks the next review gate.
compatibility: Needs ffmpeg/ffprobe and uv. Works best with the `<video>.json` sidecar and `.edit/timeline.json` written by video-render and vlog-director, but can measure any video.
---

# video-qc

The definition of "technically acceptable", as numbers. It measures and reports; fixing
is always another skill's job, named in each failed check.

## Steps

1. Render first (video-render). Then, from the footage folder:
   ```bash
   uv run scripts/qc.py                       # .edit/render/roughcut.mp4
   uv run scripts/qc.py .edit/render/preview.mp4
   ```
2. Read the printed summary (the full report is `.edit/qc/<name>.json`, schema
   `references/schemas/qc-report.schema.json`). Exit code 0 = passed, 1 = failed.
3. On failure, route each failed check to its `owner_skill` with the listed clips and
   times, re-render, and run qc again. Don't show a failing render to the user as if it
   were done; if you show it anyway (e.g. to discuss a choice), say what failed.
4. Report pass/fail in one line per failed check, in plain words: "02:13–02:16 黑畫面，
   來自 c045（bad_black）".

## Look at the picture: contact sheets

qc measures; it can't see that a shot shows the wrong thing. `scripts/sheet.py` puts frames
on labelled sheets (`.edit/qc/sheets/`, clip id and time on each), so you can look at a
whole cut in a few pictures instead of writing a frame grabber each time:

```bash
uv run scripts/sheet.py                          # one frame per clip of the rough cut
uv run scripts/sheet.py --only c015 b027 --per 4 # 4 frames across each of these
uv run scripts/sheet.py --at 263.7 1:32.5        # these moments
uv run scripts/sheet.py --ends c131 c148         # where talking clips end, and what follows in the source
uv run scripts/sheet.py --source DJI_0775 DJI_0777:2:5 --step 0.5   # source clips
```

## Checks

| id | passes when | owner |
|---|---|---|
| `up_to_date` | the render's timeline revision equals the current one | video-render |
| `duration` | frame count = timeline duration ± 1 frame | video-render |
| `resolution`, `frame_rate` | match the render's intended size (sidecar) or the timeline | video-render |
| `audio_stream` | sound exists and is as long as the picture (±0.1 s) | video-render |
| `black_frames` | no black ≥ 0.25 s outside timeline gaps and dips to black | vlog-director |
| `freeze_frames` | no picture unchanged for ≥ 2 s | vlog-director |
| `speech_cut` | no word cut off or faded at a clip's sound edge (incl. crossfades); needs video-transcribe | vlog-director |
| `mix_up_to_date` | (preview/final) the sound is audio-master's mix of the current timeline | audio-master |
| `graphics_up_to_date` | (preview/final) the cards drawn in are the current `timeline.overlays`, rendered from the current `.edit/plan/graphics.json` | video-motion-graphics / video-render |
| `loudness`, `true_peak`, `audio_clipping` | (preview/final) -14 LUFS ±1, ≤ -1.0 dBTP measured on the rendered file, no sample at full scale | audio-master |
| captions | separately: `qc.py --captions` (also fails a caption with a word from project.json `avoid_terms`) | video-captions |
| `color_match` | neighbouring shots ΔE2000 < 5 (Phase 2) | video-color |

Checks not yet measured appear with `skipped: true`, so a report always says what it
did not check.

True peak: audio-master masters `mix.wav` to −3 dBTP, and the AAC encoding of the render
raises peaks by 0.5–1.5 dB, so the rendered file lands at about −2.5 to −1.5. qc measures
the rendered file and allows up to −1.0 dBTP. A `true_peak` failure means the mix needs
mastering again (audio-master), not a different limit here.

## Notes

- Burned-in text bands (from the sidecar) are cropped out before black/freeze detection —
  a running timecode would otherwise hide a frozen picture.
- Black or frozen picture in the *source* (a lens-cap moment, a tripod shot of a static
  sign with no noise) is reported too: the director decides whether it stays. A truly
  static shot is rare in real camera footage because sensor noise keeps frames changing.
- "Passed" means no technical defects, not a good story. Story is judged by the user at
  gates 1 and 2.
