# Multi-day trip vlogs: what users asked for

Lessons from editing a 5-day trip (snow, temples, hot springs, a group tour bus) into a
23-minute film. Read with strategy-visual.md or strategy-talk.md; the user's words win.

## Before the outline
- **Camera clocks.** A camera often keeps home time on day 1 and is set to local time
  later (or the other way round), so clips of one evening land on two "days". Before
  grouping by day, check the catalog's clock against what is said ("早安", "晚上了"),
  the light in the describe output, and the itinerary. If a block of clips is off by
  whole hours, set project.json `timezone` for the trip, tell the user which clips look
  shifted, and order them by the story, not the clock.
- **The itinerary is the fact source.** A printed booklet's photos (day by day: places,
  hotels, meals) give names and order. Use them for the outline, cards and voiceover.
  It may carry the name of the organisation or agency that ran the trip: never copy that
  into anything the audience sees, and put it in project.json `avoid_terms`.
- **Privacy, at gate 1**: who may appear (the user's family, colleagues, a guide),
  whose faces to blur, and words that must never appear — see SKILL.md step 3.

## Talking is the backbone, even in a visual film
- The lines where the user explains a place, the day's plan or how something was are
  what the film is about. Don't drop them for pace — lay B-roll over them instead.
  Users notice: "我發現好像有滿多我有講話的地方…你把它剪掉了…為什麼不放進來搭配 b-roll",
  "請你注意我講話的片段, 不要把介紹的部分剪掉".
- When you leave out a talking line, list it at the gate with its reason (a repeat, a
  retake, someone else's voice). Nothing disappears silently.
- B-roll matches what is said, on the word that names it (`at_word`). But don't bury
  every talking face: when the user wants to see themselves explaining, leave the face
  on for whole sentences ("雖然有 b-roll 不錯，但好像有點太多了"). Keep the face for the
  first sentence and for reactions, cover the middle of a long explanation; a voiceover
  is always fully covered.
- A repeated line (the same self-introduction in every selfie, the same verdict on a
  hotel twice) — build warns; keep one, usually the first ("除了機場一開始外, 其他的
  大家好我是… 都剪掉").
- A guide's or a stranger's voice over the user's: pick the clean range with
  `levels.py <clip>`; never mute a whole talking clip.

## Holding shots long enough
- **Meals:** long enough to see every dish, and always the reveal — the lid coming off,
  the hot pot opened, the first steam. 5–8 s, or two shots (the whole table, then the
  reveal). "所有餐食的地方感覺可以放長一段，不然都沒拍到有哪些食物", "沒有照到最重要的
  開火鍋看裡面鍋物的畫面". Check the describe text for "掀開", "打開", "lid".
- **Landmarks** (a famous bridge, a pine tree, a temple gate): until the whole thing is
  in view, often 5 s, and to the end of the pan that reveals it ("雁行橋要長一點才能拍
  到全貌").
- Everyday moments stay short (strategy files), but food on a trip is a highlight, not
  an everyday moment.

## Cards for every stop
- In a multi-day trip, a place card for **every attraction, hotel and meal** (lunch,
  dinner) helps viewers follow the days. Users forget to ask until after the final render
  ("我忘記還要上字卡了, 每個景點以及飯店，午餐晚餐，應該要上字卡") — then everything
  is rendered again. Draft the card list in the outline ("字卡（草稿）") and confirm it
  at gate 1; render the cards (step 8) before the music and the mix.
- Names come from the itinerary and signs, written as the user would; days as "Day 2".

## Length
- Each round of notes usually adds material (longer meals, restored talk): a trip planned
  at 18 min may end at 23. Report the new total every round next to the target, and let
  the user decide whether that is fine or what to tighten. Don't cut their requests to
  stay on target without asking.

## The ending
- The last 15–20 s are YouTube's end screen (subscribe button, next video): keep them
  calm and uncluttered — a wide view, a slow walk away, an outro shot with no talking and
  no cards, the faces not in the corners where the end-screen elements go.
- Fit the last music block so the track ends on its own ending at the last frame
  (music-library `place` does it), ideally 15–20 s of the track's outro under the
  end-screen shot. When the user asks for "片尾配樂 / 片尾畫面", that is this.
