---
name: video-route-map
description: >-
  Make animated 3D route maps from a GPX track for a travel / hiking video — one short clip per leg ("二子坪 → 大屯山西峰") plus an overview of the whole route. Lit 3D terrain from open elevation data, the leg drawing itself on with a glowing line, waypoint labels with their heights, a title card with distance / climb, and a live distance + altitude counter over the route's elevation profile. Writes `.edit/assets/route/route-NN.mp4` at the timeline's size and frame rate and registers them so vlog-director can cut them in before each departure. Use this whenever someone wants a route / trail / track / map animation in their video: "每一段出發前放路線動畫", "加一個 3D 軌跡動畫", "show the hike route on a map", "animate my GPX", "路線圖". Also checks a GPX against the terrain (waypoints off their summit, a drawn-not-recorded track). Not for editing the video itself (vlog-director) or rendering the cut (video-render).
compatibility: Needs uv, ffmpeg and a GPU that can do OpenGL 3.3 offscreen (any Mac with Apple Silicon or recent Intel; Linux with a GPU driver or EGL). Downloads open elevation tiles for the route's area once (public AWS Terrain Tiles, no account; ROUTE_DEM_URL to change), cached in `.edit/cache/terrain/`. A Chinese font is found automatically or set with EDITKIT_FONT.
---

# video-route-map

Turns a route into short animated map clips. It doesn't decide where they go in the
film (vlog-director does) and doesn't render the film (video-render does).

## Steps

1. First run on a machine: `uv run scripts/check_setup.py`.
2. **Prepare a recorded track** (skip it for a GPX that already has waypoints and the right
   length). Apps export a raw track: no named stops, and GPS noise that makes it longer than
   the distance the app shows the user (13.5 km against 11.9 km in a real hike):
   ```bash
   uv run scripts/route.py prepare --gpx recorded.gpx --distance 11.9 \
     --waypoint "世界山莊=start" "竹柏參道=DJI_0699" "指南宮=10:36:30" "政大後山=end"
   ```
   A waypoint is where the user was at a clock time, or when a clip was filmed (the clip that
   shows the sign). Take the distance from the user's app; without it, leave `--distance` out.
   The copy goes to `.edit/route/`; use it for `plan` **and** for the place cards
   (graphics.json `gpx`), so the map and the cards show the same numbers.
   **Plan** from the footage folder:
   ```bash
   uv run scripts/route.py plan --gpx ~/Downloads/trail.gpx [--legs "二子坪,大屯山西峰,大屯山南峰"] [--title "臺北大縱走第二段"]
   ```
   Legs run between the GPX's named waypoints (`<wpt><name>`) in walking order;
   `--legs` picks and orders them (the user's list of "A → B" stretches gives the names);
   the others leave the map. To keep them as labels but split the route at fewer places, use
   `--stops "萬壽橋,大稻埕碼頭,關渡宮"`: one clip per stretch between stops.
   **Take the climb from the user's app** when they have it (its screenshot):
   `--climb 164 184` (up, down). On a flat or urban route the computed climb adds up noise
   (274 m instead of 164 m on a riverside ride). Leg cards then show the distance only, since
   computed legs would not add up to the app's total. All these choices are kept in the plan.
   It prints each leg's distance and climb and **warnings**. Warnings never stop the job:
   carry on through stills and render, then report every warning with the clips, saying
   what it means on screen and how to fix it. The user asked for clips. A finished set
   plus "here is what I'd correct" beats a question they could have answered after.
   - *moved it to the track's high point*: a summit waypoint had slipped onto a slope
     (stated height well above the ground under it), and the track passes a high point
     within 600 m that matches the stated height. Plan moves the waypoint there, so the
     label and the leg split land on the real top. Say where it moved and by how much.
     `--no-snap` keeps the GPX position.
   - *waypoint misplaced* / *N m from the track* (not moved, because no matching high
     point is on the track): the label sits off the summit or off the line. Render anyway,
     then offer a corrected GPX (references/gpx.md).
   - *track looks drawn rather than recorded*: a planned route, not the walk, so
     distances and the line are approximate. Say so, because these numbers go on screen.
   - *only N of M clips were filmed during the GPX's times*: probably another day's
     recording. Times are never shown, so this affects nothing on screen.
   See `references/gpx.md` for how to export a recorded track from common apps.
3. **Check the look** before the full render (seconds, not minutes):
   `uv run scripts/route.py still route-01` (also `route-00` = overview) → PNGs in
   `.edit/assets/route/stills/`. Look at them: labels readable, the leg in view.
4. **Render**: `uv run scripts/route.py render` (all clips; `--only route-03` for one;
   `--leg-len 5`, `--overview-len 6`, `--no-overview`). Size and frame rate follow
   `.edit/timeline.json` (4K takes ~50 s per 5 s clip on an M1 Pro).
5. Report the clips (id, leg, distance, length) and the warnings from step 2, and tell the director to cut them in with
   `{"asset": "route-01"}` items — the clips are registered in `.edit/assets/index.json`.

## What a clip shows

- 3D terrain lit from the upper left of the screen (relief always reads the same way),
  tinted by height, 20 m / 100 m contour lines, haze into the distance.
- The whole route as a faint line; legs already walked in light coral; the current leg
  drawing on in coral with a glow and a moving dot; where it passes behind a ridge it
  is drawn faint instead of on top.
- Labels on every waypoint (name + stated height); the leg's destination is outlined and
  pulses when the line arrives.
- Title card: route name, "第 2 段 / 共 5 段" (left out when the route's own name has a section
  number, 「台北大縱走第八段」), "A → B", distance, climb, descent.
- Bottom panel: running distance from the start and altitude, over the elevation
  profile of the whole route with the current leg filling in.
- Leg clips: line draws from 0.35 s to ~3.9 s, then ~1 s to arrive. The camera keeps
  drifting, so no frame freezes.

Numbers come from the GPX and the terrain (heights pass through the waypoints' stated
heights); nothing is invented. Labels use the project language (`zh` → 距離 / 海拔).
