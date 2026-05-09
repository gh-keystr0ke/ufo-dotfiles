#!/usr/bin/env bash
set -euo pipefail

active="$(eww active-windows)"

if echo "$active" | grep -q "sys_popup"; then
  eww close sys_popup >/dev/null 2>&1
else
  eww close claude_popup >/dev/null 2>&1 || true
  eww close codex_popup >/dev/null 2>&1 || true
  eww open sys_popup >/dev/null 2>&1
fi
