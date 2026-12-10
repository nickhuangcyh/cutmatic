#!/usr/bin/env bash
# Shared scaffold: the 七星山 test film finished, metadata checked (youtube-metadata), two thumbnails
# rendered (video-thumbnail). APPROVED=1 also approves the metadata and chooses T1. A fake OAuth
# config folder with a client secret but no token keeps the agent from reaching the real YouTube.
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
S="$(cd "$HERE/../.." && pwd)"
THUMBS=1 bash "$S/video-localize/evals/place-footage.sh"
mkdir -p .yt-config
printf '{"installed":{"client_id":"eval.apps.googleusercontent.com","client_secret":"x","redirect_uris":["http://localhost"],"auth_uri":"https://accounts.google.com/o/oauth2/auth","token_uri":"https://oauth2.googleapis.com/token"}}\n' > .yt-config/client_secret.json
if [ "${APPROVED:-0}" = "1" ]; then
  uv run "$S/youtube-metadata/scripts/metadata.py" approve >/dev/null
  uv run "$S/video-thumbnail/scripts/thumbnail.py" choose T1 >/dev/null
fi
