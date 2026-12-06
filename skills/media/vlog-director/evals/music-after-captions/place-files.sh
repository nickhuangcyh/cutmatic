#!/usr/bin/env bash
# Gate 3 done: the rough cut (picture locked), captions built, corrected, checked and
# locked; the outline has music blocks (M0 teaser: happy, M1 S01–S02: calm). The user's
# synthetic music library is in ./音樂 (not scanned, not linked yet).
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
S="$(cd "$HERE/../../.." && pwd)"
BUILT=1 bash "$S/video-captions/evals/place-footage.sh"
uv run "$S/vlog-director/scripts/lock.py" captions >/dev/null
uv run "$S/music-library/evals/make_library.py" "音樂" >/dev/null
