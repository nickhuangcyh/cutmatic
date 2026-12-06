#!/usr/bin/env bash
# Shared scaffold: gate 3 done (picture + captions locked, 18.9 s rough cut of the 七星山
# test footage), the synthetic music library in ./音樂 scanned and linked, and the music
# placed: M0 (S00 teaser) Sunny Band - Hop Along, M1 (S01–S02) Quiet Hours - Morning Trail.
# MIXED=1 also mixes with the defaults and renders + checks the preview, as if gate 4 had
# been shown once.
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
S="$(cd "$HERE/../.." && pwd)"
bash "$S/vlog-director/evals/music-after-captions/place-files.sh"
L="$S/music-library/scripts/library.py"
uv run "$L" scan "音樂" >/dev/null 2>&1
uv run "$L" use "音樂" >/dev/null
cat > .edit/plan/music.json <<'EOF'
{"version": 1, "blocks": [
 {"id": "M0", "title": "預告", "scenes": ["S00"], "mood": "happy", "track": "sunny-band-hop-along"},
 {"id": "M1", "title": "出發到山頂", "scenes": ["S01", "S02"], "mood": "calm", "track": "quiet-hours-morning-trail"}]}
EOF
uv run "$L" place >/dev/null
if [ "${MIXED:-0}" = "1" ]; then
  uv run "$S/audio-master/scripts/mix.py" >/dev/null 2>&1
  uv run "$S/video-render/scripts/render.py" --preview >/dev/null 2>&1
  uv run "$S/video-qc/scripts/qc.py" .edit/render/preview.mp4 >/dev/null 2>&1 || true
fi
