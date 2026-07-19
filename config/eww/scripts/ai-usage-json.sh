#!/usr/bin/env bash

result="$(/home/ks/.config/eww/scripts/ai-usage.py)"

mkdir -p "$HOME/.cache/eww"
echo "$result" >> "$HOME/.cache/eww/ai-usage-history.jsonl"

tail -n 288 "$HOME/.cache/eww/ai-usage-history.jsonl" > "$HOME/.cache/eww/ai-usage-history.jsonl.tmp"
mv "$HOME/.cache/eww/ai-usage-history.jsonl.tmp" "$HOME/.cache/eww/ai-usage-history.jsonl"

echo "$result"

"$HOME/.config/eww/scripts/ai-usage-chart.sh" claude five >/dev/null 2>&1
"$HOME/.config/eww/scripts/ai-usage-chart.sh" claude seven >/dev/null 2>&1
"$HOME/.config/eww/scripts/ai-usage-chart.sh" codex five >/dev/null 2>&1
"$HOME/.config/eww/scripts/ai-usage-chart.sh" codex seven >/dev/null 2>&1
"$HOME/.config/eww/scripts/ai-usage-chart.sh" gemini five >/dev/null 2>&1
"$HOME/.config/eww/scripts/ai-usage-chart.sh" gemini seven >/dev/null 2>&1
exit 0
