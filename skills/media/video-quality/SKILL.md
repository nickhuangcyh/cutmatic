---
name: video-quality
description: Rate every shot of raw footage for technical usability — sharpness/focus, camera shake (jitter, not smooth pans), exposure (black, blown, crushed) and faces — and mark which shots are usable, plus the best 2-second window inside long takes. Writes `.edit/analysis/<clip>/quality.json`. Use this whenever someone wants to weed out bad clips, find blurry or shaky shots, pre-filter hours of travel footage before picking B-roll, or asks "which of my clips are usable", "幫我挑掉模糊、晃動的鏡頭", "篩選可用素材". Part of the vlog editing pipeline (after video-scenes, before video-describe). It judges technical quality only, never whether a shot is interesting.
compatibility: Requires uv and existing `.edit/media/index.json` (video-ingest) and `.edit/analysis/<clip>/scenes.json` (video-scenes). Python deps (OpenCV, numpy) are installed by uv.
---

# video-quality

A cheap, local pre-filter. Its job is to make the expensive step — an agent
actually looking at pictures (video-describe) — affordable on hours of footage by
dropping shots no editor would use. When in doubt it keeps a shot: a false
"unusable" hides footage from the director, which is worse than a false "usable".

## Steps

1. Needs `scenes.json` for each clip. If the script says they are missing, run the
   video-scenes skill first.
2. Run from the footage folder:
   ```bash
   uv run scripts/quality.py
   ```
   Clips whose shots have not changed are skipped. Options:
   - `--min-score 0.45` — the usable threshold (0–1). Lower it (0.35) for run-and-gun
     travel footage where everything is a bit shaky; raise it for a polished piece.
   - `--media ID ...` — only some clips. `--force` — rescore everything.
3. Report the summary line (usable shots / minutes, most common problems). If more
   than half the footage is rejected, say so and suggest a lower `--min-score`
   rather than silently dropping most of the trip.

## Reading quality.json

Per shot (schema `references/schemas/quality.schema.json`):

| Field | Meaning |
|---|---|
| `score`, `usable` | Weighted 0.40 sharpness + 0.35 stability + 0.25 exposure. Usable if score ≥ threshold, ≥ 1 s long, and not black, severely blurry or severely shaky (each of those rejects on its own). |
| `sharpness`, `sharpness_raw` | Laplacian variance on a 480 px frame (`sharpness_raw`), log-scaled to 0–1 (≈40 → 0, ≈800 → 1). Low = out of focus or motion blur. |
| `stability`, `shake_pct` | High-frequency shake measured on bursts of 5 consecutive frames, after removing smooth motion — so walking, panning and turning with a gimbal still score high. `shake_pct` is RMS jitter as % of frame width. |
| `exposure` | Penalises mean brightness outside the normal range and clipped highlights/shadows. Log/HDR input (from the ingest colour guess) uses a flatter expected range. |
| `faces` | Max faces seen in sampled frames (YuNet detector, bundled in `assets/models/`) — a hint for selfie/talking or people shots. |
| `best_range` | For shots longer than 3 s: the best-scoring `[start, end]` window of ~2 s, in source seconds. |
| `reasons` | Plain-language problems: `blurry / out of focus`, `shaky`, `underexposed`, `blown highlights`, `black or nearly black`, `too short (< 1 s)`. |

## Limits worth knowing

- The thresholds are heuristics. Intentional style (night shots, motion-blur
  pans, handheld energy) can score low; the director may still choose such shots
  when the story needs them, so `usable: false` means "skip by default", not "delete".
- Busy scenes with lots of motion in frame (crowds, traffic, waves) can read as shake.
- Talking shots are scored like any other; whether the *speech* is good is decided
  from the transcript, not here.
