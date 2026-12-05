#!/usr/bin/env bash
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
STAGE=outline bash "$HERE/../place-footage.sh"
