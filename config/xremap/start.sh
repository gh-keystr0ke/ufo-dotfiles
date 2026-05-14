#!/usr/bin/env bash
set -euo pipefail

mkdir -p "$HOME/.cache"

pkill -f "[x]remap .*config.yml" 2>/dev/null || true

xremap_bin="${XREMAP_BIN:-}"
if [ -z "$xremap_bin" ]; then
  xremap_bin="$(command -v xremap || true)"
fi
if [ -z "$xremap_bin" ] && [ -x "$HOME/.cargo/bin/xremap" ]; then
  xremap_bin="$HOME/.cargo/bin/xremap"
fi
if [ -z "$xremap_bin" ]; then
  echo "xremap start: xremap not found in PATH or ~/.cargo/bin" >&2
  exit 127
fi

exec "$xremap_bin" "$HOME/.config/xremap/config.yml" \
  >> "$HOME/.cache/xremap.log" 2>&1
