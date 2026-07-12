#!/usr/bin/env bash
set -euo pipefail

workspace="${1:-}"
dir="$HOME/Pictures/backgrounds"

[[ "$workspace" =~ ^[0-9]+$ ]] || exit 0

for ext in jpg jpeg png webp; do
  file="$dir/$workspace.$ext"
  if [ -f "$file" ]; then
    hyprctl hyprpaper wallpaper ", $file, cover" >/dev/null
    exit 0
  fi
done

