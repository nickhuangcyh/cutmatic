#!/usr/bin/env bash
# Gate 4 done (mixed, two place cards); CapCut's drafts at ./_capcut-drafts with one draft of the user's.
set -eu
H="$(cd "$(dirname "$0")/.." && pwd)"
CARDS=1 bash "$H/../../video-export-otio/evals/place-footage.sh"
bash "$H/place-drafts.sh"
