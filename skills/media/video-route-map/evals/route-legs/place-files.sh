#!/usr/bin/env bash
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
cp "$HERE/../hike.gpx" .
mkdir -p .edit
printf '{"version": 1, "language": "zh"}\n' > .edit/project.json
