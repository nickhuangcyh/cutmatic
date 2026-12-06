#!/usr/bin/env bash
# Shared scaffold: the 七星山 test footage at gate 4 — picture and captions locked, music
# placed (audio-master's scaffold; MIXED=1 also mixes and renders + checks a preview) —
# and the hike's GPX in the footage folder as 七星山.gpx.
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
bash "$HERE/../../audio-master/evals/place-footage.sh"
uv run "$HERE/make_gpx.py" "七星山.gpx"
