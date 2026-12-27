---
name: video-shorts
description: >-
  Cut vertical 9:16 Shorts / Reels from a finished vlog to send viewers to the full video — one hook per Short
  (the twist, the hardship, the funny moment), chosen with the user from the film's captions, highlight shots and
  scenes, then built frame-exact from the final render: every shot whole-width in a box (4:3 for people, 16:9 for
  wide views and action) over a blurred fill, never a full-bleed crop that makes faces huge; a title with an accent
  word, day labels, captions and an end call to action burned in clear of the Shorts buttons. Checks transitions,
  place cards, flashes at cuts and avoid-terms before rendering, reports the real length, makes review sheets,
  covers, an Instagram Reels version, and titles, descriptions and a posting schedule for youtube-publish. Use this
  whenever someone wants short vertical clips from their video: "幫我剪 Shorts", "直式短片", "做幾支 Reels
  推廣完整版", "剪成 9:16", "IG 版本", "shorts from my vlog", "make reels". Not for the long video (vlog-director)
  or uploading (youtube-publish).
compatibility: Needs uv and ffmpeg with libass (Homebrew ffmpeg-full; editkit finds it). A heavy CJK font (Source Han Sans TC Heavy or Noto Sans TC Black recommended; any CJK font works). Reads the final render, `.edit/timeline.json`, `.edit/captions/cues.json`, and video-describe / video-quality analysis when present. Python deps (Pillow, fontTools, jsonschema) install on first run.
---

# video-shorts

A promo Short is a trailer for one moment of the film. Someone swipes onto it, gets the
payoff in the first second, and is left with a question the full video answers. Build it
from the final render: its picture is graded, its sound is mixed and mastered, and its
captions are proofread, so a Short carries nothing the film doesn't.

**Needs** a final render that passed video-qc (`.edit/render/final.mp4`). If the cut
changes later, the film times in the plan point at other moments: plan again.

## 1. Find the moments

`uv run scripts/shorts.py plan` prints the film in order, scene by scene, in film seconds:
captions, highlight shots (★ score, shot type, faces), cuts (|), transitions (⨯) and place
cards (▭) to avoid, music changes (♪). It also writes `.edit/shorts/material.md`. `--scene
S03,S04` narrows it. It chooses nothing; you do, with `references/directing.md`.

- One Short, one hook: **the twist** (came for autumn leaves, got snow), **the hardship**
  (road closed, 7 hours on a bus), **the funny moment** (slipped on the first step). 2–4
  Shorts from a 15–25 minute vlog.
- **Ask the user which moments they love before you finalise.** They know their best shots
  and name moments the analysis ranks low ("我在雪地裡那段 14:48 ~ 14:57，還有雪的慢動作").
  Ask in one message, with your proposed hooks so they can simply agree.

## 2. Propose the plan (the review point)

Write `.edit/shorts/shorts.json` (`references/shorts-format.md`), then
`uv run scripts/shorts.py check`. It prints each Short as segments with Short time and
film time, and refuses what went wrong in practice:

- a segment inside a **transition** (its frames blend two shots: a wrong frame at 0:00)
- a segment over a **place card** (it sits lower left in the film and gets cropped)
- outside the film, title lines that would wrap into the picture, characters the font
  can't draw (emoji burn in as boxes), over 180 s, `publish_at` without a time zone
- any `avoid_terms` of `.edit/project.json` in burned-in text (including the film's
  captions it will show) or in the metadata

It warns about segments under 0.5 s, a film cut within 0.3 s inside a segment edge (a
flash of the other shot: end on the cut or at the end of the word), over 60 s, and
captions that wrap. Fix every ERROR; fix warnings unless they are intended.

**Show the user the plan before rendering**: per Short the hook, title, end text, length,
and each segment with its film time and what it shows. Say the length `check` prints and
store it as `planned_duration`. Render only after they agree.

## 3. Render and look

`uv run scripts/shorts.py render S1 S2 S3` builds `S1.mp4 …` (1080×1920) and reports each
real length and loudness. An unchanged Short is skipped.

