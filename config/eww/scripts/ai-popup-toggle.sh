#!/usr/bin/env bash

target="$1"

case "$target" in
  claude)
    own="claude_popup"
    other="codex_popup"
    ;;
  codex)
    own="codex_popup"
    other="claude_popup"
    ;;
  *)
    exit 1
    ;;
esac

active="$(eww active-windows)"

if echo "$active" | grep -q "$own"; then
  eww close "$own" >/dev/null 2>&1
else
  if echo "$active" | grep -q "$other"; then
    eww close "$other" >/dev/null 2>&1
  fi

  eww open "$own" >/dev/null 2>&1
fi
