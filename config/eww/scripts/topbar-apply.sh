#!/usr/bin/env bash
set -euo pipefail

top_gap=46
state_dir="${XDG_RUNTIME_DIR:-${XDG_CACHE_HOME:-$HOME/.cache}}/eww"
state_file="$state_dir/topbar-hidden-workspaces"

mkdir -p "$state_dir"
touch "$state_file"

workspace="$("$HOME/.config/eww/scripts/current-workspace.sh" 2>/dev/null || true)"
[ -n "$workspace" ] || exit 0

active="$(eww active-windows 2>/dev/null || true)"

if grep -Fxq -- "$workspace" "$state_file"; then
  eww close topbar >/dev/null 2>&1 || true
  eww close sys_popup >/dev/null 2>&1 || true
  eww close calendar_popup >/dev/null 2>&1 || true
  eww close claude_popup >/dev/null 2>&1 || true
  eww close codex_popup >/dev/null 2>&1 || true
  i3-msg "gaps top current set 0" >/dev/null || true
else
  if ! echo "$active" | grep -q "topbar"; then
    eww open topbar >/dev/null 2>&1 || true
  fi
  i3-msg "gaps top current set $top_gap" >/dev/null || true
fi
