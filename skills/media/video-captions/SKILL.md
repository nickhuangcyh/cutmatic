---
name: video-captions
description: Make the captions (subtitles) for an edited vlog once its picture is locked — an SRT file of one-line captions built from the words actually heard in the cut, with fillers removed, clause pauses shown as spaces, and the user's corrections kept across re-cuts. Runs review gate 3 with a plain review.md the user edits. Use this whenever someone wants subtitles / captions / 字幕 / SRT for their edited video, says "上字幕", "做字幕", "校對字幕", "字幕有錯字", "幫我出 SRT", or the vlog-director reaches gate 3. Not for transcribing raw clips (video-transcribe does that), and it needs a picture-locked timeline from vlog-director.
compatibility: Needs uv and ffmpeg. Reads `.edit/timeline.json` (picture-locked), video-transcribe's transcripts and `.edit/project.json`. Python deps (jieba, OpenCC) install on first run.
---

# video-captions

Captions come from the words video-transcribe already timed in the raw clips, mapped
through the locked timeline — no second transcription, and every caption knows which
source words it shows. A fix is stored against those word ids, so it is applied again
after any re-cut.

## Rules (defaults; `project.json` → `captions` overrides them)

| setting | default | meaning |
|---|---|---|
| `max_chars` | 16 | one line per caption, at most 16 Chinese characters (Latin letters count ½) |
| `punctuation` | `space` | Chinese: spaces instead of ，。; ？！ kept. English keeps its commas. (`full`, `none`) |
| `cps_warn` | 9 | reading speed above this is **warned**, never shortened — captions stay in sync with the voice |
| `drop_fillers` | true | 嗯 呃 欸 um uh are not captioned; sentence particles (啊 喔 耶 啦) stay — they are the speaker's tone |

