#!/usr/bin/env bash
set -euo pipefail

state_dir="${XDG_RUNTIME_DIR:-${XDG_CACHE_HOME:-$HOME/.cache}}/eww"
state_file="$state_dir/topbar-hidden-workspaces"
tmp_file="$(mktemp)"

cleanup() {
  rm -f "$tmp_file"
}
trap cleanup EXIT

mkdir -p "$state_dir"
touch "$state_file"

workspace="$("$HOME/.config/eww/scripts/current-workspace.sh")"
[ -n "$workspace" ] || exit 1

if grep -Fxq -- "$workspace" "$state_file"; then
  grep -Fxv -- "$workspace" "$state_file" > "$tmp_file" || true
  mv "$tmp_file" "$state_file"
else
  printf '%s\n' "$workspace" >> "$state_file"
  sort -u "$state_file" -o "$state_file"
fi

"$HOME/.config/eww/scripts/topbar-apply.sh"
