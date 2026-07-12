#!/usr/bin/env bash
set -euo pipefail

mkdir -p "$HOME/Pictures/Screenshots"
file="$HOME/Pictures/Screenshots/$(date +%F-%H%M%S).png"

case "${1:-region}" in
  output)
    grim "$file"
    ;;
  window)
    geometry="$(hyprctl activewindow -j | jq -r '"\(.at[0]),\(.at[1]) \(.size[0])x\(.size[1])"')"
    [ "$geometry" != "null,null nullxnull" ] || exit 0
    grim -g "$geometry" "$file"
    ;;
  region)
    geometry="$(slurp)" || exit 0
    grim -g "$geometry" "$file"
    ;;
  *)
    echo "usage: $0 {region|output|window}" >&2
    exit 2
    ;;
esac

wl-copy < "$file"
notify-send "Screenshot saved" "$file"