Lines break at pauses, before conjunctions (所以 然後 但是 就 …), at picture cuts, never
inside a word (jieba) or a glossary term, never after 才/就/的…, never before 了/嗎/呢….
A new source clip always starts a new caption (teaser bites don't run together).

## Steps

1. **Build** (from the footage folder):
   `uv run scripts/captions.py build` → `.edit/captions/review.md`, `captions.srt`,
   `cues.json`, and `.edit/render/roughcut_captions.mp4` — the rough cut with these captions
   as a switchable subtitle track (rebuilt on every `build`/`apply`). Refuses unless
   `timeline.lock.picture` is set (gate 2 approved).

2. **Your pass, before the user sees it.** Read all of `review.md` (captions marked `?`
   first — low recognition confidence) and edit the text after `|`:
   - fix recognition errors **when the right word is certain** from context, the glossary,
     the brief or the outline: place names (竹峰 → 主峰 on 大屯山), homophones (攀巖 →
     攀岩), split numbers;
   - add ？ / ！ where the line is clearly a question / exclamation;
   - remove stutters and repeated words (去去 → 去) that the transcription kept;
   - split an awkward line with ` / `.
   Don't rephrase, shorten or "improve" what was said — the user chose spoken wording.
   When unsure, get a second hearing of those clips first: video-transcribe
   `uv run scripts/listen.py --media DJI_0019 DJI_0083` prints what the bigger model hears, with and
   without the glossary (景美萬榮 came back as 景美萬龍: the place is 萬隆). Still unsure: leave it and list it for the
   user. Then:
   `uv run scripts/captions.py apply --by agent` (records fixes, rebuilds, and lists every
   new / changed / removed caption — read it, see step 5).

3. **Check**: video-qc `uv run scripts/qc.py --captions` (sibling skill). Failures (line
   too long, overlap, stale) must be fixed; warnings (fast lines, captions across a cut)
   are reported to the user, not fixed by shortening.

4. **Gate 3 — show the user** `.edit/captions/review.md` and the video to check it against,
   `.edit/render/roughcut_captions.mp4` (QuickTime: View → Subtitles if they don't show; the
   review lines' times match the player's). Say how many captions, what you
   fixed (a short list), what you were unsure about (with ids), and the reading-speed
   warnings. Tell them **how to open it**: `.edit` is a hidden folder that Finder doesn't show,
   so give them `open -e .edit/captions/review.md` (macOS) or the full path. Tell them how to
   edit: change the text after `|`, ` / ` splits, empty
   removes, then say they're done. They can also just tell you ("k0039 的竹峰改主峰"), or
   name the rough cut's clip id they saw on screen ("c006 達成 九五峯"): every line shows
   its clips as `[c006]`, so `grep '\[c006' review.md` finds the lines to edit.

5. **Apply their edits**: `uv run scripts/captions.py apply --by user` (if they told you
   instead, edit review.md yourself and still use `--by user`), qc again, and say what
   changed — the preview video is already updated; a player that had it open must reopen it.
   Repeat until they approve.

   **Read every line `apply` prints** — it lists each caption that is new (`+`), changed
   (`~ old → new`) or gone (`-`) since the previous build, with id, time and clip. Check
   that only the lines you meant changed and that nothing unexpected is new. A caption of
   one character (`WARNING k0117 02:50.0 [c006] | 峰`, also listed at the top of
   review.md) is almost always a word a fix left behind — e.g. 「馬城 秋五」 →
   「達成 九五峯」 leaving 「峰」 on its own line. Fix it before showing the user, by
   clearing that line or folding the word into the fixed line; a leftover found after the
   captions are locked and translated means releasing the lock and redoing everything.
   Clearing one piece of a split fix (`…主 / 峰`) edits that fix and keeps the rest of it.

   When the user says they edited review.md themselves, that is all it takes: run
   `captions.py apply` (`--by user` is the default). Don't run `build` first (it would
   rewrite review.md from the cut and their edits would be lost) and don't copy their
   changes anywhere by hand; `apply` reads the file, records each change in
   corrections.json and rebuilds the SRT and the preview.

   **A caption where nobody speaks** ("(滑倒了...)" on a fall, a sound effect): don't overwrite
   the nearest spoken line — its words set its timing. Find the source moment and run
   `uv run scripts/captions.py note --media <clip> --at <src s> --len <s> "<text>"`. Notes live
   in `corrections.json` → `notes`, follow their moment through re-cuts (skipped if it was
   cut), are trimmed before the next caption, and are edited or cleared in review.md like
   any line.

6. **Glossary**: `uv run scripts/captions.py terms` lists replaced words; offer to add the
   proper nouns (`captions.py glossary 主峰 攀岩 …`) — the next transcription gets them
   as hints.

7. **Approve**: vlog-director's `lock.py captions` locks gate 3 (needs a passing qc for
   the current captions). The deliverable is `.edit/captions/captions.srt` — upload it
   to YouTube as the caption track.

## After a re-cut

If the picture is unlocked and changed, run `build` again: corrections whose words are
still in the cut are applied wherever those words are heard; ones whose words were cut
are listed at the top of review.md and in qc (`caption_dropped_corrections`). Only the
new or changed lines need review.

## Files

- `review.md` — what the user edits. Lines: `k0012 00:29.2 [c006] ?| text` (`[c006]`: the
  rough cut's clip ids the line is heard in; review files without it still apply). The `build …` stamp
  in its header must match `cues.json`; `apply` refuses a review from an older build.
  Ids are kept across rebuilds — removing or splitting a line doesn't renumber the rest
  (a split's second half and new lines get the next free number), so ids the user already
  quoted still point at the same line.
- `corrections.json` — fixes keyed by source word ids (`by: agent|user`, with history). A
  text fix applies wherever those words are heard — a teaser bite and its line in the body
  are the same words, so fixing one fixes both. Clearing a line removes it only in that clip
  (the fix gets `clips`), so dropping the teaser's caption leaves the body's.
- `cues.json` — captions with output times, source word ids and clips (schema
  `references/schemas/captions.schema.json`).
- `captions.srt` — the deliverable.
- `../render/roughcut_captions.mp4` — for checking only; not a deliverable.
