---
name: youtube-metadata
description: >-
  Write what goes to YouTube with a finished vlog — title candidates built to be clicked and found, the description
  (hook, body, chapters timed from the cut, music credits, the channel's footer, hashtags), tags, category, languages,
  recording date and AI disclosure — after asking what only the user knows (who should find it, what they'd search,
  links, sponsors). Checks YouTube's limits, writes `.edit/publish/metadata.json` and a ready-to-paste description;
  keeps a channel profile (with editing preferences) shared by every video. Optional engagement texts: a pinned
  comment ending in a question, a community quiz answered in the film (with timestamps), a poll. Use this whenever
  someone wants a title, description, tags, chapters, 資訊欄 or viewer interaction: "幫我想標題", "寫影片說明",
  "下標籤", "章節時間軸", "SEO", "置頂留言", "社群測驗", "title ideas", "write the description", "pinned comment",
  or after the final render. Not for the thumbnail (video-thumbnail), other languages (video-localize) or uploading
  (youtube-publish).
compatibility: Needs uv. Reads the vlog pipeline's `.edit/` (timeline, outline, captions, describe, cards, music credits, GPX); works best after the final render. The channel profile lives in a folder the user chooses, shared by every video.
---

# youtube-metadata

The title and the first two lines of the description decide whether a video is clicked;
the tags, chapters and description decide whether it is found. You write the words, from
what the film really contains and what the user tells you. The script works out what can be
calculated: chapter times, the composed description, YouTube's limits.

**Never invent facts.** Place names, heights, distances and what happened come from the
digest (speech, captions, cards, the GPX) or from the user. A number you can't source stays
out, or you ask about it.

## 1. The channel (once, then reused)

`uv run scripts/metadata.py channel show`. If the project isn't linked to a channel folder
yet, ask the user where their channel folder is, or where they want one (for example
`~/YouTube/<channel>`). Then run `channel use "<folder>" --name "<channel name>"`. On first
use, fill `channel.json` with the user. Ask what you can't see, in one message:

- what the channel is about and who watches it (age, interests, where they live)
- the voice of titles and descriptions (calm and informative? playful?)
- the fixed footer: social links, gear list, sponsorship policy. It can be per language:
  `{"zh-TW": "…", "en": "…"}`.
- default tags and hashtags, the category (19 = Travel & Events), series and playlists
- brand colours and font, which video-thumbnail uses

Skip anything they don't care about. If `insights.md` exists in the folder (youtube-analytics
writes it), read it. It holds what earlier videos taught about titles, hooks and length.

`channel.json` → `edit` holds the series' editing preferences, which vlog-director and
audio-master read for every video. Change them with `channel edit` and dotted keys under
`edit`. Values are JSON when they parse, are checked against the schema, and `--unset`
removes one:

```bash
uv run scripts/metadata.py channel edit --set mix.duck_db=22 --set mix.music_up_db=8 \
  --set never_mute_clips=true --set 'music.genres=["country","acoustic"]' \
  --set teaser_title_card.enabled=true --set cards.heights=official
uv run scripts/metadata.py channel edit --unset mix.ambience_db
```

## 2. Read the film

`uv run scripts/metadata.py digest` and read `.edit/publish/digest.md`. It has the scenes
with their time ranges, what is said in each, the cards, the strongest shots, the route, the
filming dates and the music credits. Don't read the raw analysis.

## 3. Ask the user (one message, only what you can't know)

- **Who should find it, and what would they type?** These are the search terms. Suggest
  a few from the digest (place names, the activity, "新手", "一日遊", "路線") and let them
  correct you.
- **Why watch this video and not the ten others on the same trail?** The angle can be a
  first time, a hard condition, a tip, a view, or a feeling.
- Links to include, a sponsor or paid promotion, the series or playlist.
- Anything the digest leaves uncertain: a place name only heard once, the date.

## 4. Write `.edit/publish/metadata.json`

