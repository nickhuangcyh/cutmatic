---
name: youtube-publish
description: >-
  Put a finished vlog on YouTube through the YouTube Data API v3 — the approved title, description, tags, category,
  language and settings, the other-language titles and descriptions, the chosen thumbnail, the caption tracks (the
  original and each translation) and the playlist — onto a video the user uploaded in Studio, or as a new upload.
  Signs in with the user's own Google OAuth client, shows a plan with every call and its quota cost, sends only after
  the user agrees, sends again only what changed, and keeps a record of everything sent. Use this whenever someone
  wants their metadata, captions or thumbnail written onto YouTube: "上傳到 YouTube", "把標題說明寫上去",
  "幫我把字幕傳上去", "更新影片資訊", "排程發佈", "upload to YouTube", "push the metadata", "set the thumbnail".
  Not for writing the metadata (youtube-metadata), the thumbnail (video-thumbnail) or translations (video-localize).
compatibility: Needs uv, a Google Cloud project with the YouTube Data API v3 and a Desktop OAuth client of the user's own (setup is guided), and a browser for the first sign-in. Reads `.edit/publish/` (metadata, thumbnails), the captions, `.edit/localize/` and the final render.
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
- If anything changes after the plan (a metadata edit, a new thumbnail), `send` refuses.
  Run plan again and show it again.

## 4. Send

After the user agrees: `uv run scripts/publish.py send --confirmed`. It sends the steps in
order and stops at the first failure. Steps already sent are kept in the record, so fixing
the problem and running plan and send again continues from there.

- Tell the user what was sent, the link, and the Studio link.
- List what is left for them in Studio: Test & Compare with the other chosen thumbnails,
  "Includes paid promotion" if there is a sponsor, end screens and cards.
- Remind them that YouTube processes captions and thumbnails within minutes.

`references/troubleshooting.md` covers what common API errors mean:
- `forbidden` on the thumbnail: the channel is not verified for custom thumbnails
- `quotaExceeded`
- the video not found: wrong channel

## 5. Later changes

After a re-cut, new translations or a new thumbnail, run `plan attach` again. Only what
changed is in the plan (`--force` sends everything). `publish.py status` shows what was sent
and what changed since. `status --online` also asks YouTube for the video's privacy and
processing state.

vlog-director's status line 25 shows the video and anything not yet sent. youtube-analytics
finds the video through this record.

## Never

- Never send without the user's explicit OK to the plan shown in this conversation.
- Never make a video public or schedule it unless the user chose that.
- Never put tokens or the client secret in the footage or channel folder, a commit or the
  chat. They live in `~/.config/nickhuangcyh-skills/youtube/`.
