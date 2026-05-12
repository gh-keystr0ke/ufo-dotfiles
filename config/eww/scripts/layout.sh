#!/usr/bin/env bash

# Active layout is determined by two things:
#   - the XKB layout list order (setxkbmap -query)
#   - which group is currently active (xset LED mask, bit 12 = Group 2)
# Either Win+Space (toggles group) or toggle-layout.sh (reorders the list)
# can change the state, so we read both to stay accurate.

list="$(setxkbmap -query | awk '/^layout/ {print $2}')"
mask="$(xset -q | awk '/LED mask/ {print $NF}')"

if [ "$mask" = "00001000" ]; then
  idx=2
else
  idx=1
fi

active="$(echo "$list" | cut -d, -f$idx)"

case "$active" in
  ru) echo "RU" ;;
  *) echo "EN" ;;
esac
