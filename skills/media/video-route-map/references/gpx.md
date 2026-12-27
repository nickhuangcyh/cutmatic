# Getting a good GPX

The animation is only as true as the track. A **recorded** track (the phone or watch
logging the walk) follows the real path and has the real times; a **planned** route
(drawn on a map, or made by a route builder) is a sketch: straight stretches, evenly
spaced points, times that are invented or from planning.

## Exporting a recorded track
- **Hikingbook (健行筆記 / Hikingbook app):** open the activity → share/⋯ → 匯出 GPX.
- **Strava:** activity page on the web → ⋯ → Export GPX.
- **Garmin Connect:** activity → gear icon → Export to GPX.
- **Apple Watch / Health:** no direct export; apps like HealthFit or RunGap export GPX.
- **Google Maps Timeline:** no GPX; use a hiking app next time.

## Waypoints = legs
Legs are drawn between named waypoints (`<wpt>` with `<name>`). If a recorded GPX has none,
`route.py prepare --waypoint NAME=10:36 NAME=DJI_0699` puts them where the user was at that
time or when that clip was filmed. For a GPX without times,
add them in the app (or any GPX editor, e.g. gpx.studio) at the start, each summit or
stop, and the end — names exactly as they should appear on screen. Their `<ele>` is
the height shown on the label; the summit sign's number is best.

## What the warnings mean
| warning | effect | fix |
|---|---|---|
| waypoint N m from the track | its label isn't on the line | move the waypoint onto the path |
| moved it to the track's high point | a summit waypoint had slipped onto a slope; plan put it on the track's matching high point | nothing (check the stills); `--no-snap` to keep the GPX position |
| stated height ≠ ground | the point is probably off the summit (on a slope), and no matching high point is on the track | move it to the top (the warning says where the highest point near it is) |
| track looks drawn rather than recorded | line and distance are approximate | use the recorded track, or accept and say so |
| GPX times don't match the footage | another day's (or planned) times | fine for the map; times are never shown |

The terrain is open ~30 m elevation data: summits are a little rounded, so small
differences (≤ 30 m) between a summit sign and the ground are normal.
