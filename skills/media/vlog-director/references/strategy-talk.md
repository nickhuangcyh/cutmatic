# Talk-driven strategy

For episodes carried by what the vlogger says (speech > ~40% of usable footage, or the
user wants the explanations): the spoken track is the spine; pictures serve it.

## Building the spine
1. Go through the catalog group by group and pick the sentences that move the story:
   setting the challenge, explaining a place, reacting to something, deciding, summing up.
   Skip sentences that repeat an earlier point, small talk, and logistics nobody needs.
2. **Retakes:** a sentence flagged `[retake: later take is s0007]` is an earlier attempt.
   Use the later take unless the earlier one is clearly better delivered (then say so in
   `why`). Never use both.
3. **Fillers and pauses** are removed by build.py (`drop_fillers`, `tighten`); you only
   choose sentences. Flagged `[unclear]` sentences were hard to hear — prefer another
   take, or keep them only if they matter.
4. Keep the speaker's own order within a stop unless reordering makes a clearer story;
   across stops keep chronological order (a hike is a journey).

## Pictures
- **Lay B-roll over talking as much as the footage allows** — viewers want to see the
  place, not only the face. After 6–8 s of a static selfie, lay 2–4 s of what they talk
  about (`broll` on the speech item), and keep doing it through long explanations.
  Match the words: talking about the sign → show the sign; the trail being wet → the wet
  steps. Search the catalog descriptions for the subject. With nothing that matches, a
  shot from the same stretch of trail beats a long selfie.
- **Breathers between stops:** 2–4 picture items (highlight ≥ 0.5, steady, varied shot
  types: establishing → medium → detail) with ambience, to mark the move to a new place.
  A transition (`xfade`) fits the start of a new day or big place change; elsewhere cut.
- **Show what the line points at.** When a sentence points at something ("大家有看到嗎",
  "就是這個", "看到公路了") and the shot's description says the camera pans or turns
  to it, add `hold` (2–4 s) so the cut doesn't fall before the payoff.
- **Let a camera move finish.** A tilt up, a pan, the path coming into view: hold the
  shot until the move comes to rest (longer `len`, or `out` after it), never cut in the
  middle of it.
- **Small everyday moments** (eating a salt candy, drinking, tying a shoe): keep the
  start and the finished moment (the candy goes in, the smile after), not the chewing
  or sucking in between — two short pieces, or one with a jump cut.
- **Arrival moments** (summit marker, a view opening up) deserve a beat of their own
  before the talking resumes.
- **A stranger's voice next to the mic** (someone filming the vlogger at a summit):
  don't mute the clip; use the part where they are silent (revisions.md, "Voices and
  levels").
- Avoid two near-identical shots back to back; avoid repeating a shot (the teaser is
  the exception).

## Pacing
- Speech items: as long as the thought; a single sentence can be its own item.
- Picture breathers: 2–4 s per shot, a stop's breather ≤ 15 s.
- Open with a ~10 s teaser of the best moments (see cut-format.md, "Teaser"), then the
  first scene, ≤ 1 min. Teaser bites: short reactions and one-liners, not explanations.
- **Teaser bites end on a complete phrase.** Read build.py's `max_len` warning: if it
  ends mid-phrase ("好大的牛糞，還有人…"), pick another line that finishes within the
  limit. Avoid bites and shots with a cough, a bump or wind noise in them.
- **The ending:** after the goodbye ("下次見") keep 0.5–1 s more (`hold`): a wave or a
  hand over the lens is a natural last frame.
- A 10–15 min episode is typically 60–70% talking, the rest pictures.
