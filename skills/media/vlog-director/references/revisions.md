# Applying verbal rough-cut notes (review gate 2)

The user watches `.edit/render/roughcut.mp4`, which shows the scene, clip id and both
timecodes on screen, and says what to change. Turn each note into a cut.json edit,
rebuild, render, qc, and report back.

If video-studio is installed, most notes need none of this: change the timeline with its
`studio.py op` (see its SKILL.md) and the user sees it at once and can undo it, no render, no qc
until the export. Its `context` says what "this one" is, `find` where a word or a time is. Use the
rounds below for a new structure, for notes on a rendered file, or without the Studio. Once clips
were edited there, `build.py` refuses to build over them; ask the user before `--discard-edits`.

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
| "too quiet, I can't judge it" | `levels.py speech --apply` (see below), or the item's `gain_db` |
| a stranger's voice is too loud | in/out where they are silent (see below) — never `mute` |
| "the picture is late / on the wrong thing" ("講到泡芙的時候已經到麥茶了") | `at_word` on the B-roll entry instead of `at` |
| "my face flashes between the B-roll" (a voiceover) | `cover: true` on the item; read build's "speaker shows at" warnings |
| "let me see this longer" ("有一些景可以停留久一點") | `hold` on the item (or a longer `len`/`out`); check every other item in build's "picture left after the last word" list too, not only the one named |
| "keep what I say" ("我有講話的地方盡量幫我留著") | put back everything in build's "talking left out" list, then offer to save `edit.keep_speech=all` for the channel |
| "this line is said again" ("大家好我是… 只留第一次") | remove the later `say` ids (or `drop_words`); build's "repeated line" warning lists them all |
| "you cut my explanation" | put the sentences back with B-roll over them; never drop it again for pace |
| "too much B-roll, I want to see me talking" | shorten or remove `broll` entries on that item |
| "meals / the bridge too short" | longer `len` or a later `out`, to the reveal or the whole view (travel.md) |

Keep each item's `id`: it is how the next rough cut stays recognisable to the user.

- A line the user says was said but is missing from the transcript: add it with
  video-transcribe `scripts/patch.py add --media <clip> --at START-END --text "…"`, then
  use the new segment id in `say`. Don't hand-edit transcript.json.

## Voices and levels
- **A passer-by's voice.** When a stranger films the vlogger (a summit photo, a group
  shot), their voice is next to the mic and much louder than the vlogger's. Never hide it
  by muting the whole clip: a silent clip in a talking film feels broken. Run
  `uv run scripts/levels.py <clip>`: it marks the near-mic runs `LOUD` and prints clean
  ranges of ≥ 1 s. Its times are seconds into the clip; cut.json `in`/`out` count from the
  shot's start, so subtract the shot's start. If no clean range is long enough, drop the
  clip. Tell the user which clips you trimmed or dropped, and why.
- **Levels that jump between clips.** `uv run scripts/levels.py speech` measures every
  talking item of the current timeline (EBU R128 integrated loudness of its clips) and
  suggests a `gain_db` toward −19 LUFS: up to +16 dB for items more than 4.5 LU under it
  (held so the peak stays ≤ −1 dBFS), and a negative gain for items more than 1.5 LU over it
  (`--no-lower` keeps loud items as they are). It prints the spread (loudest − quietest item)
  before and after, and warns over 6 dB — users hear that ("c059 開始聲音才比較正常，前面
  好像都偏小聲?"). `--apply` writes the gains into items that have none; `--replace` also
  rewrites a gain that still leaves its item "still low" or "still loud". `--slack 1.5`
  evens them out tighter. Run it before **every** rough cut, the first and each revision,
  then build and render. (Once the cut was edited in the Studio or is locked, `--apply`
  changes the clips on the timeline itself: nothing to build.) The gain carries into
  audio-master's mix; check those clips again in the preview.

## Each round
1. Edit cut.json, `uv run scripts/build.py` (read its warnings).
2. Render (video-render `--roughcut`) — only changed parts re-render — then video-qc.
3. Append to `.edit/plan/revisions.md`: revision number, the user's notes in their
   words, what you changed (clip ids), new length.
4. Tell the user what changed, with the new timecodes of the changed places
   (`locate.py` after the rebuild), and the new total length against the target — notes
   usually make the film longer; let the user decide whether that is fine.
5. New items get new ids (build continues after `last_ids`); a removed id is never
   given to something else.

## Locking
When the user approves ("定剪", "可以了", "OK 就這樣"), check the latest qc passed for
this revision, then `uv run scripts/lock.py picture`. From then on build.py refuses
changes; if the user later wants picture changes, confirm that captions (if already
reviewed) will need re-checking, then `lock.py picture --release`.
