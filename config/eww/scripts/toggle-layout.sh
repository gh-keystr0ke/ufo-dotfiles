#!/usr/bin/env bash
set -uo pipefail

# XTest synthetic events (xdotool key Super+space, xdotool key
# ISO_Next_Group, xte) don't reliably trigger grp:win_space_toggle on
# this setup — likely an xremap interaction. Instead we re-apply
# setxkbmap with the target language first in the list; setxkbmap always
# activates group 1 (the new first entry) WHEN the layout list actually
# changes.
#
# Edge case: if the user already flipped the active group via Win+Space,
# the list is still the original us,ru but Group 2 is active. Calling
# setxkbmap -layout us,ru in that state is a no-op (same list) and the
# active group stays at 2. Bounce through the opposite ordering first to
# force a real list change, which resets the active group to 1.
#
# layout.sh combines list order with the Group 2 indicator so any of
# these paths (click, Win+Space, click after Win+Space) stay in sync
# with the bar.

current="$("$HOME/.config/eww/scripts/layout.sh")"
list="$(setxkbmap -query | awk '/^layout/ {print $2}')"
opts="$(setxkbmap -query | awk '/^options/ {print $2}')"

case "$current" in
  RU) new="us,ru" ;;
  *)  new="ru,us" ;;
esac

if [ "$list" = "$new" ]; then
  case "$new" in
    us,ru) setxkbmap -layout ru,us -option "" ;;
    ru,us) setxkbmap -layout us,ru -option "" ;;
  esac
fi

setxkbmap -layout "$new" -option ""
[ -n "$opts" ] && setxkbmap -option "$opts"

after="$("$HOME/.config/eww/scripts/layout.sh")"
eww update "layout=$after"
