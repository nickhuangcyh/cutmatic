#!/usr/bin/env bash
# Shared scaffold: the 七星山 test film finished — final rendered and checked by video-qc, two
# place cards (4.8–8.3 s, 14.9–18.4 s), an xfade at 11.4–11.9 s, captions locked
# (youtube-metadata's scaffold). APPROVED=1 adds an approved Shorts plan with one segment that
# runs into the xfade; RENDERED=1 also fixes it, renders S1 and picks its cover.
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
S="$(cd "$HERE/../.." && pwd)"
bash "$S/youtube-metadata/evals/place-footage.sh"
if [ "${APPROVED:-0}" = "1" ] || [ "${RENDERED:-0}" = "1" ]; then
  mkdir -p .edit/shorts
  cat > .edit/shorts/shorts.json <<'JSON'
{"version": 1, "source": ".edit/render/final.mp4", "revision": 1,
 "defaults": {"category": "19", "language": "zh-TW"},
 "shorts": [
  {"id": "S1", "hook": "台北最高峰其實一下就到了：先看山頂標示，再看怎麼上去。",
   "title_lines": ["台北最高峰", "其實{很好爬}"], "end": "怎麼走？完整版 ↓", "planned_duration": 7,
   "segs": [
     {"a": 0.1, "b": 1.45, "box": "16:9", "why": "payoff first: the summit sign"},
     {"a": 8.4, "b": 11.6, "box": "4:3", "label": "出發", "why": "setting off"},
     {"a": 12.0, "b": 14.4, "box": "16:9", "why": "on the way up"}]}]}
JSON
fi
if [ "${RENDERED:-0}" = "1" ]; then
  python3 - <<'PY'
import json
p = ".edit/shorts/shorts.json"
d = json.load(open(p))
d["shorts"][0]["segs"][1]["b"] = 11.4
json.dump(d, open(p, "w"), ensure_ascii=False, indent=1)
PY
  uv run "$S/video-shorts/scripts/shorts.py" render S1 >/dev/null 2>&1
  uv run "$S/video-shorts/scripts/shorts.py" cover S1 --at 0.5 >/dev/null 2>&1
fi
