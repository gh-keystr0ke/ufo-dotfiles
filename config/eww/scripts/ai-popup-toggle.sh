#!/usr/bin/env bash

echo "Toggle script executed at $(date)" >> /tmp/toggle.log

target="${1:-ai}"
own="ai_popup"

active="$(/usr/bin/eww active-windows 2>>/tmp/toggle.log)"
echo "Active windows: $active" >> /tmp/toggle.log

# Close other popups
for win in claude_popup codex_popup sys_popup calendar_popup; do
  if echo "$active" | grep -q "$win"; then
    echo "Closing other window: $win" >> /tmp/toggle.log
    /usr/bin/eww close "$win" >>/tmp/toggle.log 2>&1
  fi
done

if echo "$active" | grep -q "$own"; then
  echo "Closing own window: $own" >> /tmp/toggle.log
  /usr/bin/eww close "$own" >>/tmp/toggle.log 2>&1
else
  echo "Opening own window: $own" >> /tmp/toggle.log
  /usr/bin/eww open "$own" >>/tmp/toggle.log 2>&1
fi

echo "Toggle script finished" >> /tmp/toggle.log
