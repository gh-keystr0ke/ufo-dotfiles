#!/usr/bin/env bash
set -euo pipefail

xdotool key --clearmodifiers super+space

# brief pause so X has time to flip the XKB group / LED before we re-read it
sleep 0.05

new="$("$HOME/.config/eww/scripts/layout.sh")"
eww update "layout=$new"
