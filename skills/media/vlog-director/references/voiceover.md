# Voiceover: narration the user records after the trip

A visual trip film often has too little talking to carry it: the vlogger spoke now and
then, mostly "好漂亮". Short narration lines between the on-camera talk say where we are,
what this is and how the day went. Offer it at gate 1 when the catalog shows long
stretches of pictures with no talking, or when the user says they talked little ("我講話
不多", "我可以補錄旁白").

## 1. The script — `.edit/plan/voiceover.md`
- **Facts only from the user and the footage:** what they said, signs and menus in the
  describe output, the itinerary (a printed booklet's photos are the best source for
  places, hotels and meals), and what the user tells you. Never add history, numbers or
  superlatives from your own knowledge — ask instead ("那谷寺是哪一年建的？手冊上有寫嗎？").
- **Short spoken sentences in the user's own words**, the way they talk on camera — not
  a guidebook or a news anchor. Read their transcript lines first and copy their phrasing.
- **One line per place or turn of the story**, 5–15 s each (about 4 CJK characters per
  second). A 20-min film needs about 15–20 lines, 2–3 min in all.
- **Never name what is in `avoid_terms`**: an organisation, how the trip was booked.
- A table: id (`VO01`…), where it goes (scene), seconds, the line. Lines the user may
  skip are marked optional.

How to record, written into the file for the user:
- **The same camera they vlogged with** (a DJI Pocket, a phone): the voice then matches
  the on-camera talk. Its picture is never shown, so point it anywhere. **Record video,
  not a voice memo**: an MP4 with picture needs no converting, while an audio-only file
  (.m4a, .wav) is left out of the catalog and the rough-cut render expects a picture.
- A quiet room, air conditioning off, about 20 cm from the mic.
- **One file per line, named by its id** (`VO01.MP4`, `VO02.MP4` …), into
  `<footage>/voiceover/`. One second of silence first. Say a line again if it went
  wrong — the last take is used.
- Talk like telling a friend about the trip. Changing the words is fine as long as the
  id stays.

## 2. Bring the recordings in
1. **video-ingest** on the footage folder (the new `voiceover/` files become media `VO01`…).
2. **video-transcribe** with the glossary filled first (places, hotel names) — it fixes
   most place names. Read each VO transcript: the user's ad-libs and changed words are
   kept (they are their voice); a retake inside a file is flagged like any other.
3. Skip video-describe for them (the picture is never used); video-scenes and
   video-quality may run, they do no harm.

## 3. In the cut
- Each line is a speech item `{"say": ["VO05:s0000", …], "cover": true, "why": "旁白 VO05：…"}`
  where the outline put it, often at the start of a place before the on-camera talk.
- **Cover the whole item with B-roll** — `cover: true` makes build close small gaps,
  stretch the last shot to the end and warn with the timecode where the picture of the
  recording would still show (cut-format.md). Lay the B-roll back to back; put the
  picture that matches a word on that word with `at_word` ("泡芙" → the cream puff shot).
- Pick B-roll of what the line says, in the order it says it: the booklet's "第一站是那谷寺"
  over the temple gate, not over the bus.
- **Levels:** a voiceover recorded close is about −18 LUFS; on-camera talk is often
  −26…−38. Before the rough cut, run `levels.py speech` and `--apply` (SKILL.md step 5)
  so the user can judge both.
- **ASR mistakes on place names** are fixed at the captions gate (video-captions), not by
  re-recording.

## 4. Tell the user
At gate 2, list which VO lines are in, where, and any line you left out and why. If a
line doesn't fit any more after their notes, say so and offer to rewrite it for a
re-record (same id, `VO05` → re-record `VO05.MP4`; the transcript is redone by
video-transcribe when the file changes).
