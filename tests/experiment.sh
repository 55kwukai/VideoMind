#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
export C="$PWD/.agents/skills/video-cover/scripts/cover"
export S="$PWD/.agents/skills/media-summary/scripts/summary"
exec .venv/bin/python -B tests/experiment.py "$@"
