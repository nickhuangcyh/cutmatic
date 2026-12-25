# cut.json — the director's edit decisions

`.edit/plan/cut.json` says **what** plays, in story order. `scripts/build.py` turns it
into `timeline.json` and decides **exactly where to cut** (word gaps, steady ranges,
safe transitions). Never write timeline.json by hand.

Ids come from the catalog: shots `DJI_0655:s001`, sentences `DJI_0655:s0003` (short or
full ids both work).

```json
{
  "version": 1,
  "strategy": "talk",
  "target_duration": 600,
  "scenes": [
    {
      "id": "S01", "title": "出發：二子坪", "purpose": "hook + where we are going",
      "items": [
        {"say": ["DJI_0655:s0000", "DJI_0655:s0003", "DJI_0655:s0004"],
         "why": "opening line + today's route",
         "broll": [{"shot": "DJI_0656:s001", "at": 4.0, "len": 3, "why": "trail while she explains"}]},
        {"shot": "DJI_0669:s001", "len": 3.5, "why": "the view opens up",
         "transition": "xfade"},
        {"shot": "DJI_0675:s001", "len": 2.5, "audio": "mute"}
      ]
    }
  ]
}
```

## Items

Every item becomes one or more main-track clips. `build.py` adds an `id` (`c001`, …)
to each item and each B-roll entry the first time — **keep those ids**: they are what
the rough cut shows on screen and what the user refers to. New items get new ids, after
the highest ever given (`last_ids`, kept by build): a deleted item's id is never reused,
so "c041" always means the same clip to the user.

**Speech item** — `say`: sentence ids, in the order they should be heard.
- Sentences from the same clip that follow each other closely (≤ 1.5 s apart) play as
  one continuous take; anything else becomes a jump cut.
- `drop_fillers` (default true): words video-transcribe flagged as filler / stutter are
  cut out. `tighten` (default true): pauses longer than 0.8 s are cut down to 0.25 s.
- `drop_words`: word ids (`DJI_0655:w00012`, from transcript.json) to cut out by hand —
  a leading 然後 / 所以 / 那, a 就是 that adds nothing. Removed like fillers: the cut lands
  in the word gaps; a word removed mid-sentence makes a jump cut (cover it with B-roll).
- `max_len`: seconds — keep only the opening of what is said (a sound bite for a teaser,
  or a long sentence cut short). build.py ends it at the longest pause that fits, usually
  a phrase boundary, and its warning quotes the last words kept so you can check the bite
  makes sense ("…看到一條蛇"). Otherwise sentences are the finest unit.
- `hold`: seconds to keep the shot (picture and natural sound) rolling after the last
  word — for the camera turning to what was just pointed at ("大家有看到嗎？就是眼前這一
  座"), a reaction, or a view that answers the line. Stops before the next spoken word
  (build warns when it had to stop early).
- `broll`: pictures laid **over** this item while its sound continues. `at` = seconds
  from the start of the item, `len` = seconds (clamped to the item's end). Uses the
  shot's steadiest range unless `in`/`out` (seconds from the shot's start) are given.
  - `at_word` instead of `at`: a word id (`DJI_0207:w00012`) or a few words heard in the
    item (`"泡芙"`); the picture comes in 0.15 s before that word is said. Use it whenever
    a picture matches a word: `at` seconds drift when fillers and pauses are cut, so the
    picture ends up on the wrong word. Not heard (misspelt, cut, ASR wrote it differently)
    → build warns and uses `at` (default 0). Check the word in transcript.json or the
    roughcut-r<N>.md text; ASR may spell a place name its own way.
  - Gaps under 0.1 s between entries are always closed (a one-frame flash of the face).
  - An entry shorter than 0.5 s after clamping is skipped (with a warning).
- `cover: true`: the B-roll must hide the speaker for the whole item — a voiceover
  recorded on a camera with picture, or a talking face the user doesn't want shown.
  build closes gaps up to 0.2 s by stretching the earlier entry, pulls a first entry that
  starts within 0.2 s back to the start, and stretches the last entry to the item's end
  (into the next shot of the same clip when that follows on directly). What is still
  uncovered is a warning with the output time — "c041: 0.4 s of the speaker shows at
  03:12.4": add or lengthen B-roll there. Write entries back to back; no need for hand
  overlaps.
  ```json
  {"say": ["VO10:s0000"], "cover": true, "why": "旁白 VO10：繞道",
   "broll": [{"shot": "DJI_0183:s001", "at": 0, "len": 4},
             {"shot": "DJI_0187:s001", "at_word": "泡芙", "len": 3}]}
  ```
- `gain_db`: optional level change (dB), negative to turn an item down. `levels.py speech`
  suggests one for each item too quiet or too loud and `--apply` writes it (revisions.md,
  "Voices and levels").

**Picture item** — `shot`: one shot id.
- `len` seconds (default 3), centred on video-quality's best range; or `in`/`out`
  in seconds from the shot's start.
- `audio`: `ambience` (default, natural sound at -6 dB), `voice` (full level — when the
  shot has speech you want heard), or `mute`.
- `speed`: e.g. 2.0 for a quick time-lapse feel (sound is sped up too; usually `mute`).

**Asset item** — `asset`: a generated clip registered in `.edit/assets/index.json`
(e.g. `route-01` from video-route-map: the animated map of the next leg).
- Plays whole by default; `len` or `in`/`out` to shorten. Always silent (`mute`).
- Put a leg's route clip right after the line where the vlogger sets off ("我們走吧",
  "往南峰前進") or announces the next stop, before the walking starts.
- A title card (`title-01` from video-motion-graphics `graphics.py asset`: a question
  or chapter title on a dark full-frame card) is cut in the same way, e.g. after the teaser.
- So is a photo the user gives (`end-01` from `graphics.py asset --template photo`: their
  still over a blurred copy with a slow push-in), e.g. the app's stats screenshot as the last item.

**Both:** `why` (one line, shown at gate 2 and in the review file); `transition` on
an item = how it begins: `xfade`, `dip_black`, `dip_white`, `wipe` (`transition_len`,
default 0.5 s). A transition that would fade speech is turned into a cut, with a warning.

## Teaser

A teaser is an ordinary first scene (`"id": "S00"`, title e.g. 精彩預告) of 5–8 very short
items: picture items of 1–2 s and speech items with `max_len` 1–3 s. It is the one place
where shots and lines that appear later in the film are reused on purpose; pick a
different range of the shot (`in`/`out`) than the later use when you can.

## Top level

`strategy`: `talk` or `visual`. `target_duration`: seconds (build reports the real
length against it). `settings`: optional `{width, height, fps}`; otherwise taken from
project.json `output`, else from the footage (4K footage → 3840×2160, the most common
frame rate).

## After building

`build.py` prints the scene table, the total length and warnings (an earlier take used
without its retake, a rejected shot, a transition turned into a cut, the speaker showing
under `cover`, and a **repeated line**: the same ≥ 6 CJK characters / 4 words said in two
or more speech items outside the teaser — "大家好我是…" in every selfie, the same verdict
on the hotel twice. Keep one, ask the user which, unless the repeat is the point). It writes
`.edit/plan/roughcut-r<N>.md` — the cut in readable form with what is said in each clip —
and bumps `timeline.revision` only when something changed.
