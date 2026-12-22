#!/usr/bin/env bash
# Refresh AI usage cache (~/.cache/eww/ai-usage.json), history and charts.
# Safe to call from several places at once: only one refresh runs at a time.
set -uo pipefail

dir="$HOME/.cache/eww"
cache="$dir/ai-usage.json"
history="$dir/ai-usage-history.jsonl"
scripts="$HOME/.config/eww/scripts"
mkdir -p "$dir"

exec 9>"$dir/ai-usage.lock"
if ! flock -n 9; then
  flock 9            # another refresh is running: wait for it, reuse its result
  cat "$cache" 2>/dev/null
  exit 0
fi

result="$("$scripts/ai-usage.py" 2>/dev/null)"
if [ -n "$result" ] && echo "$result" | jq -e . >/dev/null 2>&1; then
  printf '%s\n' "$result" > "$cache.tmp" && mv "$cache.tmp" "$cache"
  printf '%s\n' "$result" >> "$history"
  tail -n 2100 "$history" > "$history.tmp" && mv "$history.tmp" "$history"
  "$scripts/ai-usage-chart.py" 2>/dev/null
  # PNG charts for the i3 topbar popups
  if [ -z "${WAYLAND_DISPLAY:-}" ]; then
    for p in claude codex; do
      for w in five seven; do
        "$scripts/ai-usage-chart.sh" "$p" "$w" >/dev/null 2>&1
      done
    done
  fi
fi
cat "$cache" 2>/dev/null
