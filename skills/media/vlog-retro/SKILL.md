---
name: vlog-retro
description: >-
  Look back at how a vlog was made with the cutmatic skills and carry the lessons to the next episode. Reads the
  Claude Code session transcripts into one page (the user's messages and corrections with times, tool errors,
  scripts written by hand instead of a skill, hand edits to .edit/, skills run), sorts each finding into a lasting
  choice for the channel (editing preferences, the series' thumbnail label, playlist, release slot, languages,
  glossary, insights.md), a fix for a skill, or nothing to keep, and saves choices only after the user agrees.
  Compares the installed skills with the cutmatic repo and drafts skill fixes on a branch, never committing unasked.
  Use it after a video is finished or published, or whenever someone wants the editing process reviewed or the
  skills improved from it - "幫我檢討這支影片的製作過程", "根據這次的互動改進 skills", "下一集要記得…", "retro",
  "what did we learn". Not for viewer numbers (youtube-analytics) or editing the video (vlog-director).
compatibility: Needs Python 3.11 (uv run works). Reads Claude Code's session transcripts in ~/.claude/projects/, the footage folder's `.edit/`, the linked channel folder, and optionally a clone of the cutmatic repo (git).
---

# vlog-retro

An edit teaches two kinds of things. Some are **the user's choices**, which hold for every
episode: the series label on the thumbnail, music a little quieter, Thursday 19:00, the same
eight languages. The rest are **gaps in the skills**: a step the agent did by hand, an error
it worked around, a warning that pointed the wrong way. A retro turns the first into channel
settings, so the next episode never asks again, and the second into fixes, so the next agent
doesn't repeat the workaround. Most of the value is in what the user corrected, so start
from their words.

Reply in the user's language (the channel's `language`), headings and tables too.

## 1. Read the edit (one page, not the transcript)

`uv run scripts/retro.py digest` (from the footage folder, or `--root`). It finds the Claude
Code sessions of this folder and writes `.edit/retro/digest.md`:
- **the user's messages**, each with the time since the one before (roughly how long that
  step took). `*` marks messages that look like corrections: read those first
- the skills run, tool errors, scripts and commands written by hand instead of a skill,
  and the `.edit/` files edited by hand (the same file again and again is a step a skill
  should do)

Transcripts can be tens of MB: don't read them yourself. Open one only around a time the
digest points at (`grep` the timestamp), to see what a workaround really did. A session in
another folder (`--session FILE`) can be added.

Also read what the edit left behind: `.edit/plan/revisions.md` (each round's notes),
`.edit/publish/metadata.json` → `notes`, and youtube-analytics' report if the video has been
out a few days.

## 2. Sort every finding

For each correction, error and workaround, decide which kind it is. `references/sorting.md`
has examples from real edits.

- **A lasting choice** — the user would want it next time too. It goes to the channel:
  - editing preferences (`metadata.py channel edit --set …`: mix levels, title card,
    never-mute, music genres, official heights, `notes`)
  - the series (`channel.json` → `series`: label `台北大縱走第{n_zh}段` and per language,
    playlist, release slot, languages, episodes) and the thumbnail look (`brand.label`,
    `brand.colors`, `brand.font`); youtube-metadata's references/metadata-format.md, "Series"
  - names in each language (video-localize `localize.py channel-save`: glossary, footers,
    languages)
  - what worked or didn't for viewers (`retro.py insight "…" --tag thumbnail` appends to
    the channel's insights.md, which the metadata, thumbnail and director skills read)
- **A gap in a skill** — the agent had to work around the skill (a hand-written script, a
  hand edit to a file a skill owns, an error with no way out, a warning that led somewhere
  wrong). It becomes a fix (step 4).
- **Nothing to keep** — a one-off of this video (a wrong photo given once, a slip the agent
  caused itself, such as a shell quoting mistake).

Don't keep something just because it happened once. Keep it when the user said it as a rule
("以後都…", "跟之前一樣", "大部分人都…"), when it repeats across episodes, or when the same
workaround would be needed again.

## 3. Show the user (the review point)

In one message, in the user's language:
- what took the longest, from the digest's times (that's where the skills help most)
- **channel settings to save**: each with the exact value and the user's own words that
  led to it ("縮圖要有綠底的「台北大縱走第x段」" → `series.label`, `brand.label.fill
  #1B6E34`)
- **skill fixes**, each with the problem, how it showed up this time, and the change you
  propose
- what you would drop, in a line

Save only what they agree to. Never write channel settings from guesses: they steer every
future video.

## 4. Fixing the skills (only when the user wants it)

The skills in the footage folder are an installed copy and may be older than the repo.
`uv run scripts/retro.py skills --repo <cutmatic clone>` lists:
- skills that differ from the repo
- skills in the repo that aren't installed
- the repo's commits since the install

A problem met during the edit may already be fixed there. Then the right action is updating
the installed skills (`npx skills add …` again), not a new fix. A file changed inside the
installed copy during the edit is a fix that never reached the repo: bring it back.

For the rest, in the repo:
1. Work on a new branch, never the default one. Read `CONTRIBUTING.md` and keep its layout
   (shared code in `shared/`, `python3 tools/sync_shared.py` to copy it, the schemas in
   `shared/schemas/` for any new field).
2. Fix the cause in the skill that owns it, not the symptom in this video. Prefer a script
   behaviour (a check that catches it, an option that makes the workaround unnecessary) over
   a sentence in SKILL.md. Use a sentence when the issue is judgment, such as wording a
   thumbnail.
3. Add a test that fails without the fix, with synthetic data like the existing tests. Run
   `uv run --group dev pytest -q`, `python3 tools/sync_shared.py --check` and
   `python3 tools/validate_skills.py`.
4. Where possible, check the fix against this video's real files (read-only, or writing
   only to a scratch folder): the real track, the real frame, the real transcript.
5. Report what changed per skill and the test results. **Commit, push or open a pull
   request only when the user asks.** Write commit messages the way the repo's history
   does: what a real edit taught, then each change.

Several independent fixes can go to subagents in parallel. Give each one the finding, the
files it may touch (one skill each), and tell it not to edit `shared/`, run git or run
`sync_shared.py`: you do those once at the end.

## Files

- `.edit/retro/digest.md` — the edit on one page (rewritten by each `digest`)
- the channel folder: `channel.json`, `glossary.json`, `insights.md`, changed only with the
  user's OK
