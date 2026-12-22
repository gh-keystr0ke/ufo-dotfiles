#!/usr/bin/env bash
# Toggle the AI limits popup, closing any other popup first.
active="$(eww active-windows 2>/dev/null)"
for win in claude_popup codex_popup sys_popup calendar_popup calendar_drop; do
  grep -q "^$win:" <<<"$active" && eww close "$win" >/dev/null 2>&1
done
if grep -q "^ai_popup:" <<<"$active"; then
  eww close ai_popup >/dev/null 2>&1
else
  eww open ai_popup >/dev/null 2>&1
fi
