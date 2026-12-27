# After rendering: metadata, schedule, hand-over

A Short earns its keep by sending viewers to the full video. That link is YouTube's
**related video** on the Short, plus the description, the pinned comment and the timing.

## Metadata per Short (`meta` in shorts.json)

Read the long video's `.edit/publish/metadata.json` (title, hashtags, localizations) and
the channel's profile (`youtube-metadata`: `metadata.py channel show`), so the Shorts speak
like the channel.

- **Don't answer the question** in the title, the description or the pinned comment, in any
  language ("真相是長輩編的"): a viewer who knows the answer has no reason to watch, here or
  the full video.
- **title** (≤ 100 characters; aim for ~40 so it isn't cut on a phone): the hook in words,
  a little more than the burned-in title, with the place people search for. One or two
  emoji are fine here (not in the picture). 「去日本賞楓，竟然變賞雪？！楓紅配白雪的白川鄉 🍁❄️」
- **description**: one or two sentences of the story, then the pointer:
  「完整版 👇 點下方「相關影片」」, then **2–3 hashtags**, most specific first
  (#白川鄉 #日本賞楓 #北陸旅遊). Only 3 show above the title.
- **tags**: a few of the long video's, the place names first.
- **localizations**: when the long video has other-language titles and descriptions
  (video-localize), give each Short the same languages — translate the title and the
  description, keep the hashtags meaningful in that language. Use the film's names for places
  (`.edit/localize/glossary.json`); `check` warns when one differs.
- **pinned_comment**: a short question that invites a reply 「楓葉跟雪景，你比較想看哪一個？」.

`check` refuses avoid_terms and a title over 100 characters, and warns about more than 3
hashtags.

## Schedule (`publish_at`)

Ask the user when the full video goes public. Then propose:
- **one Short a day**, starting the day the full video goes public (or the day after), so
  every Short's related-video link already works;
- **evening local time** (19:00–21:00 is a common rule of thumb, not a measurement: their
  own analytics can show when their viewers watch — youtube-analytics);
- skip days people stop watching (the evening before a long holiday, New Year's Eve) and
  move on to the next day;
- the strongest hook first.

Write `publish_at` as ISO 8601 **with the time zone**: `2027-01-10T20:00:00+08:00`. `check`
refuses a time without a zone (youtube-publish would refuse it too).

## What the user does by hand (the API can't)

`shorts.py sheet` writes `upload.md` with everything to paste. Tell the user, per Short:
1. Upload `S1.mp4` in the YouTube app (where the cover frame is picked) or Studio, as
   **private**. This skill never uploads.
2. **Related video**: choose the full video (Studio → the Short → Related video, or in the
   app when uploading). Best after the full video is public.
3. **Cover**: in the app, pick the frame at `cover.t` (`covers/S1-cover.jpg` shows which).
4. After it goes live: **pin the comment**.
Then give `shorts.py full <full video link>` the long video's link if it isn't recorded.

## Pushing metadata and schedule: youtube-publish

Never call the YouTube API from this skill. When the Shorts are uploaded, tell the user to
run youtube-publish:

```bash
uv run scripts/publish.py shorts attach S1 https://youtube.com/shorts/…   # each Short's link
uv run scripts/publish.py shorts plan                                     # shows every call
uv run scripts/publish.py shorts send --confirmed                         # after they agree
```

It writes the title, description, tags, languages, playlist and `publish_at`, and records
what it sent in `sent`.

## Cross-posting

- **Instagram Reels**: `shorts.py render S1 --variant ig` → `S1-ig.mp4` (end text points to
  the profile link). Post the original file, never a download from YouTube. Caption: the
  story, then 「🎬 完整版在 YouTube，連結在我的主頁」 and 3–5 hashtags. Before posting, set the
  profile link to the full video. Cover: the same frame or `covers/S1-cover.jpg`.
- **Threads**: a post telling the story in the user's own words, the Short as a native
  video, and the full video's link **in the first reply**, so the post itself stays about
  the story. If the **threads-post-coach** skill is installed, use it to write
  the post; otherwise keep it personal and specific, ending with a question.
- Same day or the day after the YouTube Short, not all platforms at the same minute.
