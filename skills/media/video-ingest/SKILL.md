---
name: video-ingest
description: Catalogue a folder of raw video footage before editing — probes every clip (duration, fps, VFR, rotation, codec, audio), reads capture time, GPS and camera model, guesses the colour mode (Rec.709, HLG, PQ, DJI D-Log M / other log) and makes fast 720p constant-frame-rate proxies, all written to `.edit/media/index.json`. Use this whenever someone wants to see what footage they have, import or index clips, make proxies, check which clips are log or HDR, or is starting any automated edit of a footage folder (it is the first step of the vlog editing pipeline). Triggers on "what's in this folder", "index my footage", "make proxies", "素材建檔", "幫我看這些素材", "產生 proxy". Not for cutting, transcribing or rendering — other skills do that.
compatibility: Requires ffmpeg + ffprobe and uv (scripts declare their own Python deps). Optional ffmpeg-full for HDR tone-mapped proxies.
---

# video-ingest

Turns a messy footage folder into one trustworthy catalogue that every later step
(transcribe, scenes, quality, the director) reads instead of re-probing files.
It is read-only towards the originals: it writes only inside `<footage>/.edit/`.

## Steps

1. **Check the machine** (first run only, or if a command fails):
   `uv run scripts/check_setup.py`. If it reports missing items, show the user the
   `fix:` lines and stop — a half-built catalogue misleads every later step.

2. **Run the catalogue** from the footage folder (or pass `--root`):
   ```bash
   uv run scripts/ingest.py
   ```
   - Re-running is cheap and safe: unchanged files (same size and mtime) are reused.
     Use `--force` only when the user asks to rebuild everything.
   - `--no-proxy` when the user only wants an inventory. Proxies take roughly
     real-time / 5 on Apple Silicon; tell the user before starting a multi-hour folder.
   - Music in a `music/` or `bgm/` folder is skipped on purpose — that belongs to music-library.

3. **Report back in plain words**, from the summary the script prints:
   how many clips and minutes, how many shooting days (clips without a capture time are listed separately and not counted), which cameras, the colour-mode mix,
   and anything needing attention. Keep it short; the details live in the JSON.

4. **Settle the colour mode — asking is better than guessing.** D-Log M is not
   written into file metadata, and image statistics overlap heavily with normal
   footage (green forests and grey concrete are naturally low-saturation). So:
   - If the user already said how they shot ("all normal mode", "the Pocket was in
     D-Log M"), record it — it beats any guess:
     ```bash
     uv run scripts/ingest.py --assume-color rec709                      # everything
     uv run scripts/ingest.py --assume-color dlogm --for-device Pocket   # one camera
     uv run scripts/ingest.py --assume-color rec709 --media DJI_0106 DJI_0111   # these clips
     ```
     This sets `color.confidence` to 1.0 with evidence `"stated by user"`; later steps treat it as fact.
   - Otherwise, if the summary lists `colour space uncertain`, look at a frame of
     those clips yourself:
     ```bash
     ffmpeg -loglevel error -ss 5 -i .edit/proxies/<id>.mp4 -frames:v 1 -y /tmp/<id>.jpg
     ```
     Log looks grey and washed-out even in bright, colourful scenes; a dull subject
     (concrete, fog, shade) in normal mode still has deep blacks and real contrast.
     **Night footage** is flat and grey in numbers too: one dark clip among normal ones
     from the same camera is almost always normal footage.
     If you can tell, re-run with `--assume-color` for those devices or clips (`--media`);
     if not, ask the user which mode they shot in. Don't silently leave uncertain clips:
     the final render draws a "log" clip from its 720p proxy, so it looks soft.

## What the catalogue contains

Each entry in `.edit/media/index.json` (schema: `references/schemas/media-index.schema.json`):

| Field | Meaning / how it is used later |
|---|---|
| `id` | Stable media id (file stem, de-duplicated). Every other file in `.edit/` refers to clips by this id. |
| `duration`, `fps`, `vfr` | VFR phone clips get CFR proxies so cuts land on real frames. |
| `rotation`, `display_width/height` | Portrait phone clips are stored landscape + a rotation tag. |
| `color.guess` / `confidence` / `evidence` | Input colour of the clip: `rec709`, `hlg`, `pq`, `dlogm`, `log_other`, `unknown`. |
| `creation_time` + `creation_time_source` | Orders clips and groups them into days. `metadata` > `filename` > `mtime` in trust. |
| `gps`, `device` | Groups clips by location and camera. |
| `proxy` | 720p (short side) H.264 CFR ≤ 30 fps; used for analysis and rough-cut renders. Final renders use originals. |
| `warnings` | Human-readable problems worth mentioning to the user. |

## Things that commonly go wrong

- **Wrong capture times.** Some cameras write local time labelled as UTC. If clips
  from two cameras are hours apart when they were shot together, tell the user;
  don't silently shift times.
- **ffprobe cannot read a file** (corrupt or still copying): it is skipped and named
  in the log. Mention it instead of failing the whole run.
- **HDR proxies look washed out**: the ffmpeg build lacks `zscale`. Editing decisions
  still work; check_setup prints how to get a full build.
