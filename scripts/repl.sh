#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FIFO="$ROOT/.repl.fifo"
HISTORY="$ROOT/.repl_history"

cleanup() {
  rm -f "$FIFO"
}
trap cleanup EXIT INT TERM

rm -f "$FIFO"
mkfifo "$FIFO"

export LOVE_REPL_FIFO="$FIFO"

echo "Starting Love2D + Fennel REPL (FIFO: $FIFO)"
echo "Tip: type Fennel expressions here, or use ',reload game' to hot-reload."

cd "$ROOT"
if command -v rlwrap >/dev/null 2>&1; then
  rlwrap -H "$HISTORY" -c love .
else
  love .
fi
