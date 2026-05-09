#!/usr/bin/env bash
set -euo pipefail

dir="$HOME/Pictures/backgrounds"
interval="${1:-600}"

pick_wallpaper() {
  find "$dir" -maxdepth 1 -type f \( \
    -iname "*.jpg" -o \
    -iname "*.jpeg" -o \
    -iname "*.png" -o \
    -iname "*.webp" \
  \) | shuf -n 1
}

set_wallpaper() {
  local file="$1"

  [ -n "$file" ] || exit 0
  [ -f "$file" ] || exit 0

  nitrogen --set-zoom-fill --save "$file" >/dev/null 2>&1 || \
  nitrogen --set-scaled --save "$file" >/dev/null 2>&1 || \
  nitrogen --restore >/dev/null 2>&1
}

while true; do
  wallpaper="$(pick_wallpaper)"
  set_wallpaper "$wallpaper"
  sleep "$interval"
done
