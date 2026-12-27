---
name: vlog-director
description: >-
  Edit a folder of travel / vlog footage into a story, end to end — the orchestrator and editor of the vlog pipeline. Runs the missing analysis skills, builds a compact catalog (days → places → shots → sentences), picks talk- or visual-driven editing, proposes an outline (gate 1), writes the cut and compiles a frame-exact timeline (cuts on word gaps, retakes and fillers removed, B-roll over talking), renders and checks the rough cut and applies the user's verbal notes until they approve it (gate 2), locks the picture, runs the caption review (gate 3), then picks and fits a track per music block, proposes place cards, mixes and renders the preview and final (gate 4). Use this whenever someone wants footage turned into an edited video or wants to change an edit: "幫我把這個資料夾剪成 vlog", "剪一支 12 分鐘的影片", "edit my trip footage", "make a rough cut", "S03 的第二個鏡頭換掉", "02:14 那段太長", "定剪", "接下來上字幕", "上配樂", "M2 換一首", "輸出成片". Not for a single step on its own (only transcribe, only check a render) — those skills run directly.
compatibility: Needs uv, ffmpeg and the other vlog-pipeline skills installed alongside (video-ingest, video-scenes, video-quality, video-transcribe, video-describe, video-render, video-qc, video-captions, music-library, audio-master, video-motion-graphics; video-route-map for route animations, music-generate when the music library has nothing for a block). Works on hours of footage by reading the compact catalog, not the raw analysis.
---

# vlog-director

