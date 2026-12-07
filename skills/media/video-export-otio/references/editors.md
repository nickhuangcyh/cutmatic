# Opening the export in each editor

All three files link the media by absolute path. If the footage folder was moved or the
drive is mounted elsewhere, the clips show as offline: relink to the folder (Resolve:
right-click › Relink Selected Clips; Final Cut: File › Relink Files; Premiere: Link Media)
and the rest follows, because every clip is placed by frame and timecode.

## DaVinci Resolve (`.otio`; `.fcpxml` and `.xml` also work)

1. Create or open a project; set Project Settings › Master Settings › Timeline frame rate to
   the export's rate (29.97 for DJI footage) **before** importing — Resolve cannot change a
   project's rate once media is in it.
2. File › Import › Timeline…, pick the `.otio`. Leave "Automatically import source clips into
   media pool" on.
3. The Mix track plays; the Voice / Ambience / Music tracks are disabled (click the track's
   enable button to hear them; mute A1 while remixing).
4. Cards: if a card shows a black box, select the card clips in the media pool › Clip
   Attributes › Alpha mode: Premultiplied.
5. Captions: File › Import › Subtitle…, then drag the subtitle clip to the timeline start.

If the `.otio` import refuses (older Resolve), import the `.fcpxml` the same way.

## Final Cut Pro (`.fcpxml`)

1. File › Import › XML…, pick the `.fcpxml`. It creates an event with the project.
2. The project's format comes from the file (resolution, rate, Rec. 709).
3. The disabled clips (muted stems) are greyed out; select and press V to enable.
4. Captions: File › Import › Captions…, pick the `.srt`.

## Premiere Pro (`.xml`)

1. File › Import…, pick the `.xml`. It creates a bin with the sequence.
2. Audio tracks 2+ are disabled (track output toggle off); A1 is the mix.
3. Captions: File › Import the `.srt`, drag it onto the sequence at 00:00:00:00.

## If something is off

- A clip shifted by a whole number of frames, or a card not where the preview has it:
  report it with the clip id (the clip names are the timeline's ids, c001 …) — it is a
  bug in the export.
- "Media offline" everywhere: relink (above).
