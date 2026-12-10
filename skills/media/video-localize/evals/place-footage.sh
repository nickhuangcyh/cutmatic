#!/usr/bin/env bash
# Shared scaffold: the 七星山 test film finished, channel set up, the YouTube title written
# (youtube-metadata), and with THUMBS=1 two thumbnail variants rendered (video-thumbnail).
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
S="$(cd "$HERE/../.." && pwd)"
bash "$S/video-thumbnail/evals/place-footage.sh"
if [ "${THUMBS:-0}" = "1" ]; then
  T="$S/video-thumbnail/scripts/thumbnail.py"
  uv run "$T" candidates --count 4 >/dev/null
  cat > .edit/plan/thumbnails.json <<'JSON'
{"version": 1, "variants": [
 {"id": "T1", "frame": "F01", "template": "bold", "text": "其實[很好爬]", "subtext": "台北最高峰"},
 {"id": "T2", "frame": "F02", "template": "band", "text": "七星山最短路線"}]}
JSON
  uv run "$T" render >/dev/null
fi
