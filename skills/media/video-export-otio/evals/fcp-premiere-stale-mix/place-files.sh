#!/usr/bin/env bash
# Mixed at gate 4, then music block M1 was turned down 3 dB in the timeline (revision bumped)
# and nobody mixed again: the mix no longer belongs to the timeline.
set -eu
bash "$(dirname "$0")/../place-footage.sh"
python3 - <<'PY'
import json
p = ".edit/timeline.json"
t = json.load(open(p, encoding="utf-8"))
t["music"][-1]["gain_db"] = t["music"][-1].get("gain_db", 0) - 3
t["revision"] = t.get("revision", 0) + 1
json.dump(t, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
PY
