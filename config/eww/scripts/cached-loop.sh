#!/usr/bin/env bash
# Generic eww deflisten helper:
#   cached-loop.sh NAME INTERVAL_SECONDS COMMAND...
# Prints the last cached output immediately, then re-runs COMMAND every
# INTERVAL seconds (or when ~/.cache/eww/NAME.kick is touched) and prints
# its output when it is valid JSON.
name="$1"; interval="$2"; shift 2
dir="$HOME/.cache/eww"; mkdir -p "$dir"
cache="$dir/$name.json"; kick="$dir/$name.kick"

[ -s "$cache" ] && jq -c . "$cache" 2>/dev/null

run() {
  out="$("$@" 2>/dev/null)"
  if [ -n "$out" ] && echo "$out" | jq -e . >/dev/null 2>&1; then
    printf '%s\n' "$out" > "$cache.tmp" && mv "$cache.tmp" "$cache"
    echo "$out" | jq -c .
  fi
}

last_kick="$(stat -c %Y "$kick" 2>/dev/null || echo 0)"
next=0
while :; do
  nowts="$(date +%s)"
  k="$(stat -c %Y "$kick" 2>/dev/null || echo 0)"
  if [ "$nowts" -ge "$next" ] || [ "$k" != "$last_kick" ]; then
    last_kick="$k"
    run "$@"
    next=$((nowts + interval))
  fi
  sleep 1
done
