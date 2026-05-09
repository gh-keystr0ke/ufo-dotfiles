#!/usr/bin/env bash
set -euo pipefail

mkdir -p "$HOME/.cache"

pkill -f "[x]remap .*config.yml" 2>/dev/null || true

exec "$HOME/.cargo/bin/xremap" "$HOME/.config/xremap/config.yml" \
  >> "$HOME/.cache/xremap.log" 2>&1
