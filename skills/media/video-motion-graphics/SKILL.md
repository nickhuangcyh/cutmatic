---
name: video-motion-graphics
description: Animated on-screen cards for a vlog — a place card in the lower left when the video arrives somewhere (the place name with one line of detail such as "海拔 1092 m · 第 3.5 km", numbers filled from the hike's GPX), rendered with a transparent background at the video's own size and frame rate and laid on the locked edit, so the preview and final show them. Use this whenever the user wants text cards over the footage — "加地點卡", "標一下這是哪裡", "山頂打上海拔", "地名字卡", "lower third", "location title", "put the place name on screen", or as the cards step of gate 4 in the vlog pipeline. Not for captions / subtitles (video-captions), not for animated route maps (video-route-map), not for cutting the edit (vlog-director).
compatibility: Needs uv, ffmpeg and Node.js ≥ 22.19 (npx fetches the pinned HyperFrames CLI, Apache-2.0, which renders HTML in headless Chrome). Noto Sans TC (OFL) recommended. Reads `.edit/timeline.json` (captions locked), `.edit/plan/graphics.json`, and a GPX if the cards show numbers.
---

# video-motion-graphics

Draws cards over the picture. It never moves a cut: the director proposes the cards,
the user approves them, this skill renders them and puts them on the timeline, and
video-render draws them into the preview and final.

Only the **place card** exists so far (`assets/templates/place`): a translucent dark box
(the user's choice — it stays readable over bright, busy footage) rises in with a green
bar, the place name and one line of detail, and fades out after 4 s. It sits in the
lower left, clear of YouTube's captions in the middle. (A CSS backdrop blur is lost in an
alpha video, so the box is a plain 55% dark fill.)

## Steps

1. First run on a machine: `uv run scripts/check_setup.py --render` (renders a 2-second
   test card; the first run downloads the HyperFrames CLI).
2. **Propose the cards** (the director, after the captions are locked — see "Choosing
   cards" below): write `.edit/plan/graphics.json`.
3. In the footage folder: `uv run scripts/graphics.py check`. It prints each card as it
   will read, at its output time, with the numbers filled and where they came from.
   Fix every ERROR in graphics.json and check again.
4. **Show the user the list** (gate 4, before anything is rendered): time, scene, the
   exact text, and where each number came from. Say plainly when a number is uncertain
   (a drawn GPX track makes distances approximate; a waypoint far from the track). The
   user corrects text or numbers, adds or drops cards; edit graphics.json and check again.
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
- `subtitle` may hold `{ele}` (height above sea level, whole metres) and `{km}` (distance
  along the track, one decimal). Text without braces is shown as written. A number the
  user gives goes straight into the text.
- `gpx` is optional: by default the GPX of video-route-map's plan is used.

### Where the numbers come from

1. **A GPX waypoint** named like the card's `title` (or the name in `waypoint`): its
   stated height (`<ele>`, usually the official summit height) and the distance to the
   nearest track point. Best for summits, trailheads, huts.
2. Otherwise **the GPX track at the moment the shot was filmed** (the clip's creation
   time + the position in the clip), when the track was recorded during the walk.
3. Neither: `check` says so and lists the GPX's waypoints. Name one, ask the user for the
   number, or drop the field. Never guess a height or distance — these go on screen.

## Choosing cards (for the director)

- One card when the video **arrives at a named place** that matters to the story: a
  summit, the trailhead, a hut or a viewpoint. Not for every scene: 3–8 cards in a 10-min
  vlog. None in the teaser (S00).
- Put it on the first shot that **shows** the place (the sign, the summit marker, the
  view), 1–2 s after that cut, not in the first half second of a scene.
- Keep a card within its scene and away from other text on screen (a route-map clip
  already shows names).
- Title ≤ 10 characters — the name people know (二子坪, not 陽明山國家公園二子坪遊憩區);
  subtitle one short line (≤ 20 characters).
- Each card's `why` says what shot it sits on; it helps the user agree quickly.

## Files

- `.edit/plan/graphics.json` — the cards (schema `references/schemas/graphics-plan.schema.json`).
- `.edit/graphics/<card>-<key>.mov` — ProRes 4444 with alpha, the timeline's size and fps.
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
  default duration, text limits).
