#!/usr/bin/env bash
# Records the replay of saved eval conversations as a terminal video. No model is called: every word comes from the files.
#
#   scripts/demo-video.sh docs/demo/demo --story docs/demo/roteiro.yaml --from <run>/conversations
#   scripts/demo-video.sh docs/demo/outra <run>/conversations/02-forno-quebrado-1.json [more.json ...]
#
# Writes <out>.cast (asciinema, plays with `asciinema play`) and <out>.mp4. Needs asciinema, agg and ffmpeg.
# DEMO_SPEED=2 plays twice as fast. PYTHON picks the interpreter, which needs pyyaml.
set -euo pipefail
out=$1
shift
speed=${DEMO_SPEED:-1}
python=${PYTHON:-python3}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$(dirname "$out")"
asciinema rec --headless --overwrite --window-size 100x34 -q -c "$python -m evals.replay --speed $speed $*" "$out.cast"
agg --cols 100 --rows 34 --font-size 16 --theme monokai "$out.cast" "$work/demo.gif" >/dev/null 2>&1
# 8 frames a second and a high crf: text on a still background stays readable, and eight minutes fit in about 15 MB.
ffmpeg -y -loglevel error -i "$work/demo.gif" -movflags faststart -pix_fmt yuv420p -c:v libx264 -preset slow -crf 36 \
  -vf "fps=8,scale=trunc(iw/2)*2:trunc(ih/2)*2" "$out.mp4"
ls -la "$out.cast" "$out.mp4"
