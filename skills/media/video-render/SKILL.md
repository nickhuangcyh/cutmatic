---
name: video-render
description: Render the edit in `.edit/timeline.json` to a video file. `--roughcut` makes the review-gate-2 rough cut — 720p from proxies, original sound only, with scene, clip id and source/output timecodes burned in so the user can point at moments ("S03 的第二個鏡頭換掉", "02:14 那段太長") — and writes `.edit/render/roughcut.mp4` plus a `roughcut.json` sidecar for video-qc. Handles main + overlay (B-roll) tracks, transitions, speed, J/L cuts; caches segments so re-renders after small edits are fast. Use this whenever a timeline needs to become a watchable video: "render the rough cut", "輸出粗剪", "讓我看看剪出來的樣子", "重新輸出", after every timeline revision. Part of the vlog editing pipeline; never decides what to cut (vlog-director does) and never measures quality (video-qc does).
compatibility: Needs ffmpeg (with drawtext for burn-in; on macOS `brew install ffmpeg-full`), uv, and `.edit/timeline.json` + `.edit/media/index.json`. A Chinese font is found automatically (PingFang/Heiti on macOS, Noto CJK on Linux) or set with EDITKIT_FONT.
---

# video-render

Turns the timeline (the single source of truth for the cut) into pixels. It does not
change the timeline and does not judge the result.

## Steps

1. Check `.edit/timeline.json` exists and validates. If it doesn't, the edit hasn't been
   made yet — that's vlog-director's job, not this skill's.
2. First run on a machine: `uv run scripts/check_setup.py`.
3. Render from the footage folder:
   ```bash
   uv run scripts/render.py --roughcut
   ```
   Options: `--no-burnin` (clean picture), `--jobs N` (parallel segments, default 4),
   `--out PATH`.
4. Run video-qc on the result (`.edit/render/roughcut.mp4`) before showing it to the
   user. A render that fails qc goes back to whoever owns the failing check.
5. Report the file, its length and the timeline revision it shows. Pass on any warnings
   the script printed (missing font, clipped sound where clips overlap).

## What the rough cut shows

- **Top band:** `S03 二子坪 | c012 DJI_0655  src 00:00:12.400` — scene id and title,
  clip id, source media and the running source timecode. These are the names the user
  and the director use when talking about changes.
- **Bottom right:** the running output timecode.
- Picture comes from proxies (fast, already rotated and tone-mapped); sound from the
  original files. Vertical clips are pillarboxed. Transitions are shown as cuts at the
  start of the overlap (the sound crossfades) — the rough cut is for judging the story
  and timing; transition looks come with the preview render.
- Not in the rough cut by design: colour grading, music, captions, graphics, zoom/crop
  transforms. Those belong to later gates.

## Timeline features it understands

`track` main/overlay (overlay = B-roll on top, muted unless `audio.role` says otherwise),
`transition_in` (overlap length), `speed`, `audio.role` (voice / ambience / mute),
`audio.gain_db`, `audio.j_cut` / `audio.l_cut`. Positions (`at`) of main clips are
computed, so the director never does that arithmetic.

## Notes

- Segments are cached under `.edit/cache/render/roughcut/`, keyed by everything that
  affects them; only changed spans are re-rendered. Delete that folder to force a full
  render.
- `roughcut.json` (schema `references/schemas/render.schema.json`) records the timeline
  revision, frame count, burn-in bands, intentional black ranges and which clip is on
  screen when — video-qc uses it to name the clip behind a problem.
- `--preview` and `--final` (colour, music, captions, graphics, full resolution) arrive
  with Phase 2.
