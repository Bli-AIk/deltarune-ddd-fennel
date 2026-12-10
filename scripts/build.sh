#!/usr/bin/env bash
# Package Love2D + Fennel project for Linux and/or Windows.
# Usage: ./scripts/build.sh [linux|win|all]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_NAME="${APP_NAME:-$(basename "$ROOT")}"
LOVE_VERSION="${LOVE_VERSION:-11.5}"
DIST_DIR="$ROOT/dist"
CACHE_DIR="$ROOT/.cache"
LOVE_FILE="$DIST_DIR/$APP_NAME.love"

detect_host_target() {
  case "$(uname -s)" in
    Linux*)               echo "linux" ;;
    MINGW*|MSYS*|CYGWIN*) echo "win" ;;
    *)
      echo "Unsupported host OS '$(uname -s)'. Please pass 'linux' or 'win'." >&2
      exit 1
      ;;
  esac
}

build_love_archive() {
  mkdir -p "$DIST_DIR"
  rm -f "$LOVE_FILE"

  echo "==> Building $LOVE_FILE"
  (
    cd "$ROOT"
    zip -9 -r "$LOVE_FILE" . \
      -x ".git/*" \
      -x ".helix/*" \
      -x ".cache/*" \
      -x "dist/*" \
      -x "scripts/*" \
      -x ".gitignore" \
      -x ".repl.fifo" \
      -x ".repl_history" \
      -x "flsproject.fnl" \
      -x "workspace.kdl" \
      -x "justfile" \
      -x "README.md" \
      -x "*.love" >/dev/null
  )
}

build_linux() {
  local out_dir="$DIST_DIR/linux/$APP_NAME-linux"
  local love_bin
  love_bin="$(command -v love || true)"

  if [[ -z "$love_bin" ]]; then
    echo "Error: 'love' binary not found in PATH for Linux fused build." >&2
    exit 1
  fi

  echo "==> Building Linux package ($out_dir)"
  rm -rf "$out_dir" "$DIST_DIR/$APP_NAME-linux.tar.gz"
  mkdir -p "$out_dir"

  cat "$love_bin" "$LOVE_FILE" > "$out_dir/$APP_NAME"
  chmod +x "$out_dir/$APP_NAME"
  cp "$LOVE_FILE" "$out_dir/$APP_NAME.love"

  tar -C "$DIST_DIR/linux" -czf "$DIST_DIR/$APP_NAME-linux.tar.gz" "$APP_NAME-linux"
  echo "    -> $out_dir/$APP_NAME"
  echo "    -> $DIST_DIR/$APP_NAME-linux.tar.gz"
}

build_win() {
  local win_zip="love-${LOVE_VERSION}-win64.zip"
  local win_url="https://github.com/love2d/love/releases/download/${LOVE_VERSION}/${win_zip}"
  local cache_zip="$CACHE_DIR/$win_zip"
  local extract_dir="$CACHE_DIR/love-${LOVE_VERSION}-win64"
  local out_dir="$DIST_DIR/win/$APP_NAME-win64"

  mkdir -p "$CACHE_DIR"
  if [[ ! -f "$cache_zip" ]]; then
    echo "==> Downloading Love2D Windows runtime ($win_url)"
    curl -fL "$win_url" -o "$cache_zip"
  fi

  if [[ ! -d "$extract_dir" ]]; then
    echo "==> Extracting Love2D Windows runtime to $extract_dir"
    unzip -q "$cache_zip" -d "$CACHE_DIR"
  fi

  echo "==> Building Windows package ($out_dir)"
  rm -rf "$out_dir" "$DIST_DIR/$APP_NAME-win64.zip"
  mkdir -p "$out_dir"

  cat "$extract_dir/love.exe" "$LOVE_FILE" > "$out_dir/$APP_NAME.exe"
  cp "$extract_dir"/*.dll "$out_dir/"
  [[ -f "$extract_dir/license.txt" ]] && cp "$extract_dir/license.txt" "$out_dir/"

  (
    cd "$DIST_DIR/win"
    zip -9 -r "$DIST_DIR/$APP_NAME-win64.zip" "$APP_NAME-win64" >/dev/null
  )
  echo "    -> $out_dir/$APP_NAME.exe"
  echo "    -> $DIST_DIR/$APP_NAME-win64.zip"
}

TARGET="${1:-$(detect_host_target)}"

build_love_archive

case "$TARGET" in
  linux)
    build_linux
    ;;
  win|windows)
    build_win
    ;;
  all)
    build_linux
    build_win
    ;;
  *)
    echo "Unknown build target: '$TARGET' (expected: linux, win, or all)" >&2
    exit 1
    ;;
esac
