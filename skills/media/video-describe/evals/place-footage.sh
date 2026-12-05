#!/usr/bin/env bash
# Shared scaffold: synthetic footage + a clip whose second shot is a summit sign,
# with video-ingest, video-scenes, video-quality and video-transcribe already run.
# Needs macOS (`say` zh voice) and ffmpeg with drawtext + a CJK font (summit_sign.mp4).
set -eu
REPO="$(cd "$(dirname "$0")/../../../.." && pwd)"
uv run --project "$REPO" --group dev python "$REPO/tests/fixtures/make_fixtures.py" "$(pwd)" >/dev/null
rm -f script.txt script_zh.txt
S="$REPO/skills/media"
uv run "$S/video-ingest/scripts/ingest.py" --no-proxy >/dev/null 2>&1
uv run "$S/video-scenes/scripts/scenes.py" >/dev/null 2>&1
uv run "$S/video-quality/scripts/quality.py" >/dev/null 2>&1
uv run "$S/video-transcribe/scripts/transcribe.py" >/dev/null 2>&1
