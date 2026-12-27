# Directing a promo Short

A Short that promotes a vlog has one job: make someone who never heard of the channel want
the full video. It is not a summary. It is one moment with a payoff and an open end.

## Choose the hooks

Read the material (`shorts.py plan`), the outline (`.edit/plan/outline.md`) and the
video's digest if youtube-metadata wrote one. Look for moments with a change in them:

| hook | shape | example end text |
|---|---|---|
| **the twist** | expectation → surprise | 去日本賞楓 → 竟然變賞雪 · 「完整版 ↓」 |
| **the hardship** | problem → how long / how bad → a hint of relief | 大雪封路，坐車 7 小時 · 「隔天看到什麼？完整版 ↓」 |
| **the funny moment** | setup → the slip / the reaction → the payoff | 展望台第一步就滑倒 · 「上面的景色完整版 ↓」 |
| **the payoff view** | the struggle in seconds → the view | 一小時登頂 · 「怎麼走？完整版 ↓」 |

- One hook per Short. Two hooks compete and neither lands.
- 2–4 Shorts from a 15–25 minute vlog, each from a different part of the film, so they
  don't spoil each other and each one sends people to a different chapter.
- Prefer moments with someone talking (captions carry the story on mute) or an obvious
  visual change (snow, a view, a fall).

## Ask the user

Before you finalise, in one message:
- your 2–4 hooks, each with a title and the moments it uses (film times), so they can agree
- **which moments they love** — they know their best shots; they will add some ("我在雪地
  裡那段 14:48 ~ 14:57，還有雪的慢動作 14:57 ~ 15:14"). Use them.
- anything that must not be shown or said (avoid_terms are already enforced)

Then show the full plan (`check`'s table) and wait for their OK before rendering.

## Order and pacing

- **The first 1–2 seconds show the payoff picture** (the snow on red leaves, the view, the
  slip), not a build-up. People decide in a second whether to keep watching.
- Then tell the story fast: one sentence or one picture per segment, 1.5–4 s each. Cut
  pauses and "um"s by choosing segment edges on word gaps.
- Day labels (第 1 天 …) when the Short jumps through time; ≤ 3 s each. A label with a time in it
  (「4 小時前」) comes from the `filmed` times `plan` prints per scene, not from the film's order.
- End on a **question or a promise that points to the full video**: 「隔天看到什麼？完整
  版 ↓」. The end text covers the last 2.8 s; keep a calm shot there.
- **≤ 60 s recommended** (30–50 s is typical); YouTube's limit is 3 minutes. State the
  length from `check`, and after rendering the real one.

## Segment edges

- Never start or end inside a transition (⨯ in `plan`): those frames blend two shots, and
  the first frame of the Short was a wrong one when it happened.
- End a segment **on the shot's cut or at the end of the word**, never a few frames past a
  cut: 0.25 s of the next shot reads as a flash. `check` warns about a cut within 0.3 s.
- Stay clear of place cards (▭): they sit lower left in the film and are cropped by the box.
- A segment shorter than 0.5 s reads as a flash; join it to its neighbour or drop it.
- Contiguous segments (one ends where the next starts) play as one piece of the film: use
  them to change the box or `cx` mid-shot (a person, then the wide view).
- Notes come back in Short time. `shorts.py where S1 0:12` maps to the segment and film time.

## Framing

- Whole-width boxes, never full-bleed by default: a 9:16 crop of 16:9 footage makes a face
  fill the screen and loses the action. The user's own words: 「我希望人物臉不要佔太大，重要的
  畫面或景不要放太大或看不到」.
- **4:3** for people, selfies and talking: the face stays a natural size, and `cx` follows
  someone moving across the frame (keyframes where they move).
- **16:9** for wide views, landscapes and **action** — a slip, a jump, a cable car: the whole
  action must be in the picture, or nobody can see what happened.
- `full` only for a subject that fills the frame on its own (a close-up of food); never for
  faces or action.
- A better angle exists in the raw footage (a close-up the film didn't use)? `vsrc` uses its
  picture with the film's sound.

## Text

- **Title**: 2 lines, ≤ 6 Chinese characters each at the default size; the hook in plain
  words, one accent word (`{賞雪}`, `{7 小時}`, `{滑倒}`). It stays for the whole Short.
- Captions come from the film (already proofread). Override a line with `caps` when the
  segment cuts it in half or when a shorter wording reads better on a phone.
- **Safe area**: Shorts covers the bottom ~25 % (title, channel, description) and the right
  edge (like, comment, share). The layout keeps captions above y 1440 and text centred;
  don't add text near the bottom or the right edge.
- No emoji in burned-in text: the subtitle renderer can't draw colour emoji (`check`
  refuses characters the font lacks). Emoji belong in the title and description.
