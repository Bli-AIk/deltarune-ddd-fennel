#!/usr/bin/env bash
# Turn the current Hyprland workspace into the Love2D + Fennel dev workspace.
# Detaches into the background, closes the temporary launcher terminal (unless
# invoked from an existing love-ws-* pane), and arranges all panes around the
# game window's native resolution from conf.lua.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ -z "${HYPRLAND_INSTANCE_SIGNATURE:-}" ]]; then
  echo "Error: not running inside Hyprland." >&2
  exit 1
fi

WS_ID="${1:-$(hyprctl -j activeworkspace | python3 -c 'import sys,json; print(json.load(sys.stdin)["id"])')}"
LAUNCHER_ADDR="$(hyprctl -j activewindow | python3 -c 'import sys,json; d=json.load(sys.stdin); print(d.get("address",""))' 2>/dev/null || true)"

nohup setsid python3 "$ROOT/scripts/hypr-layout.py" start "$WS_ID" "$LAUNCHER_ADDR" \
  </dev/null >/dev/null 2>&1 &
