#!/usr/bin/env bash
# Shared scaffold: the 七星山 test footage at gate 4 — picture and captions locked, music
# placed and mixed, preview rendered and checked (audio-master's scaffold with MIXED=1) —
# and, with CARDS=1, the two approved place cards rendered onto the timeline.
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
S="$(cd "$HERE/../.." && pwd)"
MIXED=1 bash "$S/video-motion-graphics/evals/place-footage.sh"
if [ "${CARDS:-0}" = "1" ]; then
  cat > .edit/plan/graphics.json <<'JSON'
{"version": 1, "gpx": "七星山.gpx", "cards": [
 {"id": "P1", "template": "place", "scene": "S01", "at": 0.5, "duration": 3.5,
  "title": "小油坑", "subtitle": "海拔 {ele} m", "why": "the start"},
 {"id": "P2", "template": "place", "scene": "S01", "at": 10.6, "duration": 3.5,
  "title": "七星山主峰", "subtitle": "海拔 {ele} m · 第 {km} km", "why": "the summit sign"}]}
JSON
  uv run "$S/video-motion-graphics/scripts/graphics.py" render >/dev/null 2>&1
fi
