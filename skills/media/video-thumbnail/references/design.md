# What makes a vlog thumbnail work

## Read at 168 px

Most impressions are small: the home grid on a phone, the sidebar next to another video.
`preview.jpg` shows those sizes. If you can't read the text or tell what the picture is in
the sidebar column, it doesn't work.

- **One subject.** A face, a summit sign, a dramatic view. Busy wide shots turn to noise.
- **Contrast.** A bright subject against a darker field, or the reverse. `enhance` adds a
  little pop. Don't push colours until they look fake.
- **2–6 words**, in Chinese ≤ 8 characters, set as big as they fit. The checks warn when
  the text is under ~11 px tall in the sidebar.
- **One accent word** in `[brackets]`, the word that carries the promise (登頂, 1 小時, 放棄).

## Pair with the title, don't repeat it

| Title | Thumbnail text |
|---|---|
| 七星山小油坑登山｜一小時攻頂台北最高峰 | 一小時[登頂] |
| 我低估了台北最高峰… | 1120m + a tired face |
| 第一次夜爬七星山 | 只差[3分鐘] (the sunrise moment) |

The title brings the keywords for search, and the thumbnail brings the feeling or the
payoff. Together they make one sentence.

## Faces

A clear face with a real emotion (surprise, exhaustion, joy) draws the eye better than
scenery for most vlogs, but only if the video has that moment. Look for frames where the
eyes are open and visible and the face is large. `cutout` with `outline` makes the person
stand in front of the text.

## Layout

- Put text on the calm side of the picture, away from the face. `auto` picks the side with
  less detail. Never cover a face or a hand making a gesture: they are the picture.
- Keep the bottom-right corner free, because YouTube draws the length there. The checks
  warn when text reaches it.
- Avoid the very edges: some surfaces crop a little.

## Other languages

- **Gestures differ by culture.** Thumb and index finger out is 7 in Taiwan, but "L" or 2
  in many other places. The localized text must carry the meaning: the English version of
  a "7" gesture said "WHY 7 STARS?", not just "Mt. Qixing".
- **Each language has its own font.** `render --lang` picks a heavy font for the language:
  Japanese uses Hiragino Sans W9 or W8 on macOS, Korean uses Apple SD Gothic Neo Heavy,
  and both fall back to Noto Sans CJK (or JP / KR). Never draw Japanese with a Chinese font:
  the kanji shapes differ. `EDITKIT_THUMB_FONT` overrides the choice.

## Honest

- The frame and the words must be in the video. A thumbnail that promises something the
  video doesn't deliver loses viewers in the first seconds, and YouTube learns that.
- AI-touched frames may improve light, sky and clarity of the same scene. They must not
  add or remove people, objects or landmarks. Tell the user which variants use AI.

## Test & Compare

Make 2–3 really different ideas (the payoff vs the reaction vs the view), not three colours
of one idea. YouTube Studio shows each to part of the audience and keeps the one watched
longest. youtube-analytics later reports how the video's click-through compares.
