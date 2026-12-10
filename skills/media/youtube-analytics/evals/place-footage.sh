#!/usr/bin/env bash
# Shared scaffold: the 七星山 test film finished and published (youtube-publish record), and one
# analytics fetch recorded from a fake channel (no API call): a slow decline with one steep drop
# at 45–52% of the film and a rewatch bump at 75%; impressions unavailable.
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
S="$(cd "$HERE/../.." && pwd)"
bash "$S/youtube-metadata/evals/place-footage.sh"
python3 - <<'PY'
import json
from pathlib import Path
e = Path(".edit")
dur = json.loads((e / "render" / "final.json").read_text())["duration"]
(e / "publish").mkdir(parents=True, exist_ok=True)
(e / "publish" / "publish.json").write_text(json.dumps({"version": 1, "video_id": "abcdefghijk",
    "url": "https://youtu.be/abcdefghijk", "mode": "attach", "sent": {"privacy": "public"}, "history": []}))
pts, w = [], 1.0
for i in range(1, 101):
    r = i / 100
    w -= 0.005
    if 0.45 < r <= 0.52:
        w -= 0.025
    if 0.74 < r <= 0.76:
        w += 0.03
    if 0.76 < r <= 0.78:
        w -= 0.03
    pts.append({"ratio": r, "watch": round(w, 4), "relative": 0.3 if 0.45 < r <= 0.52 else 0.55})
rec = {"version": 1, "video_id": "abcdefghijk", "title": "七星山最短路線｜小油坑上主峰", "published_at": "2026-12-01T12:00:00Z",
       "duration": dur, "privacy": "public", "tags": ["七星山", "陽明山"], "description": "從小油坑登山口出發",
       "statistics": {}, "fetched_at": "2026-12-10T03:00:00+00:00", "period": {"start": "2026-12-01", "end": "2026-12-10"},
       "days_since_publish": 9,
       "overview": {"views": 1840, "estimatedMinutesWatched": 2100, "averageViewDuration": round(dur * 0.41),
                    "averageViewPercentage": 41.0, "subscribersGained": 22, "subscribersLost": 3, "likes": 96,
                    "comments": 14, "shares": 9},
       "retention": pts,
       "traffic": [{"source": "YT_SEARCH", "name": "YouTube search", "views": 920, "minutes": 1200, "share": 0.5},
                   {"source": "RELATED_VIDEO", "name": "suggested videos", "views": 552, "minutes": 600, "share": 0.3},
                   {"source": "BROWSE", "name": "home / browse", "views": 368, "minutes": 300, "share": 0.2}],
       "search_terms": [{"term": "七星山", "views": 410}, {"term": "七星山步道", "views": 160},
                        {"term": "七星山 夢幻湖", "views": 70}, {"term": "陽明山 景點", "views": 40}],
       "geography": [{"country": "TW", "views": 1500, "share": 0.815}, {"country": "HK", "views": 160, "share": 0.087},
                     {"country": "JP", "views": 110, "share": 0.06}, {"country": "US", "views": 70, "share": 0.038}],
       "devices": [{"device": "MOBILE", "views": 1420, "share": 0.772}, {"device": "DESKTOP", "views": 420, "share": 0.228}],
       "subscribed": [{"status": "SUBSCRIBED", "views": 300, "average_view_duration": round(dur * 0.62), "average_view_percentage": 62.0},
                      {"status": "UNSUBSCRIBED", "views": 1540, "average_view_duration": round(dur * 0.37), "average_view_percentage": 37.0}],
       "unavailable": {"impressions": "Unknown identifier (videoThumbnailImpressions)", "demographics": "not enough data"}}
(e / "publish" / "analytics").mkdir(parents=True, exist_ok=True)
(e / "publish" / "analytics" / "2026-12-10.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2))
PY
