#!/bin/bash
# Run a complete test session in one child shell. Never inherit personal paths.
set -eu
cd "$(dirname "$0")/.."
mkdir -p .cache/experiments
run=$(mktemp -d "$PWD/.cache/experiments/run.XXXXXXXX")
export VIDEOMIND_DATA="$run/work" VIDEOMIND_OUTPUT="$run/outputs"
export VIDEOMIND_CONFIG="$run/preferences.json"
export VIDEOMIND_TEST_DIR="$run"
export C="$PWD/.agents/skills/video-cover/scripts/cover"
export S="$PWD/.agents/skills/media-summary/scripts/summary"
echo "本次测试目录 $run"
if [ "$#" -eq 0 ]; then exec /bin/bash --norc; fi
exec "$@"
