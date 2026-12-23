# Shorts: sending, scheduling, and what is left for Studio

## What is read and written

`.edit/shorts/shorts.json` belongs to video-shorts. youtube-publish reads:

| Field | Used for |
|---|---|
| `defaults.category`, `defaults.language` | `categoryId`, `defaultLanguage` and `defaultAudioLanguage` (the full video's metadata fills a missing one) |
| `defaults.playlist` | the playlist each Short is added to (the same id as the full video's when the title matches) |
| `full_video` | the related-video line of the checklist (else the video in publish.json) |
| `shorts[].meta` | title, description, tags, `localizations` (other-language title and description) |
| `shorts[].youtube_id` | written by `shorts attach` |
| `shorts[].publish_at` | the schedule; ISO date-time **with** a zone, e.g. `2026-12-24T20:00:00+08:00` |
| `shorts[].cover.t`, `pinned_comment` | the checklist |

It writes back each Short's `sent`: `video_id`, `meta` (a digest of the snippet and
languages), `privacy` / `publish_at` when the schedule was set, `playlist`, `at`, and a
`history` of every call with its outcome. A Short whose `youtube_id` changes is sent in full
again. `defaults.privacy` is not acted on: privacy changes only with `--privacy`, after the
user chose it.

A field missing from `meta` (no description, no tags) keeps what YouTube has.

## Why the status is sent back

`videos.update` with the `status` part resets every status field it is not given. The send
reads the Short first and sends back `privacyStatus`, `publishAt`, `embeddable`, `license`,
`publicStatsViewable`, `selfDeclaredMadeForKids` and `containsSyntheticMedia` as they are,
changing only the privacy or schedule the plan shows.

## Scheduling

- YouTube schedules only a **private** video: `privacyStatus: private` plus `publishAt` (sent
  in UTC; the plan shows both the user's time and UTC). At that time it turns public.
- An already-public video can't be scheduled. `send` refuses it rather than making it
  private.
- A time in the past is refused at plan and again at send (the plan may have been shown
  hours before). A `publish_at` that was sent and has since passed is simply done.
- `--privacy private` without `publish_at` cancels a schedule.

### What to suggest

Ask when the user wants them out; then suggest:
- **One Short a day**, the first on the day the full video goes public, so each gets its own
  day in the Shorts feed and keeps pointing people to the full video for a few days.
- **20:00 in the audience's time zone** (for a Taiwanese audience, 20:00 +08:00): after
  work and dinner, when phones come out.
- **Before a long holiday, put them in the days before it.** People watch travel videos
  while planning; once they are away, fewer watch.
- No Short before its full video: its related-video link would lead to a private video.

Example for a full video public on Monday 20:00 +08:00: S1 Monday 20:00, S2 Tuesday 20:00,
S3 Wednesday 20:00 (`publish_at` `…T20:00:00+08:00` in each Short).

## Playlists

A playlist made by this skill is private; its id is kept in publish.json `playlists` and
reused (searching by title right after making one can miss it and make a twin). Adding a
video to a playlist made seconds before can answer `404 playlistNotFound`; the send waits
2, 4, 8 and 16 s and tries again. A remembered playlist that stays missing was deleted: it
is forgotten, and the next send finds or makes one.

`publish.py playlist --privacy public|unlisted|private [--title …]` changes its privacy;
`playlists.update` must be given the title (and the description, or it is cleared), so the
current ones are sent back. A public playlist shows only the videos in it that are public.

## What only Studio or the app can do

The Data API has no field for these. After a send, go through them with the user:

**Each Short**
- **Related video** → the full video. Studio → Content → Shorts → the Short → Related
  video, or in the YouTube app while editing it. This is the link under the Short that
  sends viewers to the full video, the reason the Shorts exist.
- **Cover**: the frame at the Short's `cover.t` (choose it in the app, where it offers a
  thumbnail frame).
- **Pinned comment**: post `pinned_comment` from the channel, then pin it.

**The full video**
- **End screen** in the last 5–20 s: the next video or a playlist, plus subscribe. It
  needs the video to be at least 25 s long and the end screen space free of text.
- **Info cards**: none, or one, only at a moment the video mentions a related video or
  playlist. Cards that interrupt for no reason cost viewers.
- **Pinned comment**, Test & Compare for the other chosen thumbnails, "Includes paid
  promotion" if there is a sponsor.
