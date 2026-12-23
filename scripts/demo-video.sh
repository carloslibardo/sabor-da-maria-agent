#!/usr/bin/env bash
# Turns saved eval conversations into the demo video. No model is called: every word comes from the files.
#
#   scripts/demo-video.sh docs/demo/demo --story docs/demo/roteiro.yaml --from <run>/conversations
#
# Writes <out>.mp4, drawn by evals/video.py (needs ffmpeg, pyyaml and pillow), and <out>.cast, the same story in the terminal (needs
# asciinema, plays with `asciinema play`). The terminal is recorded in real time, so it is what takes minutes.
# DEMO_SPEED changes only the terminal recording. PYTHON picks the interpreter.
set -euo pipefail
out=$1
shift
speed=${DEMO_SPEED:-1.5}
python=${PYTHON:-python3}
mkdir -p "$(dirname "$out")"
asciinema rec --headless --overwrite --window-size 100x34 -q -c "$python -m evals.replay --speed $speed $*" "$out.cast" &
cast=$!
$python -m evals.video "$@" --out "$out.mp4"
wait "$cast"
ls -la "$out.cast" "$out.mp4"
