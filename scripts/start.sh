#!/usr/bin/env bash
# Launch or attach to the Zellij workspace for this Love2D + Fennel project.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SESSION="${1:-$(basename "$ROOT")}"

cd "$ROOT"

if zellij list-sessions --short 2>/dev/null | grep -Fxq "$SESSION"; then
  exec zellij attach "$SESSION"
else
  exec zellij --new-session-with-layout "$ROOT/workspace.kdl" --session "$SESSION"
fi
