#!/usr/bin/env bash
# Triggered by evil-helix `Space + l` to launch or restart Love2D in sync with
# the bottom-left Fennel REPL pane.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOOP_PID_FILE="$ROOT/.repl-loop.pid"
RESTART_FLAG="$ROOT/.repl.restart"
FIFO="$ROOT/.repl.fifo"

if [[ -f "$LOOP_PID_FILE" ]]; then
  LOOP_PID="$(cat "$LOOP_PID_FILE" 2>/dev/null || true)"
  if [[ -n "$LOOP_PID" ]] && kill -0 "$LOOP_PID" 2>/dev/null; then
    : > "$RESTART_FLAG"
    # If Love2D is currently running, ask it to quit cleanly so repl-loop restarts it
    if [[ -p "$FIFO" ]]; then
      (printf '(love.event.quit)\n' > "$FIFO") >/dev/null 2>&1 &
    fi
    exit 0
  fi
fi

# Fallback when launched outside the Zellij/Hyprland workspace
nohup setsid love "$ROOT" </dev/null >/dev/null 2>&1 &
