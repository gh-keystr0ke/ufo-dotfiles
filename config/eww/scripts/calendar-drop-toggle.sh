#!/usr/bin/env bash
# Toggle the calendar under the Waybar clock.
active="$(eww active-windows 2>/dev/null)"
grep -q "^ai_popup:" <<<"$active" && eww close ai_popup >/dev/null 2>&1
if grep -q "^calendar_drop:" <<<"$active"; then
  eww close calendar_drop >/dev/null 2>&1
else
  eww open calendar_drop >/dev/null 2>&1
fi
