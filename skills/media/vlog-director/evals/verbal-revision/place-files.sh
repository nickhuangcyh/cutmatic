#!/usr/bin/env bash
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
STAGE=roughcut bash "$HERE/../place-footage.sh"
