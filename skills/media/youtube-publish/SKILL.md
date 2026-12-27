---
name: youtube-publish
description: >-
  Put a finished vlog and its Shorts on YouTube through the YouTube Data API v3 — the approved title, description,
  tags, category, language and settings, the other-language titles and descriptions, the chosen thumbnail, the
  caption tracks and the playlist, onto a video the user uploaded in Studio; each Short's title,
  description, tags, languages, publish time and playlist; and the playlist's privacy. Signs in with the user's own
  OAuth client, shows a plan with every call and its quota cost, sends only after the user agrees, sends again
  only what changed, keeps a record and lists what only Studio can do. Use this whenever someone wants their
  metadata, captions, thumbnail or Shorts written onto YouTube: "上傳到 YouTube", "把標題說明寫上去",
  "幫我把字幕傳上去", "更新影片資訊", "排程發佈", "排程 Shorts", "幫我把 Shorts 的標題說明傳上去",
  "播放清單改公開", "upload to YouTube", "push the metadata", "schedule Shorts". Not for writing the metadata
  (youtube-metadata), cutting Shorts (video-shorts), the thumbnail (video-thumbnail) or translations (video-localize).
compatibility: Needs uv, a Google Cloud project with the YouTube Data API v3 and a Desktop OAuth client of the user's own (setup is guided), and a browser for the first sign-in. Reads `.edit/publish/` (metadata, thumbnails), the captions, `.edit/localize/`, the final render and `.edit/shorts/shorts.json` (video-shorts).
---

# youtube-publish

Sending things to YouTube is public-facing and hard to undo, so: **plan → the user agrees →
send.** Never send what the user hasn't seen. The default is private, and the record in
`.edit/publish/publish.json` keeps what was sent and when.

## 1. Set up (once per machine)

`uv run scripts/check_setup.py`. If there is no OAuth client, walk the user through
`references/setup.md`: they create a Google Cloud project, enable the API and make a
Desktop client. This is their own project, so nobody else's key is involved. Then
`uv run scripts/publish.py setup` opens the browser to sign in and prints the channel it
reached. **Check with the user that it is the right channel** (people often have several).

## 2. Attach or upload

**Attach is the default.** Google locks videos uploaded through an unaudited API project to
private, permanently. A personal project is unaudited. So:
1. The user uploads `.edit/render/final.mp4` in YouTube Studio as **Private**, or as a
   draft, and gives you the link or id.
2. `publish.py plan attach <link>` writes everything else onto that video.

Use `plan upload` only if the user's project has passed Google's audit, or if they accept
a video that stays private (for example, a members-only archive). Say this plainly before
using it.

## 3. Plan (the review point)

Check first that the pieces are ready, or tell the user what is missing:
- metadata **approved** (youtube-metadata `approve`)
- thumbnail **chosen** (video-thumbnail `choose`)
- captions locked, and translations applied (video-localize)

Then:

`uv run scripts/publish.py plan attach <id or URL> [--privacy unlisted|public] [--publish-at 2026-12-20T20:00:00+08:00]`

It lists each call (metadata, thumbnail, each caption track, playlist) with its quota cost
(10,000 units a day; a caption track costs 400) and blocks on anything unapproved or stale.
**Show the user the plan.** Include the privacy and the publish time in their time zone, and
whether an AI-touched thumbnail is used. Ask them to confirm. Without `--privacy` the
video's current privacy is kept.

- **Privacy:** ask, never assume. `--publish-at` schedules it: the video stays private until
  that time, then turns public.
- **A series' usual slot:** when the user says "一樣週四晚上 7 點" and the series (or channel)
  has a `release` slot, `--publish-at next` takes the next one (at least 2 h ahead); the plan
  prints it with its zone. If no slot is saved yet, give the time itself and offer to save
  the slot in `channel.json` (youtube-metadata, "Series") for the next episode.
- If anything changes after the plan (a metadata edit, a new thumbnail), `send` refuses.
  Run plan again and show it again.

