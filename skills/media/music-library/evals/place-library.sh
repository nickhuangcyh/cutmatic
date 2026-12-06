#!/usr/bin/env bash
# Shared scaffold: a synthetic music library in ./music library (mood folders in Chinese,
# one file in two folders, a Kevin MacLeod track, a 26 s track). SCANNED=1 also scans it;
# LINKED=1 also makes a footage folder ./vlog (with .edit/project.json) linked to it.
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
L="$HERE/../scripts/library.py"
uv run "$HERE/make_library.py" "music library" >/dev/null
if [ "${SCANNED:-0}" = "1" ] || [ "${LINKED:-0}" = "1" ]; then
  uv run "$L" scan "music library" >/dev/null 2>&1
fi
if [ "${LINKED:-0}" = "1" ]; then
  mkdir -p vlog/.edit
  printf '{"version": 1, "brief": "台北大縱走：邊走邊講的登山 vlog", "language": "zh"}\n' > vlog/.edit/project.json
  (cd vlog && uv run "$L" use "../music library" >/dev/null 2>&1)
fi
