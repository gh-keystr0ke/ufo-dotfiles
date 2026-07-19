#!/usr/bin/env bash

# Active layout is determined by two things:
#   - the XKB layout list order (setxkbmap -query)
#   - which group is currently active (xset LED mask, bit 12 = Group 2)
# Either Win+Space (toggles group) or toggle-layout.sh (reorders the list)
# can change the state, so we read both to stay accurate.

list="$(setxkbmap -query 2>/dev/null | awk '/^layout/ {print $2}')"
mask="$(xset -q 2>/dev/null | awk '/LED mask/ {print $NF}')"

# Group 2 is bit 12 (0x1000). Test only that bit because Num/Caps Lock
# may set other bits in the same LED mask.
if [[ "$mask" =~ ^[[:xdigit:]]+$ ]] && (( 16#$mask & 0x1000 )); then
  idx=2
else
  idx=1
fi

active="$(echo "$list" | cut -d, -f$idx)"

case "$active" in
  ru) echo "RU" ;;
  *) echo "EN" ;;
esac
