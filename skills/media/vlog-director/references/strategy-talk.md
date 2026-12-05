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
- **Cover long talking shots with B-roll** — after 6–8 s of a static selfie, lay 2–4 s
  of what they talk about (`broll` on the speech item). Talking about the sign → show
  the sign. Talking about the trail being wet → show the wet steps. Search the catalog
  descriptions for the subject.
- **Breathers between stops:** 2–4 picture items (highlight ≥ 0.5, steady, varied shot
  types: establishing → medium → detail) with ambience, to mark the move to a new place.
  A transition (`xfade`) fits the start of a new day or big place change; elsewhere cut.
- **Show what the line points at.** When a sentence points at something ("大家有看到嗎",
  "就是這個", "看到公路了") and the shot's description says the camera pans or turns
  to it, add `hold` (2–4 s) so the cut doesn't fall before the payoff.
- **Arrival moments** (summit marker, a view opening up) deserve a beat of their own
  before the talking resumes.
- Avoid two near-identical shots back to back; avoid repeating a shot (the teaser is
  the exception).

## Pacing
- Speech items: as long as the thought; a single sentence can be its own item.
- Picture breathers: 2–4 s per shot, a stop's breather ≤ 15 s.
- Open with a ~10 s teaser of the best moments (see cut-format.md, "Teaser"), then the
  first scene, ≤ 1 min. Teaser bites: short reactions and one-liners, not explanations.
- A 10–15 min episode is typically 60–70% talking, the rest pictures.
