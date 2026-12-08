#!/usr/bin/env bash
# A synthetic music library in "./music library" (Chinese mood folders), scanned. No footage.
# Needs ACE-Step 1.5 installed (scripts/install.py).
set -eu
SCANNED=1 bash "$(dirname "$0")/../../../music-library/evals/place-library.sh"
