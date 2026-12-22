# Outline (review gate 1)

Write `.edit/plan/outline.md` in the user's language and show it in the chat. It is a
proposal the user can change in a sentence, so keep it short and concrete: they should
be able to picture the video. Use this structure:

```markdown
# <working title>

**Length:** about 12 min (footage: 26 min usable, 12 min of talking)
**Strategy:** talk-driven — you explain the route and history as you go (46% of the
usable footage is talking); scenery is laid over your talking and used between stops.
**Feel:** <one line: pace, mood, who it's for>

## Story
0. **S00 精彩預告 (0:00–0:12)** — <the moments>; ends on the title card
   「能順利登上台北第一高峰嗎？」.
1. **S01 開場：選舉日的大縱走 (0:12–0:50)** — hook: <the line or moment that opens>;
   then where we are going. Uses: G01 opening selfie, best take of the route line.
2. **S02 二子坪 (0:50–2:10)** — <what happens, which highlight carries it>.
...
N. **S08 小油坑：終點 (10:40–12:00)** — <arrival, sulphur steam, the closing summary>;
   ends on a calm 15–20 s outro shot for YouTube's end screen (no talking, no cards).

## Music
1. **M0 預告 (S00, 0:10)** — happy, punchy; its own track
2. **M1 出發 (S01–S02, 2:30)** — calm, steady enough to sit under talking
...

## 字卡（草稿）
- <for a trip: every attraction, hotel and meal — "Day 2 · 白川鄉合掌村", "晚餐 · 飯店會席料理";
  for a hike: trailhead, summit, hut. Names from the itinerary and signs>

## 旁白（如果有）
- <only when the user records narration: "VO01 S01 起飛到降落 (7 s)" … — the script itself
  goes in .edit/plan/voiceover.md (references/voiceover.md)>

## 隱私
- **入鏡：** <who may appear — the user's own words, e.g. 同行的朋友可以入鏡>
- **打碼：** <whose faces to blur (video-redact): none / strangers / listed people or clips>
- **不能出現的字：** <names never shown or said in text: an organisation from the itinerary,
  a full name → project.json `avoid_terms`>

## Left out (and why)
- <material deliberately not used: repeated walking shots, an explanation that repeats
  an earlier one, a clip that seems to be from another trip>

## Questions
- <only real decisions: e.g. "the snake moment is shaky but funny — keep it?",
  "two clips look like Kyoto — leave them out?">
```

Guidelines:
- **Lengths:** give each scene a time range that adds up to the target. If the user
  gave no target, propose one from the material (good talking + strong visuals), and say
  so. Typical: 10–15 min for a day trip.
- **Hook first:** by default open with a **teaser** of about 10 s: the film's best
  moments cut fast (the hardest stretch, a funny or surprising reaction, the arrival,
  the most striking view), so viewers know why to watch to the end. Then the real
  opening. List it as scene S00 with the moments you chose; the user can ask for a
  plain opening instead (project.json `teaser: false`).
- **Question title card:** after the teaser, a dark card with the film's central
  question, ≤ 14 CJK characters ("能順利登上台北第一高峰嗎？"). Write it into S00 as the
  last moment, so the user can change the words; leave it out if they don't want it
  (on by default when the channel pref `edit.teaser_title_card.enabled` is true).
- **Ending:** the last 15–20 s are YouTube's end screen: a calm, uncluttered shot (a
  wide view, walking away), no talking or cards, the last music block ending on its own
  ending at the last frame.
- **Cards and privacy are asked now**, not after the final render: list the cards in
  "字卡（草稿）" and fill "隱私" from the user's answers (project.json `privacy`,
  `avoid_terms`). Leave out the sections that don't apply.
- **End info card (optional):** offer a 10–12 s still with the trip's facts (distance,
  climb, time) after the goodbye, on an upbeat track — a music block of its own.
- **Every scene has a job** (purpose). A scene without a job is a candidate to cut.
- **Name the material** by group and moment, not by ids — ids go in cut.json.
- **Strategy:** state the choice and the number behind it, so the user can overrule it.
- **Music blocks:** group neighbouring scenes into blocks of about 2–3 minutes, each with
  one mood (calm, bright, happy, inspirational, dramatic, funky — the library's mood
  folders). The track changes only at the first cut of a block; the teaser is a block of
  its own; no track is used twice. Change of place or of feeling is where a new block
  starts. Moods only here — the tracks are picked after the captions are locked (SKILL.md
  step 7), when the block lengths are final.
- Don't render or build anything before the user answers. A changed outline is a new
  version of this file; keep the old wording out of the chat.
