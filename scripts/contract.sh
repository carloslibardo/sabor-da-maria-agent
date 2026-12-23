#!/usr/bin/env bash
# Contract tests against the installed Hermes. Usage: scripts/contract.sh [pytest args]
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
python="$(ls -d "$HOME"/.hermes/installs/*/test-environment/gen-*/venv/bin/python 2>/dev/null | head -1)"
[ -x "$python" ] || { echo "Hermes test environment not found under ~/.hermes/installs" >&2; exit 2; }
cd "${HERMES_SRC:-$HOME/.hermes/hermes-agent}"
exec "$python" -m pytest "$repo/tests/contract" -q -p no:cacheprovider --rootdir "$repo" "$@"
