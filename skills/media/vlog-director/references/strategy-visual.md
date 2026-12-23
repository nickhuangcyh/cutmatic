# Visual-driven strategy

For a multi-day trip also read `travel.md` (meals, landmarks, cards for every stop, the
talking that explains a place, the ending); with narration recorded afterwards,
`voiceover.md`.

For episodes carried by places and atmosphere (speech < ~40% of usable footage, or the
user wants a cinematic travel film): the sequence of images is the spine; talking is
punctuation. Music comes later (Phase 2) — cut with a steady rhythm in mind now.

## Building the sequence
1. Keep chronological order by group (day → place). Each place becomes a scene with a
   short arc: establishing (where) → details (what it is like) → the vlogger in it →
   the standout shot.
2. Pick by highlight first, then variety of shot type and subject. Prefer steady shots;
   use video-quality's best range (build.py does by default).
3. Shot lengths 2–4 s (establishing up to 5 s, details 1.5–2.5 s). Pans, tilts and walks
   need their movement to finish — give them 3–5 s and cut when the camera comes to rest
   (the view opened, the path in sight), not in the middle of the move.
4. Speech: the lines that carry meaning or emotion (an arrival, a reaction, an
   explanation of a place) as speech items. A line that explains a place stays even when
   the scene runs long — lay matching B-roll over it rather than drop it, and say at the
   gate which lines you left out.
5. Small everyday moments (a snack, a drink): the start and the finished moment only.

## Teaser
Open with ~10 s of the strongest images (and one or two short reactions with `max_len`),
cut fast — 1–2 s each — before the first establishing shot. See cut-format.md, "Teaser".
A reaction must end on a complete phrase (read build's `max_len` warning) and be free of
coughs and bumps. After the goodbye at the end, keep 0.5–1 s more (`hold`).

## Rhythm and transitions
- Cut on movement or at the end of a gesture; vary lengths so it doesn't feel mechanical.
- Use `xfade` for time passing (day → evening, place → place); cuts within a place.
- Speed 2× works for repetitive walking (mute it).
- A scene of 30–60 s per place keeps a 10-minute film moving; long trips make scenes
  shorter, not the film endless.

## Sound
Picture items keep natural sound at -6 dB (`ambience`) so the rough cut isn't silent;
music and the final mix replace most of it after the captions gate.
