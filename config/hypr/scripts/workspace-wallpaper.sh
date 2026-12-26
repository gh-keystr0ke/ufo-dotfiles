#!/usr/bin/env bash
set -euo pipefail

workspace="${1:-}"
dir="$HOME/Pictures/backgrounds"

[[ "$workspace" =~ ^[0-9]+$ ]] || exit 0

for ext in jpg jpeg png webp; do
  file="$dir/$workspace.$ext"
  if [ -f "$file" ]; then
    # live-wallpaper.py draws this one itself
    if [ -f "$dir/$workspace.frag" ] && pgrep -f live-wallpaper.py >/dev/null; then exit 0; fi
    hyprctl hyprpaper wallpaper ", $file, cover" >/dev/null
    exit 0
  fi
done