- **Say the real length**, not the planned one. A promised "about 48 s" that comes out at
  53 s is a broken promise; render prints a note when they differ by more than 2 s.
- `uv run scripts/shorts.py review S1` writes `review/S1-segments.jpg` (first, middle and
  last frame of every segment) and `review/S1-text.jpg` (every text just after it
  appears). **Look at both before showing anything.** A first or last tile from another
  shot is a flash; text over a face or a subject outside the box needs `cx` or another box.

How a Short is built, and why (lessons from real use):
- **Boxed, never full-bleed.** A 9:16 crop of 16:9 footage made the face fill the screen
  ("我的臉佔整個畫面太大了") and cut the action out. Every shot sits whole-width in a box:
  **4:3 for people**, **16:9 for wide views and action** ("滑倒的畫面放太大看不出滑倒": the
  whole slip must be in frame). `cx` pans the 4:3 crop to follow someone.
- **Frame-exact.** Segments snap to whole frames; joins within 0.03 s are one piece of the
  film (no repeated frame, no fade); text changes on the frame the picture does.
- **Sound** is the final's mix (already mastered), with 30–60 ms fades only at real jumps.
- `vsrc` takes a segment's picture from a raw clip (a better angle) while the sound stays
  the film's.

## 4. The user's notes

The user watches and answers in Short time ("0:12 那個字太晚出現", "0:20 換成雪的慢動作").
`uv run scripts/shorts.py where S1 0:12` names the segment and the film moment. Edit
`shorts.json`, `check`, `render` again (only changed Shorts are rebuilt), `review`, and
say what changed and the new length.

## 5. Covers and the Instagram version

- `uv run scripts/shorts.py cover S1 --at 0.6 --at 39.5 --at 47` makes candidates; look,
  recommend one, then `cover S1 --at 39.5` writes `covers/S1-cover.jpg`. YouTube's API
  can't set a Short's cover: the user picks that frame in the YouTube app.
- **Instagram Reels**: `render S1 --variant ig` adds `S1-ig.mp4`, the same cut with end
  text pointing to the profile link (完整版在 YouTube / 連結在我的主頁). "完整版 ↓" points to
  YouTube's related-video link, which Instagram doesn't have. The user posts this file,
  never a download from YouTube (recompressed, and the wrong ending).

## 6. Titles, descriptions, schedule, hand-over

Follow `references/promotion.md`: per Short `meta` (title ≤ 100 characters, a description
pointing to the full video, 2–3 hashtags, localizations when the long video has them), a
`pinned_comment`, and `publish_at` (ISO 8601 with zone, one Short a day from the day the
full video goes public, evening local time). `check` again.

- `uv run scripts/shorts.py full <link>` records the full video when the user gives its link.
- `uv run scripts/shorts.py sheet` writes `upload.md`: what to paste and click per Short.
- **Pushing is youtube-publish's job.** Once the user has uploaded the Shorts (private),
  they run youtube-publish: `publish.py shorts find` (finds the uploads by their file
  size, no links needed) or `shorts attach S1 <link>` for each Short, then
  `publish.py shorts plan`, then `publish.py shorts send --confirmed` after they agree.
  Never send anything from here.
- **Say the order plainly**, people ask: upload the Shorts **now**, as private, even before
  the full video is out. Only the related video waits, until the full video is public.
- **Studio steps the API can't do**, listed for the user: set each Short's related video to
  the full video, pick the cover frame, pin the comment.
- Cross-posting: the `ig` file for Reels; for Threads, a post telling the story with the
  Short as native video and the link in the first reply (the **threads-post-coach** skill,
  if installed, helps write it).

## Files (`.edit/shorts/`)

- `shorts.json`: the plan, what was rendered, metadata, schedule (schema
  `references/schemas/shorts.schema.json`; youtube-publish reads it)
- `material.md`: the last `plan` output
- `S1.mp4`, `S1-ig.mp4`, and `S1.ass` (the burned-in text, for inspection)
- `review/S1-segments.jpg`, `review/S1-text.jpg`, `covers/S1-cover.jpg`
- `upload.md`
