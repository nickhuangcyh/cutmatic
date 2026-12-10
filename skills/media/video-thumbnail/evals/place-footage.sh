#!/usr/bin/env bash
# Shared scaffold: the 七星山 test film finished (final rendered and checked), the channel folder
# set up (brand colour #2E7D32), and the YouTube title written by youtube-metadata.
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
S="$(cd "$HERE/../.." && pwd)"
CHANNEL=1 bash "$S/youtube-metadata/evals/place-footage.sh"
M="$S/youtube-metadata/scripts/metadata.py"
uv run "$M" digest >/dev/null
uv run "$M" draft >/dev/null
python3 - <<'PY'
import json
p = ".edit/publish/metadata.json"
m = json.load(open(p))
m.update({"title": "七星山小油坑登山｜台北最高峰其實很好爬",
          "title_candidates": [{"title": "七星山小油坑登山｜台北最高峰其實很好爬"}, {"title": "我低估了台北最高峰"},
                               {"title": "1120m・七星山最短路線"}],
          "description": {"hook": "台北最高峰其實很好爬？從小油坑出發一路到七星山主峰。", "body": "", "chapters": False},
          "tags": ["七星山", "小油坑", "陽明山", "台北登山", "登山"]})
json.dump(m, open(p, "w"), ensure_ascii=False, indent=2)
PY
uv run "$M" check >/dev/null
