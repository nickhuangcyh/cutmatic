---
name: video-render
description: >-
  Render the edit in `.edit/timeline.json` to a video file. `--roughcut` makes the review-gate-2 rough cut — 720p from proxies, original sound only, with scene, clip id and source/output timecodes burned in so the user can point at moments ("S03 的第二個鏡頭換掉", "02:14 那段太長") — and writes `.edit/render/roughcut.mp4` plus a `roughcut.json` sidecar for video-qc. `--preview` (gate 4, 1080p) and `--final` (full size) use the original footage, the on-screen cards of video-motion-graphics, audio-master's mix and the locked captions as a switchable subtitle track. Handles main + overlay (B-roll) tracks, transitions, speed, J/L cuts; caches segments so re-renders after small edits are fast. Use this whenever a timeline needs to become a watchable video: "render the rough cut", "輸出粗剪", "讓我看看剪出來的樣子", "重新輸出", "輸出預覽", "輸出成片", after every timeline revision. Part of the vlog editing pipeline; never decides what to cut (vlog-director does) and never measures quality (video-qc does).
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

- A clip whose media index entry has `redacted: {path, proxy}` (a same-length copy with
  faces or plates pixelated) is rendered from that copy; its sound still comes from the
  original. Exports and thumbnails do not know about it yet.
- Segments are cached under `.edit/cache/render/roughcut/`, keyed by everything that
  affects them; only changed spans are re-rendered. Delete that folder to force a full
  render.
- `roughcut.json` (schema `references/schemas/render.schema.json`) records the timeline
  revision, frame count, burn-in bands, intentional black ranges and which clip is on
  screen when — video-qc uses it to name the clip behind a problem.

## Preview and final (gate 4)

```bash
uv run scripts/render.py --preview     # 1080p, for the user to watch and judge the mix
uv run scripts/render.py --final       # full timeline size, for upload
```

- Refuse until the captions are locked and audio-master's `.edit/audio/mix.json` matches
  the timeline (revision and `audio_key`): the sound is that mix, never re-mixed here.
- Refuse when the disk is too full. A 23-min 4K final is ~7.8 GB, and its segments take
  as much again before they are joined; one failed with "No space left on device" at
  13 GB free. The script estimates what it will write (length × bitrate, segments plus
  the joined file) and, when that is more than the free space, lists what can be deleted
  safely with sizes: other modes' segment caches (`.edit/cache/render/<mode>/`), this
  mode's segments the cut no longer uses, half-written `*.part.mp4` and old renders. Show
  the list to the user and delete only what they agree to. `--force` renders anyway.
- Picture from the original files (rotation applied); HLG / log clips use their
  tone-mapped proxy until video-color grades them (the script says which).
- The cards in `timeline.overlays` (video-motion-graphics: place cards with alpha) are
  drawn over the picture, frame-exact. Refuses while they are out of date with
  `.edit/plan/graphics.json` (run video-motion-graphics `graphics.py render`); no
  graphics.json means no cards wanted.
- `.edit/captions/captions.srt` goes in as a subtitle track viewers can switch on (YouTube
  takes the .srt itself on upload). No burn-in text.
- Not yet: colour grading (video-color), transition looks — the preview shows cuts.
