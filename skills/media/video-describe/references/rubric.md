# How to describe a shot

Each cell of the batch image is one shot: three frames taken at 15 %, 50 % and 85 % of
it, left to right, under a yellow label `#NN  <clip>:sNNN  <length>`. Compare the three
frames to see motion (pan, walking, someone turning to camera). The task table gives
each shot's length, time of day, quality score and any speech heard during it — use
the speech: a selfie shot where the person explains the route is a `talking` shot even
if the frames look like scenery behind a face.

## Fields

| field | what to write |
|---|---|
| `shot` | the full shot id from the table (`DJI_0655:s003`), copied exactly |
| `summary` | one sentence a film editor would use to find this shot again: what is seen and what happens. Concrete nouns, no adjectives that add nothing ("beautiful"). ≤ 40 Chinese characters or 25 English words |
| `subject` | the main thing in frame: "hiker (the vlogger)", "trail sign", "sea of clouds", "bus" |
| `location` | where, as specific as the picture, signs and speech allow: "二子坪步道 entrance", "summit marker 大屯山", "bus stop". Read signs. Leave out rather than guess |
| `action` | what moves: "walks toward camera", "pans left across ridge", "static", "talks to camera" |
| `mood` | one or two words: "calm", "tiring", "triumphant", "foggy", "busy" |
| `shot_type` | one of the values below |
| `highlight` | 0–1, see the scale below |
| `tags` | 3–8 lower-case English nouns for search: `trail`, `sign`, `stairs`, `summit`, `fog`, `forest`, `selfie`, `food`, `bus`, `map`, `sunset`, `crowd`, `animal`, `flower`, `water` |

## shot_type

- `establishing` — opens a place: wide view that tells where we are (trailhead, valley, town)
- `wide` — wide but not opening a scene (long view while walking)
- `medium` — a person or object from about the waist up / at mid distance
- `closeup` — a face or a single object fills the frame
- `detail` — texture or small thing: moss, a step, a hand on a rope, a sign's text
- `pov` — camera looks where the vlogger walks (feet/path ahead, gimbal forward)
- `selfie` — camera faces the vlogger, not talking (or speech not about anything)
- `talking` — the vlogger speaks to camera with content (check the speech column)
- `other` — none of the above (screen recording, black, lens cap)

## highlight scale

Score the footage as material, not the moment's importance. Use the whole range: in a
typical day most shots are 0.2–0.5 and only a few deserve ≥ 0.8.

| score | means | examples |
|---|---|---|
| 0.0–0.1 | unusable | lens covered, pointing at the ground by accident, black |
| 0.2–0.3 | filler | repetitive trail walking, nothing new in frame |
| 0.4–0.5 | usable B-roll | clear view of the trail, a sign, a nice but ordinary view |
| 0.6–0.7 | good | strong composition, a clear moment (arriving, a view opening up), an informative talking shot |
| 0.8–0.9 | standout | the view the trip is about, a funny or emotional moment, a perfect establishing shot |
| 1.0 | must use | the single shot the video can't do without (summit reveal, the key reaction) |

Lower the score for problems you can see that the quality score missed (horizon badly
tilted, a finger over the lens, strong backlight hiding the subject). Do not lower it for
mild softness — video-quality already rated sharpness and shake.

## Rules

- Describe only what the frames and speech show. If the place can't be read, leave
  `location` out; never invent a place name from the project brief alone.
- Write `summary`, `subject`, `location`, `action` and `mood` in the language the task
  asks for; keep `tags` in English. Place names keep their local spelling (二子坪).
- One entry per shot in the table, none skipped. A shot that looks identical to the
  previous one still gets an entry (give it the same or a slightly lower score).
