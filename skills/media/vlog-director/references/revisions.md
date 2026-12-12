# Applying verbal rough-cut notes (review gate 2)

The user watches `.edit/render/roughcut.mp4`, which shows the scene, clip id and both
timecodes on screen, and says what to change. Turn each note into a cut.json edit,
rebuild, render, qc, and report back.

## Locate
- Timecodes ("02:14 那段", "兩分多那個"): `uv run scripts/locate.py 02:14` — it prints
  the clip there, what is said or shown, and the clips before/after.
- Ids ("c012 換掉", "S03 太長"): `locate.py c012 S03`.
- Descriptions ("看到蛇那段", "招牌後面那個鏡頭"): search `.edit/plan/roughcut-r<N>.md`
  (the current cut, with what is said in each clip) and the catalog.
If a note is ambiguous (two places match), ask with the candidates and their timecodes
instead of guessing.

## Typical notes → edits
| note | edit in cut.json |
|---|---|
| remove a clip | delete the item (or the B-roll entry) |
| shorter / longer shot | change `len`, or `in`/`out` |
| replace a shot | change `shot` to another id, keep the item's `id` |
| cut a sentence | remove its id from `say` |
| "use the other take" | swap the sentence id for the other take's |
| move a section | move the items (or the scene) — ids travel with them |
| too slow overall | shorten breathers, drop repeated points, tighten B-roll lengths |
| "it cuts before the camera shows X" | `hold` on the speech item (seconds after the last word) |
| add something | new item without `id` (build.py assigns the next free one) |

Keep each item's `id`: it is how the next rough cut stays recognisable to the user.

- A line the user says was said but is missing from the transcript: add it with
  video-transcribe `scripts/patch.py add --media <clip> --at START-END --text "…"`, then
  use the new segment id in `say`. Don't hand-edit transcript.json.

## Each round
1. Edit cut.json, `uv run scripts/build.py` (read its warnings).
2. Render (video-render `--roughcut`) — only changed parts re-render — then video-qc.
3. Append to `.edit/plan/revisions.md`: revision number, the user's notes in their
   words, what you changed (clip ids), new length.
4. Tell the user what changed, with the new timecodes of the changed places
   (`locate.py` after the rebuild), and the new total length.

## Locking
When the user approves ("定剪", "可以了", "OK 就這樣"), check the latest qc passed for
this revision, then `uv run scripts/lock.py picture`. From then on build.py refuses
changes; if the user later wants picture changes, confirm that captions (if already
reviewed) will need re-checking, then `lock.py picture --release`.
