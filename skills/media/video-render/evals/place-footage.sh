#!/usr/bin/env bash
# Shared scaffold: synthetic footage, video-ingest run, and (unless NO_TIMELINE=1) a
# 13.3 s two-scene timeline with an overlay, a transition, an L-cut and a 1.5x clip.
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../../.." && pwd)"
uv run --project "$REPO" --group dev python "$REPO/tests/fixtures/make_fixtures.py" "$(pwd)" >/dev/null
rm -f script.txt script_zh.txt
uv run "$REPO/skills/media/video-ingest/scripts/ingest.py" >/dev/null 2>&1
if [ "${NO_TIMELINE:-0}" != "1" ]; then cp "$HERE/timeline-rev1.json" .edit/timeline.json; fi
