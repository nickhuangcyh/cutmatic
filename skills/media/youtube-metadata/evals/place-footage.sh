#!/usr/bin/env bash
# Shared scaffold: the 七星山 test film finished — gate 4 done (mixed, two place cards),
# the final rendered and checked. CHANNEL=1 also links a filled-in channel folder
# (./頻道) the way `metadata.py channel use` leaves it.
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
S="$(cd "$HERE/../.." && pwd)"
CARDS=1 bash "$S/video-export-otio/evals/place-footage.sh"
uv run "$S/video-render/scripts/render.py" --final >/dev/null 2>&1
uv run "$S/video-qc/scripts/qc.py" .edit/render/final.mp4 >/dev/null 2>&1 || true
if [ "${CHANNEL:-0}" = "1" ]; then
  uv run "$S/youtube-metadata/scripts/metadata.py" channel use "頻道" --name "Nick 走走" >/dev/null
  cat > 頻道/channel.json <<'JSON'
{"version": 1, "name": "Nick 走走", "language": "zh-TW",
 "niche": "台北近郊一日登山與步道 vlog", "audience": "台灣 25–40 歲、想找週末輕鬆路線的上班族與登山新手",
 "voice": "輕鬆、實用，像朋友分享", "brand": {"colors": ["#2E7D32", "#FFFFFF"], "font": "Noto Sans TC"},
 "description_footer": "📷 Instagram：@nick.walks\n🎒 拍攝器材：DJI Osmo Pocket 3",
 "default_tags": ["登山", "台灣登山", "登山vlog"], "default_hashtags": ["#台灣登山"],
 "category_id": "19", "made_for_kids": false}
JSON
fi
