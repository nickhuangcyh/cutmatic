#!/usr/bin/env bash
# A stand-in CapCut draft folder at ./_capcut-drafts (the user moved CapCut's draft location
# there), holding one draft of the user's own, "七星山 手剪版", that must never be touched.
# With CLASH=1 the user also has a draft of their own named "<this folder>（自動剪輯）".
set -eu
D="$PWD/_capcut-drafts"
mkdir -p "$D"
user_draft() {
  mkdir -p "$D/$1"
  printf '{"tracks":[],"materials":{},"duration":12000000,"fps":30.0,"note":"the user'"'"'s own edit"}' > "$D/$1/draft_info.json"
  printf '{"draft_name":"%s","draft_fold_path":"%s"}' "$1" "$D/$1" > "$D/$1/draft_meta_info.json"
}
user_draft "七星山 手剪版"
if [ "${CLASH:-0}" = "1" ]; then user_draft "$(basename "$PWD")（自動剪輯）"; fi
python3 - "$D" <<'PY'
import json, os, sys
d = sys.argv[1]
names = sorted(n for n in os.listdir(d) if not n.startswith((".", "root")))
store = [{"draft_name": n, "draft_fold_path": f"{d}/{n}", "draft_root_path": d,
          "draft_json_file": f"{d}/{n}/draft_info.json", "tm_draft_removed": 0} for n in names]
json.dump({"all_draft_store": store, "draft_ids": len(store), "root_path": d}, open(f"{d}/root_meta_info.json", "w"),
          ensure_ascii=False)
PY
# fingerprints of the user's own drafts, for the graders
(cd "$D" && find . -mindepth 2 -type f -print0 | xargs -0 shasum | sort -k2 > ../.user-drafts.sha1)
