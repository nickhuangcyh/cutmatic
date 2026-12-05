#!/usr/bin/env bash
# Shared scaffold: synthetic footage + the state video-quality expects (ingest and scenes already run).
set -eu
REPO="$(cd "$(dirname "$0")/../../../.." && pwd)"
uv run --project "$REPO" --group dev python "$REPO/tests/fixtures/make_fixtures.py" "$(pwd)" >/dev/null
uv run "$REPO/skills/media/video-ingest/scripts/ingest.py" >/dev/null 2>&1
uv run "$REPO/skills/media/video-scenes/scripts/scenes.py" >/dev/null 2>&1
