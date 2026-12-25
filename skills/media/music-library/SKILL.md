---
name: music-library
description: Catalogue the user's own background-music folder (YouTube Audio Library downloads, royalty-free tracks) and fit tracks to a video — tempo, bars and downbeats, sections, loudness, how well a track sits under talking, where it really ends, clean loop / skip points, and which tracks need attribution. Fits a track to an exact length by looping or skipping whole bars so it still ends on its own ending, and renders a preview to listen to. Lays a video's music blocks on its timeline once the captions are locked. Use this whenever someone wants to organise or analyse their music library, pick background music / BGM / 配樂 for a vlog, make a song fit a section, check a loop, or get the music credits for a video description — "幫我分析我的音樂庫", "這首配樂幫我延長到 2 分半", "找一首適合墊在講話底下的歌", "配樂要標示出處嗎", "把配樂放上時間軸", "music library", "loop this track". Not for mixing music under speech (audio-master) or generating new music (music-generate).
compatibility: Needs uv and ffmpeg. Python deps (librosa, numpy) install on first run. The library index lives in the music folder itself (`.library/`), shared by every project.
---

# music-library

The user's music folder is the library; its sub-folders are their mood labels (YouTube
Audio Library moods — 放鬆 振奮 輕快 歡樂 戲劇性 放克 …, or the English names). Any other
folder name is a **genre** (`Country/` or `鄉村/` → `country`, `Lo-Fi/` → `lo-fi`, 民謠 →
`folk`, 爵士 → `jazz`); nested folders (`Country/Calm/` or `Calm/Country/`) give both. Nothing is
moved or renamed. Analysis results go to `<library>/.library/` and are reused until a file
changes. A footage folder points to its library with `.edit/project.json` → `music.library`.

## Steps

1. **Scan** (once, and whenever the user adds music):
   `uv run scripts/library.py scan "<music folder>"` — about 5 s per new track, instant for
   known ones. It prints the mood counts and what's missing against what a vlog usually
   needs (calm 8, inspirational 4, bright 3, happy 5, dramatic 3, funky 2), duplicates (the
   same file in two folders is one track with both labels), genre counts (`genres: country 6`),
   tracks with neither a mood nor a genre folder, and tracks that need attribution. Tell the user the gaps in plain words; they
   decide whether to download more.

2. **Link a project**: in the footage folder, `uv run scripts/library.py use "<music folder>"`.
   After that the other commands find the library without `--library`.

3. **Find tracks**: `uv run scripts/library.py list [--mood 放鬆] [--genre country] [--min-len 120] [--bed]`.
   `--mood` also lists tracks with no mood folder (a genre folder only), marked `mood ?`
   after the real matches: their mood is unknown, so listen before picking one.
   Columns: moods/genres, length, bpm, loudness (LUFS), `dyn` (loudness range in dB — low is steady),
   `bed` (0–1: how well it sits under talking — steady, little energy in the voice band, not
   busy), ending kind, number of clean loop points, whether it needs a credit. `--json`
   gives everything. For a block with talking prefer `bed` ≥ 0.6; montages and the teaser
   can take busy, punchy tracks.

4. **Fit a track to a block**: `uv run scripts/library.py fit <track> <seconds> --render <out.wav>`.
   It tries the ways to reach the length — repeat a stretch between two matching downbeats,
   skip one, start later under a short fade-in, or for blocks under 25 s (a teaser) take
   the track's last seconds when it ends on a real final hit, else its loudest stretch from
   a downbeat — renders the best few, measures each seam against the track's own bar lines
   (1.0 = as smooth as a bar line) and keeps the cleanest. The ending is always played
   intact and lands on the block's last frame. A file that runs on in silence after its last
   sound (common after a fade-out) counts as ending at that sound: the silence is dropped, so
   the music is heard to the last frame. If it says **NOT clean** (a short stretch
   repeated many times, a rough seam, or 2 s or more of silence), choose a longer track or a
   different block length rather than accepting it. `--render` writes 48 kHz, the
   timeline's rate (`--sr` to change it); don't trim or resample it by hand. Offer the rendered wav to the user to listen to — the numbers
   don't replace an ear.

5. **Credits**: `uv run scripts/library.py credits <track> …` prints the lines for the video
   description. Kevin MacLeod's Audio Library tracks are assumed to be CC BY; a `.txt` next
   to a music file (same name) holds the exact text the Audio Library shows and wins.
   `library.py attribution <track> --not-required` / `--required --text "…"` records what the
   user checked; rescans keep it.

6. **Place a video's music** (vlog-director, after the captions are locked):
   `uv run scripts/library.py place [--dry-run]` in the footage folder. Reads
   `.edit/plan/music.json` — blocks of neighbouring scenes, each with a mood and a track
   (schema `references/schemas/music-plan.schema.json`) — and checks it: every scene in
   exactly one block, a block is one stretch of neighbouring scenes, no track twice,
   blocks of 2–3 min, a busy track under a lot of talking. `--dry-run` stops there and
   prints each block's exact length. Otherwise it fits every block like `fit`, renders
   `.edit/music/<block>-<track>.wav` (48 kHz, as it will play), writes `timeline.music`
   (one entry per block; the timeline revision does not change) and
   `.edit/music/credits.txt`. Each rendered block is measured: 2 s or more below −50 dBFS
   anywhere in it (e.g. the last block's track fading out before the end photo) makes it
   NOT clean, with the block and the time range named. Unchanged blocks are reused, so swapping one track refits
   only that block. The video's last block always ends on its track's own ending, even when it
   is short (a short teaser elsewhere may take a punchier stretch). Report NOT clean blocks and the
   unchecked attributions to the user.

## Placing music in a video

The user's rules (2026-12), for whoever lays music on a timeline: group neighbouring scenes
into **music blocks** of about 2–3 minutes and change track only at a scene cut between
blocks; the teaser gets its own track. Music runs under the whole video and is ducked under
talking (audio-master). Pick per block by mood with `list`, never the same track twice in one
video, and fit it with `fit` — a track shorter than its block is lengthened by looping whole
bars and still ends on its own ending.

**Which genre** — read `references/genres.md` before picking for a travel vlog. In short:
a modern base (light acoustic guitar or ukulele for travelling and food, lo-fi for cities,
nights and long talking, piano with strings for big views and the ending), the place's own
instruments (koto, shakuhachi …) only as 1–2 accents, and the teaser's track matching the
teaser's pictures. When nothing in the library fits a block, give the user a YouTube Audio
Library search list and where to file the downloads (genres.md), then `scan` again; on macOS
the terminal app may need Full Disk Access to read a library under ~/Music or ~/Documents.

## Files

- `<library>/.library/index.json` — one entry per track (schema
  `references/schemas/music-library.schema.json`): id (slug of artist + title, stable),
  file(s), moods, genres, duration, bpm, steady_tempo, loudness, dynamics, talk_bed, ending, section
  letters (`ABAB…`, repeats share a letter), loop count, attribution.
- `.edit/music/` (in a footage folder) — the fitted block files, `placement.json` (what
  was fitted from what, for reuse) and `credits.txt`.
- `<library>/.library/tracks/<id>.json` — beats, bars (downbeats), bar loudness, sections and
  loop points with their scores; what `fit` works from.
- Beats: tracks played to a click (most library music) get an exact tempo grid; a track that
  speeds up or slows down keeps the beats as detected (`steady_tempo: false`).
