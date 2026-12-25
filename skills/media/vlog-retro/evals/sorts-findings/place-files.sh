#!/usr/bin/env bash
# A finished episode linked to a channel folder, and a short session transcript with the user's corrections.
set -eu
mkdir -p .edit channel
cat > channel/channel.json <<'JSON'
{"version": 1, "name": "N", "language": "zh-TW", "brand": {"colors": [], "font": ""}}
JSON
printf '{"version": 1, "brief": "台北大縱走第六段", "channel": "%s/channel"}\n' "$PWD" > .edit/project.json
python3 - "$PWD" <<'PY'
import json, sys
cwd = sys.argv[1]
def u(t, text): return {"type": "user", "timestamp": t, "cwd": cwd, "origin": {"kind": "human"},
                        "message": {"role": "user", "content": text}}
lines = [
  u("2026-12-19T03:58:00Z", "4. 不用, 我有 ../第四段/IMG_4327.jpg 圖, 放在最後面就好"),
  u("2026-12-19T04:35:00Z", "抱歉我搞錯了, IMG_4386.jpg 這是第六段的"),
  u("2026-12-19T08:37:00Z", "最後片尾的圖片那段怎麼沒有音樂"),
  u("2026-12-19T09:54:00Z", "會放進同一個播放清單 一個人大縱走, 一樣週四晚上 19:00 上架"),
  u("2026-12-19T10:14:00Z", "縮圖要有人, 然後大縱走6 這個字要改成跟我之前大縱走影片縮圖一樣有一行綠底的字寫台北大縱走第x段"),
  u("2026-12-19T10:20:00Z", "我覺得不要用\"下午再走一段\"，大部分人都是直接看縮圖點進去，應該寫\"挑戰一天走兩段?\""),
]
open("session.jsonl", "w").write("\n".join(json.dumps(x, ensure_ascii=False) for x in lines) + "\n")
PY
