---
name: video-motion-graphics
description: Animated on-screen cards for a vlog — a place card in the lower left when the video arrives somewhere (the place name with one line of detail such as "海拔 1092 m · 第 3.5 km", numbers filled from the hike's GPX), rendered with a transparent background at the video's own size and frame rate and laid on the locked edit, so the preview and final show them; also full-frame title cards (a big question on a dark card after the teaser) and the user's own photo as a shot (a hiking-app stats screenshot over a blurred copy of itself, slowly pushing in), cut in like footage. Use this whenever the user wants text cards or a still photo in the video — "加地點卡", "標一下這是哪裡", "山頂打上海拔", "地名字卡", "lower third", "location title", "做一張問句字卡", "title card", "把這張截圖放在最後面", "加這張照片", or as the cards step of gate 4 in the vlog pipeline. Not for captions / subtitles (video-captions), not for animated route maps (video-route-map), not for cutting the edit (vlog-director).
compatibility: Needs uv, ffmpeg and Node.js ≥ 22.19 (npx fetches the pinned HyperFrames CLI, Apache-2.0, which renders HTML in headless Chrome); photo assets need only ffmpeg and Pillow. Noto Sans TC (OFL) recommended. Reads `.edit/timeline.json` (captions locked), `.edit/plan/graphics.json`, and a GPX if the cards show numbers.
---

# video-motion-graphics

Draws cards over the picture. It never moves a cut: the director proposes the cards,
the user approves them, this skill renders them and puts them on the timeline, and
video-render draws them into the preview and final.

Three templates:

- **place card** (`assets/templates/place`), over the picture: a translucent dark box
  (the user's choice — it stays readable over bright, busy footage) rises in with a green
  bar, the place name and one line of detail, and fades out after 4 s. It sits in the
  lower left, clear of YouTube's captions in the middle. (A CSS backdrop blur is lost in
  an alpha video, so the box is a plain 55% dark fill.)
- **title card** (`assets/templates/title`), a picture of its own: one line of large
  white text (a question after the teaser, "能順利登上台北第一高峰嗎？", or a chapter
  title) centred on an opaque #222222 card, 3 s, fading in and out. See "Title cards".
- **photo** (`assets/templates/photo`), a picture of its own: the user's still fitted in
  the frame over a blurred, darkened copy of itself, fading in and pushing in slowly,
  7 s. See "Photo shots".

## Steps

1. First run on a machine: `uv run scripts/check_setup.py --render` (renders a 2-second
   test card; the first run downloads the HyperFrames CLI).
2. **Propose the cards** (the director, after the captions are locked — see "Choosing
   cards" below): write `.edit/plan/graphics.json`.
3. In the footage folder: `uv run scripts/graphics.py check`. It prints each card as it
   will read, at its output time, with the numbers filled and where they came from.
   Fix every ERROR in graphics.json and check again. A card or title card with a word from
   `.edit/project.json` → `avoid_terms` (an organisation's name) is an ERROR; `asset`
   refuses such text too.
4. **Show the user the list** (gate 4, before anything is rendered): time, scene, the
   exact text, and where each number came from. Say plainly when a number is uncertain
   (a drawn GPX track makes distances approximate; a waypoint far from the track). The
   user corrects text or numbers, adds or drops cards; edit graphics.json and check again.
   `check` also prints a `hint:` when the vlogger names the place with an arrival word
   ("我人現在已經抵達了擎天崗") in the card's scene and the card is not on that line.
   And it looks at the rough cut: a place card that would **cover a face** (the lower left is
   where a selfie has its chin) is a warning with the first later start that is clear. Move the
   card there, or onto the shot of the place itself.
5. When they agree: `uv run scripts/graphics.py render`. It refuses until the captions
   are locked. A card that didn't change is not rendered again (~10 s per 4K card).
6. Next: video-render `--preview`. The user judges the cards in the preview.

## graphics.json

```json
{
  "version": 1,
  "gpx": "~/Downloads/trail.gpx",
  "cards": [
    {"id": "P1", "template": "place", "scene": "S02", "at": 1.5,
     "title": "二子坪", "subtitle": "海拔 {ele} m",
     "why": "first shot of the trailhead sign"},
    {"id": "P2", "scene": "S05", "at": 2.0, "duration": 4.5,
     "title": "大屯山西峰", "subtitle": "海拔 {ele} m · 第 {km} km", "waypoint": "大屯山西峰"}
  ]
}
```

- `at` is seconds after the scene starts (so a card stays with its scene); `duration`
  defaults to the template's 4 s (2.5–8 reads well).
- `subtitle` may hold `{ele}` (height above sea level, whole metres), `{km}` (distance
  along the track, one decimal) and `{total_km}` (the whole route, e.g. "終點 · 全程
  {total_km} km"). Text without braces is shown as written. A number the user gives goes
  straight into the text.
- `gpx` is optional: by default the GPX of video-route-map's plan is used.

### Where the numbers come from

1. **A GPX waypoint** named like the card's `title` (or the name in `waypoint`): its
   stated height (`<ele>`, usually the official summit height) and the distance to the
   nearest track point. Best for summits, trailheads, huts.
2. Otherwise **the GPX track at the moment the shot was filmed** (the clip's creation
   time + the position in the clip), when the track was recorded during the walk.
3. Neither: `check` says so and lists the GPX's waypoints. Name one, ask the user for the
   number, or drop the field. Never guess a height or distance — these go on screen.

When video-route-map has a plan for the same GPX (`.edit/assets/route/plan.json`, same
`gpx_sha`), `{km}` and `{total_km}` are on the map's scale: the map measures a smoothed
track, which is shorter than the raw GPS points (13.3 km vs 13.8 km), and viewers see
both. A waypoint the map labels gets the map's number; anything else is scaled between
the map's waypoints. `check` then says "km as on the route map".

## Choosing cards (for the director)

Two kinds of film, two densities. In both: none in the teaser (S00), and the names come
from the itinerary, a sign in the shot or what is said, never made up.

**A hike or a day out:**

- One card when the video **arrives at a named place** that matters to the story: a
  summit, the trailhead, a hut or a viewpoint. Not for every scene: 3–8 cards in a 10-min
  vlog.
- Put it on the line where the vlogger **says they arrived** ("我人現在已經抵達了擎天崗",
  "we're at the summit") — that usually beats the first shot of the sign. With no such
  line, use the first shot that shows the place (the sign, the summit marker, the view),
  1–2 s after that cut, not in the first half second of a scene.
- Summits: ask the user for the official height (or read it off the summit marker) and
  write the number as text ("海拔 1108 m"). GPS heights are often off by 5–10 m.
- Keep a card within its scene and away from other text on screen (a route-map clip
  already shows names).
- Title ≤ 10 characters — the name people know (二子坪, not 陽明山國家公園二子坪遊憩區);
  subtitle one short line (≤ 20 characters).
- Each card's `why` says what shot it sits on; it helps the user agree quickly.

**A trip of several days** (travel vlog, food, hotels):

- A card for **every attraction, hotel and meal** the film shows. Viewers of a travel
  vlog use the cards to plan their own trip, so 20–30 cards in a 20-min, five-day film
  is right, not too many.
- `title`: the name people know and would search, ≤ 10 characters (金閣寺, 伏見稻荷,
  not the full official name). `subtitle`: what places it in the trip — "第 1 天 · 午餐",
  the hotel's area ("嵐山溫泉"), or one fact ("千本鳥居").
- Names come from the itinerary booklet (ask the user for it, or a photo of it), a sign
  in the shot, or what is said. A meal whose restaurant nobody names is "第 2 天 · 晚餐"
  with the dish as the title, not an invented restaurant. Never an organisation's name
  (`avoid_terms`; `check` refuses it).
- **Propose the list at the outline stage (gate 1), not at gate 4.** On a real five-day
  vlog the user remembered they wanted a card for every place only after the final
  render, and everything was rendered again. Ask then: "每個景點、飯店、餐廳都要地點卡嗎？"
- Keep them away from the captions: lower left, never on a line that is itself a big
  caption moment, and not while a title card or route map shows names.

## Title cards

A dark full-frame card with one line of large text, cut in like footage (it is not an
overlay). Make one when the user asks for a question or chapter card:

```bash
uv run scripts/graphics.py asset title-01 --template title --text "能順利登上台北第一高峰嗎？" \
    [--sub "第三段 · 風櫃嘴 → 苗圃登山口"] [--duration 3] [--background "#222222"]
```

It renders at the timeline's size and frame rate to `.edit/assets/title/title-01.mp4`
(H.264, no sound) and registers it in `.edit/assets/index.json`; the director cuts it in
with `{"asset": "title-01"}`. Long text shrinks to fit one line. The background is never
pure black: video-qc would report a #000000 card as an unintended black picture. Running
it again with the same text does nothing; new text re-renders the same id.

## Photo shots

When the user wants one of their own stills in the film — the hiking app's stats
screenshot as the last shot ("放在最後面就好"), a summit photo a friend took, a ticket or
a sign — make it a shot of its own instead of hand-writing ffmpeg:

```bash
uv run scripts/graphics.py asset end-01 --template photo --image ~/Downloads/IMG_4386.jpg \
    [--seconds 7] [--motion push|none]
```

- **Look at the photo first** (open the image) and check it belongs to this trip: the
  date, distance, time or place on a stats screenshot should match this hike (the GPX,
  the footage dates). On a real edit the user first sent last episode's screenshot; the
  numbers gave it away. If anything doesn't match, ask before rendering.
- It renders at the timeline's size and frame rate to `.edit/assets/photo/end-01.mp4`
  (H.264, no sound): the photo fitted inside the frame with a margin and a soft shadow,
  over a blurred, darkened copy of itself filling the 16:9 frame (a portrait phone
  screenshot fills the frame without black bars). EXIF orientation is applied; HEIC is
  converted first.
- A 0.5 s fade-in from black, then a slow linear push-in (about 1% per second, at most
  10%). The motion is there on purpose: video-qc calls more than 2 s of an unchanging
  picture frozen. `--motion none` makes it still — only for inserts under 2 s.
- It is registered in `.edit/assets/index.json` (fingerprint: the photo's content hash,
  size and mtime, the seconds and motion, the output size); the director cuts it in with
  `{"asset": "end-01"}` — as the last item of the last scene for an end shot. Running it
  again with the same photo does nothing; a different photo under the same id re-renders.

## Files

- `.edit/plan/graphics.json` — the cards (schema `references/schemas/graphics-plan.schema.json`).
- `.edit/graphics/<card>-<key>.mov` — ProRes 4444 with alpha, the timeline's size and fps.
- `.edit/assets/title/<id>.mp4` — title cards, and `.edit/assets/photo/<id>.mp4` — photo
  shots, both in `.edit/assets/index.json` (generator `video-motion-graphics`).
- `.edit/graphics/placement.json` — which plan the cards were made from; video-render and
  video-qc use it to tell when the cards are out of date.
- `timeline.json` `overlays[]` — `id`, `scene`, `template`, `params` (the final text),
  `at`, `duration`, `file`. The timeline revision doesn't change.

## Notes

- HyperFrames runs with telemetry and update checks off (`HYPERFRAMES_NO_TELEMETRY`,
  `DO_NOT_TRACK`). The scripts only use `render`. Avoid `hyperframes init`: it installs
  HyperFrames' own agent skills into the user's skills folders.
- A new template is a folder in `assets/templates/` with `index.html` (CSS animations on
  a 1920-wide stage; HyperFrames seeks them frame by frame) and `template.json` (fields,
  default duration, text limits; `"kind": "asset"` for a full-frame picture). The photo
  template has no index.html: `scripts/photo.py` draws it with Pillow.
