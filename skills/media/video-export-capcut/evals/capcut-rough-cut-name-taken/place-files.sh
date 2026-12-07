#!/usr/bin/env bash
# Gate 2: rough cut rendered, picture NOT locked, no mix. The user already has a draft of their own
# named "<this folder>（自動剪輯）" in CapCut.
set -eu
H="$(cd "$(dirname "$0")/.." && pwd)"
STAGE=roughcut bash "$H/../../vlog-director/evals/place-footage.sh"
CLASH=1 bash "$H/place-drafts.sh"
