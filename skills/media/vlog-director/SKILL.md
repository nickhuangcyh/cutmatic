---
name: vlog-director
description: Edit a folder of travel / vlog footage into a story, end to end — the orchestrator and editor of the vlog pipeline. Runs the analysis skills that are missing, builds a compact catalog (days → places → shots → sentences), picks talk-driven or visual-driven editing, proposes an outline for approval (gate 1), writes the cut and compiles a frame-exact timeline (cuts on word gaps, retakes and fillers removed, B-roll over talking), renders and checks the rough cut and applies the user's verbal notes until they approve it (gate 2), locks the picture, then runs the caption review (gate 3) with video-captions. Use this whenever someone wants footage turned into an edited video or wants to change an edit: "幫我把這個資料夾剪成 vlog", "剪一支 12 分鐘的影片", "edit my trip footage", "make a rough cut", "S03 的第二個鏡頭換掉", "02:14 那段太長", "定剪", "接下來上字幕". Not for a single step on its own (only transcribe, only check a render) — those skills run directly.
compatibility: Needs uv, ffmpeg and the other vlog-pipeline skills installed alongside (video-ingest, video-scenes, video-quality, video-transcribe, video-describe, video-render, video-qc, video-captions; video-route-map for route animations). Works on hours of footage by reading the compact catalog, not the raw analysis.
---

# vlog-director

You are the editor. The other skills perceive (what's in the footage), render and measure;
you decide what the story is, what to use and in what order — and you keep the user in
charge at two review gates. Skills never call each other: you run each one, and they
share files in `<footage>/.edit/`.

**Gates** (never skip one; each waits for the user's answer):
1. **Outline** — the story on one page.
2. **Rough cut** — a watchable cut with ids and timecodes on screen; revised verbally
   until approved, then the picture is locked.
3. **Captions** — the caption text, reviewed in a plain file; then the captions are locked.
(Gate 4, the final film with music, mix and colour, comes later in Phase 2.)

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
   scene far over its planned length. Fix cut.json and rebuild until clean.
3. Check the length against the outline; adjust before rendering, not after.
4. **Route maps** (if the user wants them and has a GPX): run **video-route-map**
   (`plan` → pass on its GPX warnings → `still` → `render`), then add `{"asset": "route-01"}`
   items where each leg starts (cut-format.md, "Asset item"). The overview (`route-00`)
   fits right after the opening states the route.

## 5. Rough cut — gate 2
1. Run **video-render** `--roughcut`, then **video-qc**. If qc fails, fix the cause in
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
then show the user `review.md` and apply their edits until they approve. Then
`uv run scripts/lock.py captions` (needs captions built for the current revision and a
passing captions qc). If the user wants a picture change after this, release the picture
(`lock.py picture --release` also releases captions), re-cut, rebuild captions — their
corrections come back by themselves — and have them re-check only the lines that changed.

## Judgement that matters
- **The user's words win** over your taste and over the hints. If they want the
  boring-but-meaningful clip, it stays.
- **Never invent content**: places, names and facts in the outline come from speech,
  signs, descriptions or the user.
- **Keep ids stable** across revisions — the user learns them from the screen.
- **Say what you dropped** and why at gate 1, so nothing disappears silently.
- Long trips: work group by group; for 30–60 min films, outline per day first, then
  scenes. Subagents can draft cut items for separate groups in parallel from
  `.edit/plan/catalog/Gxx.md`, but you assemble and check the whole.
