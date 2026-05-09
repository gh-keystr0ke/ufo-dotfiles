#!/usr/bin/env bash
set -euo pipefail

active="$(eww active-windows)"

if echo "$active" | grep -q "calendar_popup"; then
  eww close calendar_popup >/dev/null 2>&1
else
  eww close sys_popup >/dev/null 2>&1 || true
  eww close claude_popup >/dev/null 2>&1 || true
  eww close codex_popup >/dev/null 2>&1 || true
  eww open calendar_popup >/dev/null 2>&1
fi
