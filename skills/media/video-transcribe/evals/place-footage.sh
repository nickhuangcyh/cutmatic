#!/usr/bin/env bash
# Shared scaffold: synthetic footage (incl. Mandarin speech with a retake) + video-ingest already run.
# The Mandarin clip needs macOS `say` with a zh_TW voice.
set -eu
REPO="$(cd "$(dirname "$0")/../../../.." && pwd)"
uv run --project "$REPO" --group dev python "$REPO/tests/fixtures/make_fixtures.py" "$(pwd)" >/dev/null
rm -f script.txt script_zh.txt   # ground truth stays out of the footage folder
uv run "$REPO/skills/media/video-ingest/scripts/ingest.py" --no-proxy >/dev/null 2>&1
