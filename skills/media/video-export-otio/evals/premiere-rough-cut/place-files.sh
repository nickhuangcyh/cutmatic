#!/usr/bin/env bash
# Gate 2: the rough cut is rendered and checked; the picture is NOT locked, no captions, no mix.
set -eu
S="$(cd "$(dirname "$0")/../../.." && pwd)"
STAGE=roughcut bash "$S/vlog-director/evals/place-footage.sh"
