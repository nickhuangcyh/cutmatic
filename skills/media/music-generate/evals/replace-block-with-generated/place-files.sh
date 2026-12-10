#!/usr/bin/env bash
# Gate 3 done, the 七星山 test footage with its synthetic library in ./音樂 linked and the music
# placed (M0 teaser: Sunny Band - Hop Along; M1 S01–S02: Quiet Hours - Morning Trail).
# Needs ACE-Step 1.5 installed (scripts/install.py).
set -eu
bash "$(dirname "$0")/../../../audio-master/evals/place-footage.sh"
