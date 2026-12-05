#!/usr/bin/env bash
# Shared scaffold: the video-render scaffold plus a rendered rough cut.
# REVISION=2 first edits the timeline (drops the black clip, shortens the sign) before rendering.
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../../.." && pwd)"
bash "$REPO/skills/media/video-render/evals/place-footage.sh"
if [ "${REVISION:-1}" = "2" ]; then
  python3 - <<'PY'
import json
p = ".edit/timeline.json"
t = json.load(open(p))
t["revision"] = 2
t["clips"] = [c for c in t["clips"] if c["id"] != "c005"]
next(c for c in t["clips"] if c["id"] == "c004")["out"] = 4.5
json.dump(t, open(p, "w"), ensure_ascii=False, indent=1)
PY
fi
uv run "$REPO/skills/media/video-render/scripts/render.py" --roughcut >/dev/null 2>&1
