#!/usr/bin/env bash
# Shared scaffold: vlog-director's rough cut (revision 1, 18.9 s; talk_zh says
# 「今天我們要去爬七星山，天氣非常好，我們出發吧。」 in the teaser and in S01), with two
# recognition errors put into the transcript (七星山 → 七心山, 天氣 → 天器) and 七星山 in
# the glossary. The picture is locked unless LOCK=0. BUILT=1 also builds the captions
# and records the agent's pass (both errors fixed), as if gate 3 had been shown.
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../../.." && pwd)"
S="$REPO/skills/media"
STAGE=roughcut bash "$S/vlog-director/evals/place-footage.sh"
python3 - <<'PY'
import json
p = ".edit/analysis/talk_zh/transcript.json"
t = json.load(open(p))
wrong = {"星": "心", "氣": "器"}
for s in t["segments"]:
    for w in s["words"]:
        w["text"] = "".join(wrong.get(ch, ch) for ch in w["text"])
    s["text"] = "".join(wrong.get(ch, ch) for ch in s["text"])
json.dump(t, open(p, "w"), ensure_ascii=False, indent=1)
p = ".edit/project.json"
d = json.load(open(p))
d["glossary"] = [{"term": "七星山"}]
json.dump(d, open(p, "w"), ensure_ascii=False, indent=2)
PY
if [ "${LOCK:-1}" = "1" ]; then
  uv run "$S/vlog-director/scripts/lock.py" picture >/dev/null
fi
if [ "${BUILT:-0}" = "1" ]; then
  C="$S/video-captions/scripts/captions.py"
  uv run "$C" build >/dev/null
  sed -i '' -e 's/七心山/七星山/g' -e 's/天器/天氣/g' .edit/captions/review.md
  uv run "$C" apply --by agent >/dev/null
  uv run "$S/video-qc/scripts/qc.py" --captions >/dev/null
fi
