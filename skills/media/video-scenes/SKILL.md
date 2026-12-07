---
name: video-scenes
description: >-
  Split footage into shots and make labelled contact sheets an agent (or a person) can scan at a glance — detects hard cuts with PySceneDetect, breaks long takes into ~15 s sub-shots, saves 3 keyframes per shot and writes `.edit/analysis/<clip>/scenes.json` plus `sheet-NN.jpg` grids. Use this whenever footage needs to be looked at shot by shot: before choosing B-roll, before describing or rating clips, when someone asks "what shots do I have", "find the cuts", "make a contact sheet / thumbnails of my clips", "幫我切鏡頭", "做縮圖總覽". Part of the vlog editing pipeline (runs after video-ingest). Not for judging quality or meaning — video-quality and video-describe do that.
compatibility: Requires ffmpeg, uv, and an existing `.edit/media/index.json` from video-ingest. Python deps (PySceneDetect, OpenCV, Pillow) are installed by uv.
---

# video-scenes

Gives every later step a shared vocabulary of **shot ids** (`<media>:s001`) with
exact start/end times and pictures. The director picks shots by id; video-quality
scores them; video-describe looks at the sheets.

## Steps

1. Make sure `.edit/media/index.json` exists. If not, run the video-ingest skill
   first — this skill reads proxies from it and refuses to guess.
2. First run on a machine: `uv run scripts/check_setup.py` (the first call downloads
   OpenCV, ~40 MB; mention it if the network is slow).
3. Run from the footage folder:
   ```bash
   uv run scripts/scenes.py
   ```
   Already-processed clips are skipped unless their proxy changed. Useful options:
   - `--media ID ...` — only some clips (e.g. new ones, or a re-run after tuning).
   - `--threshold 2.0` — more sensitive (fast pans, dim scenes); `4.0` — fewer false cuts
     (handheld walking shots, flicker). Default 3.0 suits vlog footage.
   - `--max-shot 15` — long takes are split into sub-shots of about this length so the
     director can pick the good 4 seconds of a 3-minute walk. `0` disables splitting.
4. Report: number of shots per clip and where the sheets are. Don't paste the JSON.

## Reading the output

`.edit/analysis/<id>/scenes.json` (schema `references/schemas/scenes.schema.json`):

- `shots[]`: `id`, `start`, `end` (source seconds), `split_from_long_take`, and
  `keyframes[]` (`t`, image `path`) at 15 %, 50 % and 85 % of the shot.
- `sheets[]`: each `sheet-NN.jpg` shows up to 20 shots, two per row, three frames per
  shot, labelled `s003  00:12.4 - 00:16.0`. The label's `sNNN` maps to `<media>:sNNN`.

When you look at sheets yourself, read one sheet per image call; they are sized
(~1920 px) so the labels stay legible after the model's image downscaling.

## Notes

- Shot boundaries are where the *picture* changes. Speech boundaries come from
  video-transcribe; the director combines both when choosing in/out points.
- Detections shorter than 0.6 s merge into the previous shot (flashes, whip-pans).
- If detection fails on a clip it is reported and skipped; the rest still finish.
