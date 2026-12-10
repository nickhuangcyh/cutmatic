---
name: youtube-analytics
description: >-
  Learn from a published vlog's YouTube Analytics — views, watch time, average view duration, the audience
  retention curve, traffic sources, YouTube search terms, countries, ages, devices, subscribers vs not, impressions
  and click-through — and map every steep retention drop or rewatch back to the edit (scene, clip, shot, what was
  said, cards), check the search terms against the title and tags, compare with the channel's other videos, write a
  report with concrete changes for the next video, and add lasting lessons to the channel's insights.md (which the
  metadata, thumbnail and director skills read next time). Read-only, with the user's own Google OAuth client. Use
  this whenever someone asks how a video did or how to improve: "這支片表現如何", "幫我看數據", "留存率",
  "觀眾在哪裡跳出", "為什麼觀看數這麼低", "下一支怎麼改進", "how did my video do", "retention", "analytics".
compatibility: Needs uv, a Google Cloud project with the YouTube Analytics API and YouTube Data API v3 enabled and a Desktop OAuth client of the user's own (same as youtube-publish), and a browser for the first sign-in. Maps to the edit when run in the footage folder (`.edit/timeline.json`, captions, describe).
---

# youtube-analytics

Turns Studio's numbers into "what in this edit made people leave or stay". The numbers come
from the API. The reading of them is yours: be specific and honest, and never invent a cause
the data doesn't show.

## 1. Set up and find the video

`uv run scripts/check_setup.py`. Guide the user through `references/setup.md`: their own Google
project and Desktop OAuth client, with the **YouTube Analytics API** enabled. If
youtube-publish is set up already, only that API needs enabling.
`uv run scripts/analytics.py setup` signs in with read-only scopes. It uses a separate
token from publishing.

The video: the one youtube-publish sent (`publish.json`), or the id or URL the user gives.
Run in the video's footage folder so moments map to the edit. Elsewhere you get the numbers
only.

## 2. Fetch

`uv run scripts/analytics.py fetch [VIDEO]`. The period runs from the publish day to today.

- Analytics lag about **two days**. Under 3 days old, say the numbers are early.
- A report a small channel can't get (too few views for demographics, or no search
  traffic) is listed as unavailable. That is normal.
- **Impressions and click-through rate** come from the API when it has them. If they show
  as unavailable, ask the user to read them off Studio (Analytics → Reach), then run
  `analytics.py studio --impressions N --ctr P`. Ask rather than guess.

## 3. Map and brief

`uv run scripts/analytics.py brief` maps the retention curve to the edit
(`moments.json`). It writes `brief.md` with everything:
- **the hook**: kept at 0:30, and at the end of the teaser S00
- **drops**: steps steeper than the film's usual decline, with scene, clips, the described
  shot, what was said (or "no speech") and any card
- **rises**: rewatched, or skipped to
- traffic sources, countries, devices, ages, subscribed vs not
- YouTube search terms, each marked with whether it appears in the title, tags or
  description
- the channel's other videos side by side
- the channel's earlier lessons

`references/reading.md` explains how to read each of these: what is normal for vlogs, and
what a drop at a given kind of moment usually means.

## 4. Write the report (the review point)

Write `.edit/publish/analytics/report.md` in the user's language. Keep it short and concrete:
1. **Verdict**: 2–3 lines. How it did against the channel's other videos, not against
   abstract benchmarks.
2. **Where people left**: each big drop with its timestamp, what was on screen and said,
   and a likely reason. Phrase the reason as a likely reason. Where possible give the edit
   change that would have helped, for example "1:42 S02 c014: 25 s of walking B-roll with
   no speech, lost 9 points. Cut to 8 s or put the narration over it." Also cover what
   kept them (rises, flat stretches).
3. **Discovery**: does the title or thumbnail match what people searched and where they
   came from? Compare the CTR with the channel's other videos. Search terms missing from
   the title or tags are candidates for the next title, and for this video's own
   description (youtube-metadata, then youtube-publish).
4. **Next video**: 3–5 specific changes, such as hook length, pacing in a given kind of
   scene, length, title pattern, thumbnail style, or languages if the countries suggest it
   (video-localize).

Show the user the report. **Ask which lessons to keep.** For each one they agree to, run
`analytics.py insight "…"`. It is appended to the channel's `insights.md` with the date and
the video. Write lessons as reusable rules, not one-off facts. Example: "走路 B-roll 沒旁白超過
10 秒就掉，配旁白或剪短" ("walking B-roll with no narration loses viewers after 10 seconds; add
narration or shorten it"), not "c014 太長" ("c014 is too long").

## 5. Over time

- **Fetch again later.** After 7 and 28 days the curve and the sources settle. Records are
  kept per date, so compare them.
- `analytics.py channel` saves the channel's countries, ages and sources. video-localize
  uses them for language suggestions.
- `analytics.py compare` prints a table of every video fetched in this channel folder.

vlog-director's status line 26 shows when the numbers were fetched and whether the report
is written.

## Never

- Never claim a cause the numbers don't show. Say what happened, then what probably caused
  it.
- Never write to YouTube. This skill only reads. Changes to the video go through
  youtube-metadata and youtube-publish, with the user's OK.
- Never paste tokens or the client secret anywhere. Never share the user's channel numbers
  outside this conversation and its files.
