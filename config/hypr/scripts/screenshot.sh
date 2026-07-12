#!/usr/bin/env bash
set -euo pipefail

mkdir -p "$HOME/Pictures/Screenshots"
file="$HOME/Pictures/Screenshots/$(date +%F-%H%M%S).png"
mode="${1:-region}"

# HyprCapture is preferred when its compositor plugin is loaded. Keeping the
# grim/slurp path below makes Print useful during plugin upgrades or recovery.
if hyprctl plugin list 2>/dev/null | grep -qi hyprcapture; then
  case "$mode" in
    region|window|fullscreen)
      hyprctl dispatch hyprcapture:open "$mode"
      exit 0
      ;;
    output)
      hyprctl dispatch hyprcapture:open fullscreen
      exit 0
      ;;
  esac
fi

case "$mode" in
  output|fullscreen)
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
    echo "usage: $0 {region|fullscreen|window}" >&2
    exit 2
    ;;
esac

wl-copy < "$file"
notify-send "Screenshot saved" "$file"