## 4. Send

After the user agrees: `uv run scripts/publish.py send --confirmed`. It sends the steps in
order and stops at the first failure. Steps already sent are kept in the record, so fixing
the problem and running plan and send again continues from there.

- Tell the user what was sent, the link, and the Studio link, in their language.
- When the video belongs to a series, `send` records it in `channel.json` → the series'
  `episodes` (number, title, link, publish time): the next episode's description, end screen
  and pinned comment link to it from there.
- Go through **What only Studio can do** (below) with them.
- Remind them that YouTube processes captions and thumbnails within minutes.

`references/troubleshooting.md` covers what common API errors mean:
- `forbidden` on the thumbnail: the channel is not verified for custom thumbnails
- `quotaExceeded`
- the video not found: wrong channel

## 5. Shorts

video-shorts cuts the Shorts and writes their titles into `.edit/shorts/shorts.json`. The
API can't upload them usefully (the same private lock), so the user uploads each one in the
YouTube app or Studio, as **Private** (now, before the full video is out; only the related
video has to wait for it). Then:

1. `publish.py shorts find` looks through the channel's newest uploads and attaches each
   Short whose file is the rendered one (same size in bytes): don't ask for links. Where it finds none or several,
   ask, and use `publish.py shorts attach S1 <link>` (`youtube.com/shorts/…`, `youtu.be/…`,
   `watch?v=…` or the bare id).
2. `publish.py shorts plan [S1 S2 …]` lists per Short the title, tags, languages, category,
   schedule and playlist, and blocks on a title over 100 characters, a description over
   5000 bytes (in any language), `avoid_terms` and a publish time that is past or has no
   zone. **Show it.** Each Short's privacy is kept unless it has `publish_at` (it stays
   private until then) or the user chose `--privacy`.
3. After the user agrees: `publish.py shorts send --confirmed`. It checks each Short is on
   the signed-in channel, refuses to schedule one that is already public, sends back the
   status fields YouTube would otherwise reset, and records `sent` in each Short.
4. `publish.py status --online` reads each Short back and prints `NOT as planned` where
   YouTube shows another title, description, publish time or fewer languages. Tell the user
   the times it is really set to.

**When to publish them** — ask, then suggest: one Short a day, starting the day the full
video goes public, at 20:00 in the audience's time zone; before a long holiday, put them in
the days before it. Write the times they pick into each Short's `publish_at`, with the zone.
The plan warns about two Shorts on one day or a Short before its full video. Details:
`references/shorts.md`.

**Playlist privacy:** a playlist this skill makes is private. To change it, only when the
user asks: `publish.py playlist --privacy public` shows the plan; add `--confirmed` after
they agree.

## 6. What only Studio can do

The API has no field for these, so `send` prints a checklist. Walk the user through it:
- **The video:** an end screen in the last 5–20 s (the next video or a playlist, plus
  subscribe); 0–1 info cards, only where the video mentions a related video or playlist;
  a pinned comment; Test & Compare with the other chosen thumbnails; "Includes paid
  promotion" if there is a sponsor.
- **Each Short:** the related video → the full video (this is what turns a Short's viewers
  into the full video's); the cover frame at the Short's `cover.t`; its pinned comment.

## 7. Later changes

After a re-cut, new translations or a new thumbnail, run `plan attach` again. Only what
changed is in the plan (`--force` sends everything); the same for `shorts plan`.
`publish.py status` shows what was sent, for the video and each Short, and what changed
since. `status --online` also asks YouTube for their privacy, publish time and processing.

vlog-director's status line 25 shows the video and anything not yet sent. youtube-analytics
finds the video through this record.

## Never

- Never send without the user's explicit OK to the plan shown in this conversation.
- Never make a video, a Short or a playlist public, or schedule one, unless the user chose that.
- Never put tokens or the client secret in the footage or channel folder, a commit or the
  chat. They live in `~/.config/cutmatic/youtube/`.
