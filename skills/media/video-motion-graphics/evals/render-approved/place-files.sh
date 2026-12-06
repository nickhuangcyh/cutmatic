#!/usr/bin/env bash
# The user approved this card list (shown after graphics.py check); the preview from
# before the cards exists.
set -eu
MIXED=1 bash "$(dirname "$0")/../place-footage.sh"
cat > .edit/plan/graphics.json <<'JSON'
{"version": 1, "gpx": "七星山.gpx", "cards": [
 {"id": "P1", "template": "place", "scene": "S01", "at": 0.5, "duration": 3.5,
  "title": "小油坑", "subtitle": "海拔 {ele} m", "why": "the start: first shot of S01"},
 {"id": "P2", "template": "place", "scene": "S01", "at": 10.6, "duration": 3.5,
  "title": "七星山主峰", "subtitle": "海拔 {ele} m · 第 {km} km", "why": "the summit sign"}]}
JSON
