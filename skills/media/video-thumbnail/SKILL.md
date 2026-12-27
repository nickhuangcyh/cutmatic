---
name: video-thumbnail
description: >-
  Design the YouTube thumbnail for a finished vlog — picks the strongest frames of the film (highlight score, faces,
  the sharpest moment of each shot, clear of place cards), asks the user what the video should promise at a glance,
  proposes 2–3 variants (big outlined text with an accent word, a colour band, a number badge) that pair with the
  title instead of repeating it, renders them at 1280×720 under 2 MB and shows them as YouTube does (home grid,
  sidebar, phone, with the length badge) so tiny-size legibility is judged before uploading. Optional: cut the
  person out in front of the text (local), or an AI-touched frame (OpenAI / Gemini, only with the user's OK).
  Re-renders the variants in other languages for video-localize. Use this whenever someone wants a thumbnail /
  縮圖 / 封面: "幫我做縮圖", "設計封面", "哪個畫面適合當縮圖", "縮圖 A/B 測試", "thumbnail ideas", "make a
  thumbnail", or after the final render of the vlog pipeline. Not for the title (youtube-metadata) or uploading it
  (youtube-publish).
compatibility: Needs uv and ffmpeg (frames from the final or preview render) and a CJK font (Noto Sans TC recommended). Python deps (Pillow, numpy, OpenCV for face crops) install on first run; cutout.py adds rembg (~170 MB model); ai.py needs OPENAI_API_KEY or GEMINI_API_KEY.
---

# video-thumbnail

A thumbnail is seen at 168 px wide in the sidebar, next to a title, among a dozen others.
It works when one picture and 2–6 words make a promise that the title completes. Build it
from the real film: the frames come from the final render, so they carry the film's colours
and nothing the video doesn't contain.

## 1. Know what it should say

- Read `.edit/publish/digest.md` (youtube-metadata's `metadata.py digest` writes it) and the
  title in `.edit/publish/metadata.json`, if it exists yet. The thumbnail and the title are
  designed together: the title carries the place and keywords, the thumbnail carries the
  feeling or the payoff (「一小時登頂」, 「差點放棄」, a number).
- **The thumbnail text must make sense on its own.** Most people decide from the picture and
  its words before they read the title. 「下午[再走一段]」 only means something next to the
  title; 「挑戰一天 / [走兩段？]」 is a promise anyone gets. If the best words are already in
  the title, change the title (youtube-metadata) rather than weaken the thumbnail.
- The channel's `brand` (colours, font, `label`), its series (`metadata.py series`: the
  label of this episode) and `insights.md` come from the channel folder
  (`metadata.py channel show`). Look at the channel's earlier thumbnails too (the user's
  folder or the episodes' links): a series keeps one look, and a viewer of episode 4
  should recognise episode 6.
- **Ask the user, in one message, only what you can't tell:**
  - what someone should feel or learn at a glance (the view, the struggle, the achievement,
    a tip)
  - whether their face should be on it, and if so, which expression. A vlog where the
    person talks to the camera usually wants them on it: propose a frame with their face
    unless they say otherwise
  - whether the channel has a series look to keep (if the series has a `label`, it does:
    use `"series": true`)
  - words they want, or words they never use

  Suggest answers from the digest so they can simply agree.

## 2. Candidate frames

`uv run scripts/thumbnail.py candidates`. It picks the strongest described shots (faces
count extra), finds the sharpest frame of each clear of place cards and transitions, and
writes `.edit/publish/thumbnails/candidates.jpg`, a labelled sheet. **Look at the sheet.**
Pick frames that read at a small size: one clear subject, a face with an expression,
contrast, room for text on one side.

- The user names a moment ("0:41 那個畫面"): `thumbnail.py frame --at 41`.
- The user names a clip, even one that is not in the cut (a summit photo someone else shot):
  `thumbnail.py frame --clip DJI_0120 --at 2.9`, in seconds of that clip. It reads the
  original at full size and adds candidate `C01`.
- A moment in a talking shot (a gesture, an expression): run
  `thumbnail.py burst --clip <clip> --from 9 --to 12.6 --face`. It writes
  `burst-<clip>-9-12.6.jpg`, every 1/6 s with its time, and a grid of face crops, and prints
  the frames sharpest first. **Look at both grids.** Pick the frame where the gesture is
  complete, the eyes are open and the mouth is closed (or the expression is clear), and the
  picture is sharp. Then add it: `burst ... --pick 10.5` (or `frame --clip … --at 10.5`).
- **The user's face is their choice.** Before building a thumbnail around it, look through
  *all* their footage, not just the moment that fits the story:
  `thumbnail.py faces` writes `faces-1.jpg …`, their clearest, most frontal frame of every
  second of every clip with a face, labelled clip + second. Look at every sheet, `burst` the
  best moments, show the user 2–3 you recommend side by side, and wait. What people picked
  and rejected in real use: a slight natural smile, a straight head and open eyes, soft light
  (dusk, open shade); never a mouth caught mid-word, even when that frame is the sharpest,
  nor a face lit from below or by a lamp at night, even when the story is the night (put the
  dusk portrait in front of the night view: "person" below).
- The user has a photo: `thumbnail.py frame --image ~/Desktop/photo.jpg`.
- No good frame at all: say so. A weak thumbnail costs more than the time to shoot one.

## 3. Propose 2–3 variants

Write `.edit/plan/thumbnails.json` (`references/plan-format.md`). Each variant is a
different idea, not a different colour (up to 6 can be drawn to compare; `choose` takes 3).
For example:
- **T1**: the payoff in big text (`bold`, 「一小時[登頂]」 with the accent word)
- **T2**: a number badge with a reaction (`badge`, 1120m + 「我低估了[七星山]」)
- **T3**: the view alone with a short `band`
- **A series episode**: `"series": true` draws the channel's label (「台北大縱走第六段」 in its
  green pill) in the top corner, the headline below it, and `pill` a short fact above the
  bottom-right corner (「攻頂九五峯 375m」, `pill_color` red by default). Never shorten the
  series label to make it bigger: it is the series' mark, not the headline

