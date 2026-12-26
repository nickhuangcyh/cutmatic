---
name: video-studio
description: >-
  Open the edit in a browser, play it at once without rendering, change it there or by command, and export when it is right: `.edit/timeline.json` straight from the proxies, with B-roll, captions, cards and ducked music at the real mix's levels. The user drags clips and levels and types captions; the agent makes the same edits with `studio.py op` or MCP tools; both share one undo. Export mixes, renders and checks in one step while editing goes on. Use this to watch the current cut, for a small change without a render, or to edit by hand: "打開 Studio", "讓我看現在的剪輯", "配樂小聲一點", "這句字幕打錯了", "這段放長到講完", "這句剪掉", "換一個鏡頭", "復原", "改好了，輸出", "open the studio", "turn the music down", "fix this caption", "make this clip longer", "undo that". Needs a built timeline (vlog-director). Not for a render on its own (video-render), the first cut (vlog-director) or other editors (video-export-otio, video-export-capcut).
compatibility: Needs uv, ffmpeg and Google Chrome. Runs on this computer only; nothing is uploaded. Exporting needs audio-master, video-render and video-qc alongside; place cards need video-motion-graphics. MCP is optional.
---

# video-studio

Plays the timeline as it is now, and changes it. Nothing is rendered: a level is heard while it
moves, a new caption or an agent's edit is on screen in well under a second. Export once, when
the user is happy.

## Open it

1. First run on a machine: `uv run scripts/check_setup.py`.
2. From the footage folder: `uv run scripts/studio.py open`. It starts a small local server
   (or finds the one already running), opens the page and returns. `--no-browser` only
   prints the address. The address holds a key: give it to the user, nobody else.
3. Tell the user it is open and what they can do there: drag a clip's edge or the clip itself,
   split (⌘B) and delete at the playhead, look for other shots under 素材 and drag them in, edit
   place cards, drag levels, click a caption to fix it, undo with ⌘Z.
   Leave it running while you work.
4. `uv run scripts/studio.py stop` when the user is done.

## Edit with the user

Use these instead of editing `timeline.json` or `corrections.json` yourself. They work with the
page open or closed.

| Command | For |
|---|---|
| `studio.py context` | what "this" / "here" means: playhead, selected clip or music, levels, last steps |
| `studio.py find "2:14"` (or `c012`, or words) | the place the user describes: what is said, shown, captioned there |
| `studio.py op '<json>' --label "…"` | change the edit: one command or a list |
| `studio.py undo` / `redo` | the last step, whoever made it |
| `studio.py commands` | every command with its arguments |

- One request = one `op` call with everything it needs, so one undo takes it back. `--label` says
  what it does in the user's words; they see it next to Undo.
- `set_mix`: whole-video levels in dB **below the voice**, so bigger is quieter. "配樂小聲一點" →
  read the levels with `context`, then raise `music_up_db` and `duck_db` together by about 4.
  "講話時配樂太大聲" → only `duck_db`.
- `set_clip_audio`: one clip louder or quieter, muted, or treated as natural sound.
- `set_music_gain`: one music block against the others.
- `trim_clip`: longer or shorter at either end; everything after it moves along. "這段放長到講完" →
  `context` (or `find c012`) lists what is said right after the clip (`source_after`) with the `out`
  that takes each sentence in: use that number. "短一秒" → `end_by: -1`.
- `cut_out`: one sentence out of the middle of a clip ("這句剪掉"), by source seconds.
- `split_clip`, `delete_clips`, `move_clip` (after which clip; B-roll: from which second).
- `replace_clip`: another shot in the same place, same length. `add_clip`: a shot as B-roll `at` a
  second, or `after` a main clip. `find "貓"` lists matching shots under `footage`, with what they
  show, their best part and where they are used already. "換一個鏡頭" → pick two or three that
  fit what is said there, put the best in, and name the others.
- `set_card`, `add_card`, `delete_card`: place cards, text and time. They write
  `.edit/plan/graphics.json` too, and refuse words from project.json `avoid_terms`.
- Cuts never land inside a word (`snap: false` turns that off; only if the user asks). B-roll, cards
  and caption fixes stay on their moment; B-roll over a deleted clip goes with it, so say so.
- Music blocks move with their scenes at once. With the page open, music-library fits their files
  to the new length a few seconds later; with it closed, run its `place` before mixing.
- `set_caption`: new text; ` / ` splits, empty removes. If the same mistake is in other lines,
  `find` them and fix them in the same call.
- A refused command changes nothing and says why. If undo says a value was changed again since,
  tell the user; don't force it.
- After an edit say in a line what changed. Don't render to show it.

## Approve and export

The button at the top right is the next thing the user decides: 「核准畫面」, 「核准字幕」, then
「輸出」. They set the locks the other skills wait for (vlog-director's `lock.py` does the same when they
tell you instead). Editing stays possible afterwards.

`uv run scripts/studio.py export` does what the button does, only when the user asks for the file:
- It takes the cut as it is at that moment and runs captions check → music fit → cards → mix →
  render → quality check. What has not changed is not made again. The user can go on editing, and
  close the page. It needs audio-master, video-render and video-qc (music-library and
  video-motion-graphics when their part changed).
- Full size by default (a 12-minute 4K film: minutes, and ~8 GB); `--preview` is 1080p.
- **Changes since the approval** stop it with a list: show it to the user, and add `--confirmed` only
  after they agree.
- It waits and prints each step; `--no-wait` returns at once, `--status` says how far it is, `--cancel`
  stops it. The video is `.edit/render/final.mp4` (or `preview.mp4`).
- Failed checks come with their times: fix them with `op` and export again. A clip cut inside a word
  on purpose is reported too; tell the user and leave it if they meant it.

**MCP** (optional): the same as tools (`get_context`, `find`, `apply_ops`, `undo`, `redo`, `export`, `export_status`), quicker for
many small edits: `claude mcp add video-studio -- uv run <this skill>/scripts/mcp_server.py`,
with the agent running in the footage folder. Ask the user before adding it to their setup.

After changes to clips made here, vlog-director's `build.py` refuses to build over them; run it with
`--discard-edits` only if the user agrees to lose them.

## What it shows

- Picture from the 720p proxies (the pixelated copy where video-redact made one).
- Sound from the original files, cleaned and levelled like audio-master: music goes down
  under talking by the same curve. The first opening measures the levels in the background.
- Transitions play as cuts with crossfaded sound, as in the rough cut.
- Keys: space plays and stops, ← → one frame, shift + ← → one second, ↑ ↓ previous / next cut,
  ⌘B splits at the playhead, Q / W cuts away the clip's part before / after the playhead, Delete
  removes the selected clip. While dragging: Option turns snapping off, Esc puts it back.

What the page shows is for judging the edit. The finished loudness, 4K picture and colour are
checked on the rendered file (video-render, video-qc).
