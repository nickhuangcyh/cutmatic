---
name: video-localize
description: >-
  Make other-language versions of a finished vlog — first works out with the user which viewers abroad would want
  this video (what it shows, where the channel's viewers already are, who searches for these places) and recommends
  languages, then after the user picks, translates the captions (timed to the original, condensed to each
  language's line length and reading speed), the title / description / chapter names / tags for that market's
  searches, and the thumbnail text; checks every line, keeps place names consistent through a glossary, writes
  `captions.<lang>.srt`, the YouTube localizations and the thumbnail texts. Use this whenever someone wants their
  video in another language: "翻成英文字幕", "做日文版標題", "多國語言", "給外國人看", "要翻成哪些語言",
  "translate the subtitles", "localize the title", "add English captions". Not for the original captions
  (video-captions), not for uploading (youtube-publish).
compatibility: Needs uv. Reads the locked captions (`.edit/captions/cues.json`), `.edit/publish/metadata.json` (youtube-metadata) and `.edit/plan/thumbnails.json` (video-thumbnail). The agent translates; no translation service is used. OpenCC (installed on first run) prefills Simplified Chinese.
---

# video-localize

You translate. The script prepares the files, checks what you wrote against each language's
subtitle rules, and puts the results where youtube-metadata, video-thumbnail and
youtube-publish pick them up. Translate for a viewer of that language, not word for word.

Reply in the user's language, including tables and the back-translations' headings.

## 1. Who would watch it? (before any translating)

**An episode of a series that was translated before** (`metadata.py series` lists its
`languages`, or `channel.json` → `localize.languages`): skip the interview. Say which
languages the last episodes used and ask only whether to keep them ("跟上一集一樣 8 種
語言？"). Then `localize.py prepare` with no languages starts from them.

`uv run scripts/localize.py audience` prints what bears on the choice:
- what the film shows and the places on screen
- the channel's audience
- where viewers already come from, if youtube-analytics has run

Then **ask the user, in one message**:
- which markets they want to grow in, and which they already get comments from
- how much effort they want: captions only, or titles and thumbnails too

Recommend 1–3 languages with a reason each, using `references/audiences.md`. For example,
a Taiwan hiking vlog → English (international hikers and expats), Japanese (Japanese hikers
love Taiwan's mountains), Korean. Ranking an extra language low is fine; recommending ten
isn't. Record your recommendation with
`localize.py audience --recommend en ja --note "<why>"`. **Wait for the user to choose**,
then record their choice with `localize.py audience --choose en ja`.

## 2. Prepare

The captions must be locked (gate 3). The title should be approved (youtube-metadata), and
the thumbnails rendered if they should be translated too.

`uv run scripts/localize.py prepare en ja`. Per language it writes
`.edit/localize/<lang>/review.md` (captions) and `text.json` (title, hook, body, chapter
names, tags, hashtags, thumbnail texts). It also adds the glossary,
`.edit/localize/glossary.json`, already holding the names the channel's earlier videos used
(the channel's `glossary.json`: 台北大縱走 → Taipei Grand Trail) for every term this video
says, and each language's footer from `channel.json` → `description_footer`. Check them,
don't retype them. **Fill the glossary first**: every place and proper noun in
each language (七星山 → Mt. Qixing / 七星山（チーシンシャン）). `apply` checks that every
caption uses these names. `references/names.md` explains how Taiwanese place names are
written in each language.

**Simplified Chinese** (`zh-Hans`, or `zh-CN` / `zh-SG`) from a Traditional original:
`prepare` fills the empty lines with OpenCC `tw2sp` (影片→视频, 計程車→出租车) plus a few
fixes it misses (按讚→点赞, 販賣機→自动售货机, 紀錄→记录). Prefilled captions are marked
`auto` after the time, and prefilled texts are listed in text.json `prefilled`. Read each
one, fix the wording, then delete the mark (and empty `prefilled`). `prepare` never
overwrites a line that already has text.

## 3. Translate

- **Captions** (`review.md`): write the translation after the second `|` on each line.
  - Condense: a subtitle is read while watching, so meaning beats every word.
  - Keep the speaker's tone (playful stays playful).
  - ` / ` breaks a long line into two (Latin scripts: 2 × 42 characters; Japanese and
    Korean: 2 × 16).
  - `^` joins this caption's time to the line above, when two short Chinese lines read
    better as one sentence.
  - `-` leaves a caption out (a filler that means nothing in translation).

  Faster than editing each line: write `12|translation` lines (the cue's number, one per
  line) to a file and run `localize.py fill en <file>`. It writes them into `review.md`,
  refuses unknown or repeated numbers, and lists what is still empty.

  Work scene by scene. For long films or many languages, subagents can work in parallel if
  each gets the glossary. **Give each subagent its own languages and its own folder**:
  it edits only `.edit/localize/<lang>/` and keeps any helper script in
  `.edit/localize/<lang>/work/`, never in a shared scratchpad (two helpers named `texts.py`
  overwrote each other's languages in a real run). Only you run `apply`, one language
  after another, and `glossary.json` is yours: subagents report new names to you.
- **`text.json`**: these are adaptations, not translations.
  - **Title**: rewrite it for that market's search, with the place in the form they search
    ("Mt. Qixing", "Taipei hike") and the hook. ≤ 100 characters, the important part first.
  - **Hook and body**: natural, with the practical facts foreigners need (how to get
    there, the MRT/bus, difficulty).
  - **Chapter names**: each one must be named.
  - **Tags**: 2–5 search terms in that language when several languages are made, up to 10
    for one or two. Every language's tags share YouTube's single 500-character budget
    with the original's: `apply` prints what is used and by which language. **Hashtags**: 2–3.
  - **Thumbnail texts**: as short as the original, or shorter. Use the accent `[word]`
    marks again.
- Never add facts the original doesn't contain.
- **When the original is wrong or misspoken** (a route in the wrong order, a wrong name or
  number), don't fix it or keep it silently. List each case with its cue ids and what is
  right, and ask the user whether the translations should correct it. Viewers of another
  language can't hear the slip, so they just get the wrong fact. The original-language
  captions keep what was said. Write the user's decision in text.json `notes`; `apply`
  prints it.
- **Simplified Chinese** is mostly converting, but read it as a Mainland or Malaysian reader:
  fix Taiwan-only words, add a line like "提供简体中文字幕" to the hook or body, and write
  hashtags the way they search (#台湾徒步).

## 4. Apply and check

`uv run scripts/localize.py apply en` checks every caption (length per line, number of
lines, glossary names) and every text. Fix the ERRORs and apply again. Reading-speed warnings
are fixed by condensing or by `^`. A caption, title, tag or thumbnail text with a word from
`.edit/project.json` → `avoid_terms` is an ERROR and nothing is written: a translation must
not bring back a name the original left out (a Simplified spelling of a Traditional term is
caught too when OpenCC is installed, which this script's dependencies include). When it is clean, it writes:
- `.edit/localize/en/captions.en.srt`
- `.edit/publish/metadata.json` → `localizations.en`
- `.edit/plan/thumbnails.json` → `localized.en`

It also prints a few **spot-check lines**.

Then run the sibling skills:
- youtube-metadata `metadata.py check`: composes the language's description with its
  chapters and footer, and checks the limits. The user approves the metadata again.
- video-thumbnail `thumbnail.py render --lang en`: draws `T1.en.jpg …` and
  `preview.en.jpg`. Look at the preview, because text length changes the layout.

## 5. Show the user (the review point)

Per language, show:
- the title and the hook
- the spot-check lines with a back-translation into Chinese, so a user who doesn't read
  the language can judge them
- the thumbnail preview
- what you condensed or adapted on purpose

Apply their notes, apply again, and repeat until they agree. Then keep what the next
video reuses: `uv run scripts/localize.py channel-save` saves the glossary's names, each
language's footer and the languages to the channel (to the series when the video has one;
`--terms` limits the names to the recurring ones, `--overwrite` replaces older ones). Then
hand over to
**youtube-publish**: it sends the localized title and description and uploads each
`captions.<lang>.srt` as a caption track. The API sets one thumbnail per video. Use the
localized thumbnails where YouTube Studio offers a thumbnail per language, or for posts on
other platforms.

## When things change

- **The captions are re-edited** after translating: `prepare` again. Translations of
  unchanged lines are kept, and only new or changed lines are empty.
- **The title changed**: `apply` warns. Update `text.json`.

`localize.py status` and vlog-director's status line 24 show each language.
