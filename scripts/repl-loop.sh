#!/usr/bin/env bash
# Persistent REPL pane runner for both Hyprland and Zellij workspaces.
# Runs ./scripts/repl.sh in the foreground so `rlwrap` owns the TTY cleanly.
# Watches for `.repl.restart` (written by ./scripts/launch-game.sh via Helix `Space + l`)
# to start or restart Love2D + Fennel REPL in sync.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOOP_PID_FILE="$ROOT/.repl-loop.pid"
RESTART_FLAG="$ROOT/.repl.restart"

cleanup() {
  rm -f "$LOOP_PID_FILE" "$RESTART_FLAG"
}
trap cleanup EXIT INT TERM

echo "$$" > "$LOOP_PID_FILE"
rm -f "$RESTART_FLAG"

if [[ "${REPL_INITIAL_DELAY:-0}" != "0" ]]; then
  sleep "$REPL_INITIAL_DELAY"
fi

while true; do
  rm -f "$RESTART_FLAG"

  if [[ -n "${HYPR_WS_ID:-}" ]]; then
    python3 "$ROOT/scripts/hypr-layout.py" prepare-game "$HYPR_WS_ID" >/dev/null 2>&1 &
  fi

  "$ROOT/scripts/repl.sh" || true

  if [[ -f "$RESTART_FLAG" ]]; then
    rm -f "$RESTART_FLAG"
    sleep 0.1
    continue
  fi

  echo ""
  echo "[Love2D exited] Press Enter here or Space+l in Helix to launch (Ctrl+C to close)..."
  while [[ ! -f "$RESTART_FLAG" ]]; do
    if read -r -t 0.25 _ 2>/dev/null; then
      break
    fi
  done
done
