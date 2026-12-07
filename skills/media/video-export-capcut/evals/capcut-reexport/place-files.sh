#!/usr/bin/env bash
# Gate 4 done, already exported to CapCut once; the user then messed that draft up in CapCut
# (simulated: its timeline file changed) and wants a clean one.
set -eu
H="$(cd "$(dirname "$0")/.." && pwd)"
CARDS=1 bash "$H/../../video-export-otio/evals/place-footage.sh"
bash "$H/place-drafts.sh"
uv run "$H/../scripts/capcut.py" --drafts "$PWD/_capcut-drafts" >/dev/null 2>&1
OLD="$(ls -d _capcut-drafts/*（自動剪輯）)"
python3 - "$OLD/draft_info.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
d["tracks"][0]["segments"] = d["tracks"][0]["segments"][:2]      # the user's broken edit
json.dump(d, open(sys.argv[1], "w"), ensure_ascii=False)
PY
cp "$OLD/draft_info.json" .old-draft.json
