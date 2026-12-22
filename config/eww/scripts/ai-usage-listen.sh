#!/usr/bin/env bash
# eww deflisten: print cached AI usage immediately, then on every cache change.
cache="$HOME/.cache/eww/ai-usage.json"
placeholder='{"claude":{"name":"Claude","ok":false,"kind":"pct","five":0,"seven":0,"five_px":0,"seven_px":0,"reset5":"загрузка…","reset7":"","chart":""},"codex":{"name":"Codex","ok":false,"kind":"pct","five":0,"seven":0,"five_px":0,"seven_px":0,"reset5":"загрузка…","reset7":"","chart":""},"gemini":{"name":"Gemini","ok":false,"kind":"count","five":0,"seven":0,"five_px":0,"seven_px":0,"reset5":"","reset7":""},"max":0,"updated":"--:--"}'

age() { echo $(( $(date +%s) - $(stat -c %Y "$cache" 2>/dev/null || echo 0) )); }

if [ -s "$cache" ]; then jq -c . "$cache"; else echo "$placeholder"; fi
last="$(stat -c %Y "$cache" 2>/dev/null || echo 0)"
tried=0
while :; do
  # Waybar refreshes the cache every 5 minutes; step in only when nobody does (i3)
  now="$(date +%s)"
  if [ "$(age)" -gt 330 ] && [ $((now - tried)) -gt 300 ]; then
    tried="$now"
    "$HOME/.config/eww/scripts/ai-usage-refresh.sh" >/dev/null 2>&1 &
  fi
  sleep 2
  cur="$(stat -c %Y "$cache" 2>/dev/null || echo 0)"
  if [ "$cur" != "$last" ]; then
    last="$cur"
    jq -c . "$cache" 2>/dev/null
  fi
done