Run `uv run scripts/metadata.py draft` first. It starts the file from the channel defaults
and proposes chapters. Run `uv run scripts/metadata.py chapters` to see the chapter times.
Then write the fields (`references/metadata-format.md` lists all of them).

- **`title_candidates`: 3–5 titles**, each with a `why`. Vary the angle:
  - a keyword-first title (the place or activity people search)
  - a curiosity or emotion title (what happened, without giving the end away)
  - a number or result title (時間、高度、花費)

  Put the words that sell the video in the first ~20 characters, because phones cut
  titles off. Write it as a person would say it, without clickbait the video doesn't
  deliver. `references/titles.md` has patterns and things to avoid.
- **`description.hook`**: 1–2 lines that make someone press "more". It's a promise, not a
  summary. Include the main search term once, naturally.
- **`description.body`**: route facts from the digest (distance, climb, time, transport),
  tips the user gave, context. Leave out chapters, credits and the footer: `check` adds
  them.
- **`chapters`**: rename the proposed chapters for viewers scanning the progress bar (what
  happens and where, ≤ 30 characters). YouTube needs ≥ 3 chapters of ≥ 10 s each, and
  `check` enforces that.
- **`tags`**: about 10–20 tags. Use the place names (all their common forms), the activity,
  the region, the search terms from step 3, and the channel defaults. Stay under 500
  characters.
- **`hashtags`**: 3–5, most specific first. The first 3 show above the title.
- `recording_date` comes from the digest. Set `contains_synthetic_media` to true only if
  AI made realistic-looking content in the video (an AI-generated thumbnail doesn't count).
  Set `paid_promotion` if there is a sponsor; the user ticks it in Studio.
- `notes`: the user's answers, so the next round doesn't ask again.

## 5. Check and show (the review point)

`uv run scripts/metadata.py check`. Fix every ERROR and check again. Then show the user
`.edit/publish/metadata.md`:
- the title candidates with your recommendation and why
- the description exactly as it will appear
- the tags and the settings

Mention the warnings worth their attention. Apply their changes to metadata.json, then
check again. When they agree, run `uv run scripts/metadata.py approve`. It refuses if
anything changed since the last check.

## 6. Hand over

- Give the user `.edit/publish/description.txt`, ready to paste.
- Ask whether to make other language versions (**video-localize**), make the thumbnail
  (**video-thumbnail**, which pairs with the title: the thumbnail text should add to the
  title, not repeat it), and write it all onto YouTube through the API (**youtube-publish**,
  which keeps a record of what was sent).

If the cut or the music changes later, the chapter times or credits go out of date.
vlog-director's status says so; run `check` again and get approval again.

## Engagement (optional)

When the user asks how to get viewers talking, or after publishing, offer texts that invite
replies. YouTube's API can't create community posts, so the user pastes them by hand.

1. `uv run scripts/metadata.py engage prepare` starts `.edit/publish/engage.json` and lists
   the chapters and the captions that state facts, with their times.
2. Write in the film's language:
   - **`pinned_comment`**: a short comment the user pins under the video, ending in a
     question viewers can answer ("你走過哪一段？").
   - **`quiz`**: 2–3 questions whose answers are facts said in the film (why a place has
     its name, a temperature, a bit of history). Each has exactly 3 `options`, the right one
     in `answer`, the film time where it is said in `at` (m:ss) and the words said there
     in `keywords`. Never ask about something the film doesn't say.
   - **`poll`** (optional): 2–4 choices for the next video.
3. `uv run scripts/metadata.py engage check` checks these rules and that each answer's time
   is in the film, near a caption with its keywords. Fix the ERRORs, then show the user
   `.edit/publish/engage.md`.

Timing to tell the user:
- Pin the comment as soon as the video is public.
- Post the quiz 1–2 days after release, and the answers the next day with each answer's
  time in the film, so people go back and watch.
- A Thursday or Friday evening release catches people searching for a weekend hike. This
  is a rule of thumb, not a measured fact; youtube-analytics shows when their viewers watch.
