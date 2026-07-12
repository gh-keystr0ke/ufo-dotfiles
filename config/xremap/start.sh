#!/usr/bin/env bash
set -euo pipefail

# This mapping is intentionally X11/i3-only. Hyprland uses its own input
# configuration and must never inherit this xremap process.
if [ "${XDG_SESSION_TYPE:-}" = "wayland" ] || [ -n "${WAYLAND_DISPLAY:-}" ]; then
  exit 0
fi

if ! i3-msg -t get_version >/dev/null 2>&1; then
  echo "xremap start: no active i3 session; not starting" >&2
  exit 0
fi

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
