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
yet, the error names the folder linked last (kept in `~/.config/cutmatic/defaults.json`):
confirm it with the user, or ask where their channel folder is or should be (for example
`~/YouTube/<channel>`). Then run `channel use "<folder>" --name "<channel name>"`. Never
go looking through the user's other footage folders for it. On first use, fill
`channel.json` with the user. Ask what you can't see, in one message:

- what the channel is about and who watches it (age, interests, where they live)
- the voice of titles and descriptions (calm and informative? playful?)
- the fixed footer: social links, gear list, sponsorship policy. It can be per language:
  `{"zh-TW": "…", "en": "…"}`.
- default tags and hashtags, the category (19 = Travel & Events), series and playlists
- brand colours and font, which video-thumbnail uses

Skip anything they don't care about. If `insights.md` exists in the folder (youtube-analytics
writes it), read it. It holds what earlier videos taught about titles, hooks and length.

**Series.** When the video is one episode of a series (sections of a long trail, days of a
trip), the series lives in `channel.json` → `series` (references/metadata-format.md,
"Series"): the thumbnail label (`台北大縱走第{n_zh}段`, and per language), the playlist,
the release slot (`thu 19:00 Asia/Taipei`), the languages it is translated into and the
episodes already out. Link the video once: `metadata.py series use <id> --n 6`.
`metadata.py series` then shows the label per language, the next release time and the
earlier episodes with their links. Use them for the description's series list, the end
screen and the pinned comment, instead of asking for links the channel already has.
`draft` fills in the playlist. youtube-publish adds each episode it sends; record older
ones with `series episode --n 4 --url …`. When the user says "跟上一集一樣" (same playlist,
same day and time, same languages), save it to the series so the next episode starts from it.

`channel.json` → `edit` holds the series' editing preferences, which vlog-director and
audio-master read for every video. Change them with `channel edit` and dotted keys under
`edit`. Values are JSON when they parse, are checked against the schema, and `--unset`
removes one:

```bash
uv run scripts/metadata.py channel edit --set mix.duck_db=22 --set mix.music_up_db=8 \
  --set keep_speech=all --set route_maps=per_leg --set never_mute_clips=true --set 'music.genres=["country","acoustic"]' \
  --set teaser_title_card.enabled=true --set cards.heights=official
uv run scripts/metadata.py channel edit --unset mix.ambience_db
```

Reply in the user's language (the channel's `language`), table headers and summaries too.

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
- **有沒有不能出現的名字或字？例如公司、團體名稱。** A trip with an organisation or a
  group has its name on the itinerary booklet, signs and badges, and the user may not want
  it on YouTube. Write the answers into `.edit/project.json` → `avoid_terms`
  (`[{"term": "…", "aliases": ["…"], "why": "不提公司名"}]`, or plain strings); skip
  the question when `avoid_terms` is already there. `check` then refuses any title,
  description, chapter, tag, translation or engagement text that contains one, and the
  captions, cards, thumbnails and translations are checked the same way.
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
  - **A trip of several days** can have a day-by-day block: where they went, where they
    slept and what they ate each day, from the itinerary (the user's booklet or notes)
    and what the film shows. Viewers planning the same trip save it. Write the places,
    hotels and meals people know, never the organisation that ran the trip. For example:

    ```text
    📅 五天行程（去哪・住哪・吃什麼）
    D1｜關西機場 → 伏見稻荷 → 祇園
    　🍱 午餐：烏龍麵｜晚餐：飯店自助餐
    　🏨 京都車站附近
    D2｜…
    ```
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
   - **`pinned_comment`**: what the user pins under the video, written the way they talk
     (the user's note on a first draft: "口語化一點，剪短一點"). 2–4 short lines: one
     funny or surprising thing about the trip, a time to the best moment ("👉 8:40 直接看山頂
     日出", which YouTube turns into a link), and **one** question viewers can
     answer from their own life ("你們出國有遇過突然變天嗎？"). Not a summary of the
     video and not a request to subscribe. `check` warns when it is long, has no time or
     asks more than one question.
   - **`quiz`** (optional): 2–3 questions whose answers are facts said in the film (why a place has
     its name, a temperature, a bit of history). Each has exactly 3 `options`, the right one
     in `answer`, the film time where it is said in `at` (m:ss) and the words said there
     in `keywords`. Never ask about something the film doesn't say.
   - **`poll`** (optional): 2–4 choices for the next video.
3. `uv run scripts/metadata.py engage check` checks these rules and that each answer's time
   is in the film, near a caption with its keywords. Fix the ERRORs, then show the user
   `.edit/publish/engage.md`.

Timing to tell the user:
- Pin the comment as soon as the video is public.
- **End screen** (Studio, by hand): in the last 5–20 s, one video or playlist to watch
  next plus subscribe, over a calm ending shot. Plan that shot with the director if the
  film ends on talking.
- **Info cards**: 0–1, only when a related video or playlist is worth pointing to, at the
  moment it is mentioned. Don't add cards because the slot exists.
- Post the quiz 1–2 days after release, and the answers the next day with each answer's
  time in the film, so people go back and watch.
- A Thursday or Friday evening release catches people searching for a weekend hike. This
  is a rule of thumb, not a measured fact; youtube-analytics shows when their viewers watch.
