#!/usr/bin/env bash
# Shared scaffold: generate synthetic footage (no binaries are committed) into the current folder.
# Needs the repo checkout (tests/fixtures/make_fixtures.py) and ffmpeg with libx264/libx265.
set -eu
REPO="$(cd "$(dirname "$0")/../../../.." && pwd)"
uv run --project "$REPO" --group dev python "$REPO/tests/fixtures/make_fixtures.py" "$(pwd)" >/dev/null
