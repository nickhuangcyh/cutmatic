#!/usr/bin/env bash
# Shared scaffold: the video-describe footage (synthetic clips; ingest, scenes, quality,
# transcribe already run) plus canned describe.json files — everything the director
# needs before gate 1. STAGE=outline adds an approved outline, STAGE=roughcut also a
# built + rendered rough cut (revision 1).
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../../.." && pwd)"
S="$REPO/skills/media"
bash "$S/video-describe/evals/place-footage.sh"
for f in "$HERE"/describe/*.json; do
  id="$(basename "$f" .json)"
  [ -d ".edit/analysis/$id" ] && cp "$f" ".edit/analysis/$id/describe.json"
done
python3 - <<'PY'
import json
p = ".edit/project.json"
d = json.load(open(p)) if __import__("os").path.exists(p) else {"version": 1}
d.update({"brief": "週末登山小旅行 vlog：從步道口走到山頂看到山頂標示", "language": "zh"})
json.dump(d, open(p, "w"), ensure_ascii=False, indent=2)
PY
STAGE="${STAGE:-none}"
if [ "$STAGE" = "outline" ] || [ "$STAGE" = "roughcut" ]; then
  uv run "$S/vlog-director/scripts/catalog.py" >/dev/null
  mkdir -p .edit/plan
  cp "$HERE/outline-approved.md" .edit/plan/outline.md
fi
if [ "$STAGE" = "roughcut" ]; then
  cp "$HERE/cut-rev1.json" .edit/plan/cut.json
  uv run "$S/vlog-director/scripts/build.py" >/dev/null
  uv run "$S/video-render/scripts/render.py" --roughcut >/dev/null 2>&1
  uv run "$S/video-qc/scripts/qc.py" >/dev/null 2>&1 || true
fi