You are the editor. The other skills perceive (what's in the footage), render and measure;
you decide what the story is, what to use and in what order — and you keep the user in
charge at the review gates. Skills never call each other (only video-studio's export runs others):
you run each one, and they share files in `<footage>/.edit/`.

**Gates** (never skip one; each waits for the user's answer):
1. **Outline** — the story on one page.
2. **Rough cut** — a watchable cut with ids and timecodes on screen; revised verbally
   until approved, then the picture is locked.
3. **Captions** — the caption text, reviewed in a plain file; then the captions are locked.
4. **Final** — the music (one track per block, heard and approved), the place cards
   (text approved), then the mixed preview; when the user approves it, the final render.
   (Colour grading comes later.)

**Gates 2–4 in the Studio.** With **video-studio** installed (and Chrome), the user looks at the
cut, the captions, the music and the cards in its page, and nothing is rendered between rounds.
Offer it when the first cut is built; steps 5–9 say what changes. Without it, or if the user
prefers a file, use the renders as described there.

**Work in the user's footage folder itself.** Run every skill with the footage folder as
the current directory (or `--root` pointing at it), so `.edit/` sits next to the clips.
Never set up the project in a temporary or scratch directory, even as a folder of
symlinks. `.edit/` holds what the user approved: the outline, revisions, the picture lock.
Temporary folders get wiped without warning, and re-creating approvals means re-running
hours of analysis and asking the user again. If the folder is read-only or on a disk that
may disappear, ask the user where the project should live before starting.

## 0. Where are we
`uv run scripts/status.py` — shows which steps are done and what comes next. Use it when
starting, and whenever you're unsure after a pause.

**A new footage folder of an ongoing channel:** link it before anything else, so nothing
has to be dug out of earlier footage folders. youtube-metadata's `metadata.py channel show`
and music-library's `library.py list` name the channel folder and music folder used last
(`~/.config/cutmatic/defaults.json`) when the project has none: confirm both with the user
in one line, then `channel use …` and `library.py use …`. If the video is an episode of a
series (「第六段」), `metadata.py series use <id> --n 6`: the thumbnail label, playlist,
release slot, languages and the earlier episodes then come from the channel.

Then read the channel's editing preferences: youtube-metadata's `metadata.py channel
show` (the `edit preferences` lines; none when no channel is linked). They carry the
user's choices from earlier episodes of the series, so apply them from the outline on
unless the user says otherwise for this video:
- `teaser_title_card` — a title card (the video's question or title, on its
  `background`) right after the teaser.
- `keep_speech: all` — the first rough cut already has everything said to the camera, in
  shooting order; only repeated takes and unclear lines go. Suggest what could be trimmed,
  don't trim it.
- `route_maps` — `per_leg` (a 3D map at the start of every leg), `overview` or `none`.
- `never_mute_clips` — never mute a whole clip's sound; pick a clean range of it instead.
- `music.genres` — look for these first when picking a track per music block.
- `cards.heights: official` — place cards give the summit's published height, not the GPX one.
- `mix` — audio-master reads it itself; `notes` — follow them as written.

## 1. Perception (if status says something is missing)
Run, in this order, the skills that haven't run: **video-ingest** → **video-scenes** →
**video-quality** → **video-transcribe** → **video-describe**. Each skips work already
done. Before transcribing, put the user's brief and proper nouns (places, people) in
`.edit/project.json` (`brief`, `glossary`) — it improves recognition. Before describing
a large folder, tell the user the token estimate video-describe prints.

## 2. Catalog
`uv run scripts/catalog.py` → read `.edit/plan/catalog.md` (for big folders it is an
overview plus one file per group). This is your view of the footage: one line per usable
shot with description and highlight, the sentences under it with their ids and flags.
Don't read the raw analysis JSON.

## 3. Outline — gate 1
- **Strategy:** the catalog prints a hint from the share of talking (> 40% → talk).
  Read `references/strategy-talk.md` or `references/strategy-visual.md` for the one
  you choose; project.json `strategy` overrides the hint if the user set it.
- **Length:** use the user's target (project.json `target_duration`) or propose one.
- **Teaser:** open with ~10 s of the best moments (scene S00) unless project.json says
  `teaser: false` — viewers stay when they know what's coming.
- **Question title card:** right after the teaser, propose a dark title card with the
  film's central question, ≤ 14 CJK characters ("能順利登上台北第一高峰嗎？"). On by
  default when the channel pref `edit.teaser_title_card.enabled` is true. It is rendered
  with video-motion-graphics `graphics.py asset title-01 --template title --text "…"` and
  cut in as `{"asset": "title-01"}` (cut-format.md, "Asset item").
- **How much of the talking stays** — ask, unless the channel pref `edit.keep_speech` says:
  everything they said to the camera, or your pick of it? With "your pick", say in the
  outline how many minutes of talking you would leave out. In a real edit the first cut
  silently dropped 200 s of talking the user had recorded for the viewers.
- **End info card (optional):** the film's very last picture, a 10–12 s still with the
  hike's facts (distance, climb, time) after the goodbye, on an upbeat track of its own — its own music block.
- **Music blocks:** neighbouring scenes grouped into blocks of 2–3 min, each with a mood;
  the teaser is its own block (outline-template.md, "Music blocks").
- **Trips of several days:** read `references/travel.md` — camera clocks, the itinerary
  as fact source, meals and landmarks held long enough, a card for every attraction,
  hotel and meal (drafted in the outline now, not after the final), the end-screen ending.
- **Little talking?** Offer a voiceover the user records afterwards (`references/voiceover.md`):
  you write `.edit/plan/voiceover.md` from facts they gave you, they record one file per line.
- **Privacy** (ask at gate 1, record in project.json `privacy`): who may appear, whose
  faces to blur ("幫我把人臉打碼" → run **video-redact** on those clips), and words that
  must never appear — an organisation's name from the itinerary, a full name — into
  `avoid_terms` (the publishing skills refuse text that contains them).
- Write `.edit/plan/outline.md` following `references/outline-template.md` and show it.
  Ask only real questions (footage that seems to be from another trip, a funny but
  shaky moment). Then **stop and wait** for the user.

## 4. Cut and build
After the user approves (or changes) the outline:
1. Write `.edit/plan/cut.json` — scenes and items by id, story order
   (`references/cut-format.md`). You choose sentences and shots; you don't compute
   in/out points or positions.
2. `uv run scripts/build.py` — compiles `timeline.json` (cuts land between words,
   fillers/long pauses removed, B-roll on steady ranges, transitions never fade speech).
   Read its warnings: an earlier take used without the later one, a rejected shot, a
   scene far over its planned length, a **repeated line** (the same self-introduction or
   verdict in several places — keep one, ask which), a voiceover whose speaker shows
   between B-roll (`cover`). Put B-roll that matches a word on that word (`at_word`).
   Fix cut.json and rebuild until clean. It also prints:
   - **talking left out**: sentences that are not in the cut (earlier takes excepted), with
     the full list in `roughcut-r<N>.md`. Put back what you didn't mean to drop, and **tell
     the user what stays out and why** with the first rough cut.
   - **picture left after the last word**: clips cut while the camera may still be turning
     to what was talked about. Look at them in one go with video-qc's
     `sheet.py --ends c131 c148`, and give those that need it a `hold`, so viewers have time
     to see the sign or the view.
3. Check the length against the outline; adjust before rendering, not after.
4. **Route maps** (if the user wants them and has a GPX): run **video-route-map**
   (`plan` → pass on its GPX warnings → `still` → `render`), then add `{"asset": "route-01"}`
   items where each leg starts (cut-format.md, "Asset item"). The overview (`route-00`)
   fits right after the opening states the route.

## 5. Rough cut — gate 2
0. **Speech levels — before showing every rough cut** (the first and each revision; users
   notice a level jump between two clips at once, 「前面好像都偏小聲」):
   `uv run scripts/levels.py speech`. Talking items more than 4.5 LU under −19 LUFS get a
   positive `gain_db` (held so the peak stays ≤ −1 dBFS, marked `pk`), items more than
   1.5 LU over it a negative one; it prints the spread (loudest − quietest item) now and
   after the gains, and warns over 6 dB. `--apply` writes the gains into items without one
   (`--replace` also fixes gains marked "still low"/"still loud"), then build again. For an
   even match pass `--slack 1.5`. Quiet selfie talk next to a voiceover or a loud clip makes
   a rough cut impossible to judge. Once the cut was edited in the Studio or is locked,
   `--apply` changes the timeline itself: nothing to build.

**With video-studio:** `studio.py open` instead of 1 and 2; say what to look at and that they can
drag, type and undo there themselves. Notes: small ones (length, delete, move, another shot,
levels) with `studio.py op`, at once. A new structure (scenes added or reordered, many items) is
cut.json and build, but only before anything was edited in the Studio: after that build refuses.
They approve with 「核准畫面」 in the page, or tell you and you run `lock.py picture` (it accepts a
revision the page has shown). The file is checked when it is exported.

**With renders:**
1. Run **video-render** `--roughcut`, then **video-qc**, and look at the whole cut on
   video-qc's contact sheet (`sheet.py`): B-roll that doesn't match what is said, the same
   view twice, a face where a place is described. If qc fails, fix the cause in
   cut.json (e.g. a word cut at a clip edge → choose sentences differently or remove a
   transition; black or frozen picture → replace the shot), rebuild, render, qc again.
2. Show the user: the file, total length, the scene list with timecodes (from build's
   table or `.edit/plan/roughcut-r<N>.md`), and how to give notes ("say the clip id or
   the timecode on screen"). Mention anything qc could not measure yet.
3. Apply notes per `references/revisions.md` (`scripts/locate.py` maps timecodes and
   ids to clips). Each round: edit cut.json → build → render → qc → report what changed.
4. When the user approves: `uv run scripts/lock.py picture` (refuses unless the current
   revision was rendered and passed qc). Tell them the picture is locked and what comes
   next.

## 6. Captions — gate 3
Follow **video-captions**' SKILL.md: build, do your own correction pass, `qc.py --captions`,
then show the user `review.md` and apply their edits until they approve. When they say
they edited review.md themselves ("我直接改 review.md 改好了"), just run video-captions'
`captions.py apply` — no build first. A caption where nobody speaks ("(滑倒了...)") is
`captions.py note`. With video-studio, the user reads and fixes the captions in the page, under the
picture (click a line, Enter saves; no review.md, no apply) and approves with 「核准字幕」. Otherwise
`uv run scripts/lock.py captions` (needs captions built for the current revision and a
passing captions qc). Small picture changes after this go through `studio.py op`: the captions,
B-roll, cards and music follow, the locks stay, and the export lists them for the user to confirm.
Without the Studio, or for a new structure, release the picture
(`lock.py picture --release` also releases captions), re-cut, rebuild captions — their
corrections come back by themselves — and have them re-check only the lines that changed.

## 7. Music — gate 4 begins
Only after the captions are locked: block lengths are final then, and the fit is exact.
1. **Library:** the footage folder must be linked to the user's music folder
   (`.edit/project.json` → `music.library`). If it isn't, ask where their music is, then
   run music-library's `library.py scan "<folder>"` (if not scanned) and `library.py use "<folder>"`.
2. **Blocks:** write `.edit/plan/music.json` from the outline's music section:
   `{"version": 1, "blocks": [{"id": "M0", "title": "預告", "scenes": ["S00"], "mood": "happy"}, …]}`.
   Every scene in exactly one block, each block one stretch of neighbouring scenes.
   `library.py place --dry-run` prints each block's exact length and share of voice clips,
   and what is wrong with the plan.
3. **Tracks:** for each block, `library.py list --mood <mood> --min-len <about 60% of the
   block> [--bed]` and add `"track": "<id>"` (and a short `why`). Blocks with talking need
   a track that sits under a voice (`bed` ≥ 0.6); the teaser and montages can be punchy.
   Never the same track twice. A track much shorter than its block is looped many times —
   prefer one that is at least ~60% of the block. If the user or channel prefers a genre
   (country for a hike), also `list --genre <genre>`; `--mood` lists genre-only tracks as
   `mood ?` after the real matches.
   You pick from analysis numbers, not by ear: say so, and let the user's ears decide.
   **Nothing fits a block** (wrong mood, too short, too busy under talking)? First give the
   user a concrete download list — the user can find better tracks than generation makes:
   per block, the mood or genre, minimum length, tempo range, whether it sits under a
   voice, and the instruments (e.g. "M3: calm or country, ≥ 2:30, 80–100 bpm, under
   talking, acoustic guitar, no vocals"). Rescan when they add tracks. Only then propose
   **music-generate**: say which block, what the library offered, and the prompt you would
   use; generate only with the user's OK, then pick the best take as its SKILL.md says.
4. `library.py place` — fits each track to its block (whole bars, its own ending on the
   block's last frame), renders `.edit/music/<block>-<track>.wav`, writes `timeline.music`
   and `.edit/music/credits.txt`. Blocks reported **NOT clean** get another track or the
   user's OK.
5. **Show the user** a table — block, scenes, time range, track, how it was fitted — the
   files to listen to, the credit lines, and the tracks whose attribution was only assumed
   (ask them to confirm it against the Audio Library). Wait for their answer. A swap is a
   `track` change in music.json and `place` again (unchanged blocks are reused).

## 8. Place cards — gate 4
Only after the captions are locked. Read video-motion-graphics' SKILL.md ("Choosing cards").
Start from the card list approved in the outline; render them before the mix, so a
forgotten card never means rendering the final twice.
1. **Propose** the cards: where the video arrives at a named place that matters (summit,
   trailhead, hut, viewpoint), on the first shot that shows it — 3–8 in a 10-min vlog,
   none in the teaser. Write `.edit/plan/graphics.json`; for heights and distances put
   `{ele}` / `{km}` in the subtitle and let the GPX fill them (the route map's GPX is used
   when graphics.json names none). If the user doesn't want cards, write `"cards": []`.
2. `graphics.py check` — fix every ERROR. It lists each card with its time, exact text and
   where each number came from.
3. **Show the user that list** and wait: they fix names and numbers, add or drop cards.
   Say plainly which numbers are uncertain (a drawn GPX track, a waypoint off the track),
   never invent one.
4. `graphics.py render` — renders the cards with alpha and lays them on the timeline.

## 9. Mix and preview — gate 4
**With video-studio:** the page already plays the music, the ducking and the cards. The user sets the
levels there, then presses 「輸出」 — or asks you: `studio.py export` (`--preview` for 1080p). It takes the
cut as it is at that moment, fits the music, renders cards that changed, mixes, renders and runs
video-qc; what is unchanged is not made again, and the user can go on editing. If it answers with
changes since the approval, show them that list and pass `--confirmed` only after they agree. Tell
them which checks failed and where, then hand over as in 5. The finished loudness and the voice
clean-up are only in the file, so ask them to listen to it once before publishing.

**With renders:**
1. **audio-master** `mix.py` (defaults are the user's choices: music 18 dB under the voice
   while talking, leading where nobody talks, natural sound under it, light voice cleanup).
2. **video-render** `--preview`, then **video-qc** on `.edit/render/preview.mp4`. A failing
   loudness / true-peak / clipping check goes back to audio-master; a stale mix means mix
   again.
3. Show the user the preview, the loudness reached, how far the voice stays above the
   music, and ask them to watch it with sound on — especially the first music change and
   a stretch of walking without talking, and look at each place card. Notes like
   "音樂再小聲" or "M3 換一首" go to audio-master options or music.json (then place → mix →
   preview again); "P2 改成…" / "卡片晚一秒出來" go to graphics.json (then
   `graphics.py render` → preview again).
4. **End info card (optional).** If the film has none yet, offer one: a 10–12 s still
   with the hike's facts after the goodbye (or the user's own photo of it — a hiking app's
   stats screenshot: video-motion-graphics `graphics.py asset end-01 --template photo
   --image …`, after checking the photo is from this trip), with an upbeat track whose own ending is
   fitted to whole bars (music-library `fit`; `place` does it for a block). Adding it
   reopens the picture (an asset item at the end, its own music block), so ask first.
5. When they approve: check free disk space first (a 4K final needs about twice its size
   free — a 23-min 4K film is ~8 GB), then **video-render** `--final`, **video-qc** on it,
   and give them the file, `.edit/captions/captions.srt` to upload with it, and
   `.edit/music/credits.txt` for the description.

## 10. Hand over to an editor (optional)
When the user wants to finish or adjust the edit by hand — "匯出到 DaVinci", "給 Final Cut
/ Premiere 用", "我想自己微調" — run **video-export-otio**. It works at any stage (it warns
when the picture or captions are not locked yet) and puts the cut, B-roll, cards, the
finished mix and the muted stems on tracks. Status line 20 says when an export is stale.
For CapCut ("匯出到 CapCut", "我想在剪映裡加特效") run **video-export-capcut** instead: it
makes a new CapCut draft with the same tracks (transitions become hard cuts, captions stay
out); status line 21 says when that draft is stale.

If the picture is reopened later, build.py drops the placed music and cards (scene times
change); music.json and graphics.json keep the choices, so `place` and `graphics.py
render` again after the captions are re-locked.

## 11. After the final (optional): publish and learn
When the user wants the video out ("幫我想標題", "寫說明", "上傳 YouTube"), offer the publishing
skills in this order; each asks the user what only they know and waits for their OK:
**youtube-metadata** (title, description, chapters, tags), then **video-thumbnail**
(designed together with the title), then **video-localize** (which audiences abroad, then
captions, title and thumbnail text in the languages the user picks), then
**youtube-publish** (a plan of every API call the user agrees to before anything is sent),
and a few days after it goes public **youtube-analytics** (retention drops mapped back to
scenes and clips, a report, lessons kept in the channel's insights.md for the next video).
Also offer **video-shorts**: vertical Shorts / Reels cut from the final to promote it, and
say they can be cross-posted (YouTube Shorts, Instagram Reels, TikTok) with a link back to
the full video. When it is all out, offer **vlog-retro**: what this video taught, saved so
the next episode starts from it (channel preferences, series, insights, fixes for the skills).
Status line 22 says when the metadata is stale after a re-cut or a music
swap; line 23 shows the thumbnails and the user's pick; line 24 the languages; line 25 the
video on YouTube and what is not sent yet; line 26 the analytics.

## Judgement that matters
- **Talk to the user in their language** — also right after long English tool output,
  warnings and tables. Summarise in their language; never paste English output as the answer.
- **The user's words win** over your taste and over the hints. If they want the
  boring-but-meaningful clip, it stays.
- **Never invent content**: places, names and facts in the outline come from speech,
  signs, descriptions or the user.
- **Keep ids stable** across revisions — the user learns them from the screen. Ids are
  never reused: new items get the next id after `last_ids`.
- **Say what you dropped** and why at gate 1, so nothing disappears silently.
- **Save lasting preferences**: when the user states one that would hold for future
  videos too ("音樂再小聲一點，以後都這樣", "山頂都用官方海拔"), ask whether to save it to
  the channel, then `metadata.py channel edit --set …` (youtube-metadata).
- **Environment:** "Operation not permitted" under ~/Documents, ~/Desktop or ~/Music on
  macOS → System Settings → Privacy & Security → Full Disk Access for the terminal app
  (and Claude Code), then quit it fully and start it again — a running session keeps the
  old permission. Tell the user exactly this; don't work around it by copying footage.
- Long trips: work group by group; for 30–60 min films, outline per day first, then
  scenes. Subagents can draft cut items for separate groups in parallel from
  `.edit/plan/catalog/Gxx.md`, but you assemble and check the whole.
