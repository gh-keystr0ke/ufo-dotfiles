#!/usr/bin/env bash
set -uo pipefail

# XTest synthetic events (xdotool key Super+space, xdotool key
# ISO_Next_Group, xte) don't reliably trigger grp:win_space_toggle on
# this setup — likely an xremap interaction. Instead we re-apply
# setxkbmap with the target language first in the list; setxkbmap always
# activates group 1 (the new first entry).
#
# layout.sh combines list order with the Group 2 indicator, so a
# physical Win+Space (which only flips the group, not the list order)
# stays in sync with the bar.

current="$("$HOME/.config/eww/scripts/layout.sh")"
opts="$(setxkbmap -query | awk '/^options/ {print $2}')"

case "$current" in
  RU) new="us,ru" ;;
  *)  new="ru,us" ;;
esac

setxkbmap -layout "$new" -option ""
[ -n "$opts" ] && setxkbmap -option "$opts"

after="$("$HOME/.config/eww/scripts/layout.sh")"
eww update "layout=$after"