Rules (`references/design.md`):
- **2–6 words** (Chinese ≤ 8 characters) in the headline, never the title again
- never a word from `.edit/project.json` → `avoid_terms` (an organisation's name, how the trip
  was booked): `render` stops with an ERROR, in every language
- one accent word in `[brackets]`
- text on the calm side of the picture (`position: auto` finds it), never over a face or a
  hand making a gesture: move it with `position`, `valign` (`top` keeps the lower half free for an animal or a
  view) or `crop`, and the pill with `pill_position`
- nothing in the bottom-right corner, where YouTube draws the length
- each variant has a `why`

## 4. Render and look

`uv run scripts/thumbnail.py render` writes `T1.jpg …` and `preview.jpg`, which shows each
variant on YouTube's home grid, in the sidebar and on a phone, with the title. **Look at
preview.jpg before showing anything.**
- Fix every warning: text too small in the sidebar, too many words, text under the
  length badge, or text over a face (found with the same face detector as `burst`, when
  OpenCV is there). Shorten the words, reframe with `crop`, or change the template.
- Render again. Only changed variants are redrawn.

**Optional, only when it helps:**
- **Subject in front of the text:** `uv run scripts/cutout.py F03`. It runs locally and the
  first run downloads ~170 MB. Look at `masks/F03-cutout.png`, then set `"cutout": true` (or
  `"outline"` for a white edge).
- **The person from another moment of the film** (the best view and the best face are rarely
  the same frame): `cutout.py C07` for the face, then `"person": {"frame": "C07", "x": 0.8,
  "height": 0.85}` in a variant whose `frame` is the view. The text stays beside them, and
  every language gets the same picture. Look at `masks/C07-cutout.png`: take out leftovers
  (a lantern, a strap) with `erase`. Only someone who was there in this film, over a place
  of this film.
- **AI-touched frame** (better light, sky, clarity): this sends the frame to OpenAI or
  Google, so **ask the user first** and name the provider. Then run
  `uv run scripts/ai.py F03 --provider openai --prompt "..." --confirmed`. It adds candidate
  `A01`. Compare it with the original: same place, same faces, nothing added. Never use an
  AI frame that shows something the video doesn't. Tell the user which variants use AI.

## 5. The user's choice (the review point)

Show the user `preview.jpg` and the variant files, and recommend one, with the reason in a
sentence. They can:
- change words or colours, or ask for another frame: edit the plan and render again
- pick up to 3 for YouTube's Test & Compare: `uv run scripts/thumbnail.py choose T2 T1`

The first is the one youtube-publish sets. Others go into Studio → Test & Compare by hand
(the API can't), and YouTube then shows whichever gets watched most.

## Other languages

**video-localize** writes `localized.<lang>` texts into the plan. Then
`uv run scripts/thumbnail.py render --lang en` draws `T1.en.jpg …` with a font for that
language and a `preview.en.jpg` with the translated title. The same rules apply: short,
and judged in the preview. A gesture can mean something else in another country, so the
translated text must say what the gesture says (`references/design.md`).

- **Fonts.** Simplified Chinese (`zh-Hans`, `zh-CN`, `zh-SG`) and Traditional (`zh-TW`,
  `zh-HK`) get different fonts: a Traditional-only font such as Noto Sans TC has no 枫 or
  车 and drew blanks. The script takes the first installed font that has every character
  of the texts (Noto Sans SC, Source Han Sans SC or the Pan-CJK `SourceHanSans-Heavy.otf`,
  PingFang, Hiragino Sans GB for Simplified). If it still reports missing glyphs, install
  Noto Sans SC / JP / KR, or set `EDITKIT_THUMB_FONT` to a font file.
- **Longer text.** A translation is usually longer than the original. In two variants of
  a real vlog it grew over the face; the face warning catches that. Shorten the
  translation first (it is a thumbnail, not a sentence), then move it.

## Files (`.edit/publish/thumbnails/`)

- `candidates/F01.jpg …` (film), `P01` (photos), `A01` (AI versions), `C01` (clips),
  `candidates.jpg`. Running `candidates` again replaces the automatic film frames with new ids
  (never reused) and their masks; photos, AI versions, clip frames and frames picked with
  `frame --at` are kept
- `faces-1.jpg …`: the person across all the footage (rewritten by each `faces`)
- `burst-<clip>-<from>-<to>.jpg` and `…-faces.jpg`: the frames of a moment
- `T1.jpg …`, `T1.en.jpg …`: 1280×720 JPEG, under 2 MB
- `preview.jpg`
- `masks/`
- `thumbnails.json`: candidates, rendered variants with their warnings, the choice (schema
  `references/schemas/thumbnails.schema.json`)

vlog-director's status line 23 shows the thumbnails, and says when the cut changed after
the frames were taken.
