#!/usr/bin/env bash

target="${1:-ai}"
own="ai_popup"

active="$(eww active-windows)"

# Close other popups
for win in claude_popup codex_popup sys_popup calendar_popup; do
  if echo "$active" | grep -q "$win"; then
    eww close "$win" >/dev/null 2>&1
  fi
done

if echo "$active" | grep -q "$own"; then
  eww close "$own" >/dev/null 2>&1
else
  eww open "$own" >/dev/null 2>&1
fi
