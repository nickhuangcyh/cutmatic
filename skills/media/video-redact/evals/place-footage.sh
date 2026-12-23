#!/usr/bin/env bash
# Shared scaffold: the video-render footage (synthetic clips, video-ingest run, a 5-clip
# timeline: c001 talk_zh, c002 cam_b_broll overlay, c003 phone_vert, c004 summit_sign,
# c005 bad_black) plus a rendered rough cut. STAGE=redacted also hides a "plate" in c003
# (lower right, source 1-3 s) and renders the 720p redacted copy, as if the user approved it.
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../../.." && pwd)"
S="$REPO/skills/media"
bash "$S/video-render/evals/place-footage.sh"
uv run "$S/video-render/scripts/render.py" --roughcut >/dev/null 2>&1
if [ "${STAGE:-none}" = "redacted" ]; then
  uv run "$S/video-redact/scripts/redact.py" edit add --clip c003 --from 1 --to 3 \
    --box 0.6,0.75,0.3,0.1 --label plate >/dev/null
  uv run "$S/video-redact/scripts/redact.py" render c003 >/dev/null 2>&1
  uv run "$S/video-render/scripts/render.py" --roughcut >/dev/null 2>&1
fi
