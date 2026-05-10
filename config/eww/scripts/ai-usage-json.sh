#!/usr/bin/env bash

claude="$(claude-usage --browser firefox --waybar --format '{5h_pct} {7d_pct}' 2>/dev/null | jq -r '.text // "0 0"')"
codex="$(codex-usage --browser firefox --waybar --format '{5h_pct} {7d_pct}' 2>/dev/null | jq -r '.text // "0 0"')"

c5="$(echo "$claude" | awk '{print $1+0}')"
c7="$(echo "$claude" | awk '{print $2+0}')"
x5="$(echo "$codex" | awk '{print $1+0}')"
x7="$(echo "$codex" | awk '{print $2+0}')"

px() {
  awk -v p="$1" 'BEGIN {
if (p < 0) p = 0;
if (p > 100) p = 100;

# Track width is 144px.
# 0% means empty/available, so show full green bar.
# Non-zero tiny values get at least 8px, otherwise rounded bars look broken.
if (p == 0) {
printf "144";
} else {
w = int(p * 1.44);
if (w < 8) w = 8;
printf "%d", w;
}
}'
}

result="$(jq -nc \
  --argjson c5 "$c5" \
  --argjson c7 "$c7" \
  --argjson x5 "$x5" \
  --argjson x7 "$x7" \
  --argjson c5px "$(px "$c5")" \
  --argjson c7px "$(px "$c7")" \
  --argjson x5px "$(px "$x5")" \
  --argjson x7px "$(px "$x7")" \
  '{
    ts: now,
    claude:{five:$c5, seven:$c7, five_px:$c5px, seven_px:$c7px},
    codex:{five:$x5, seven:$x7, five_px:$x5px, seven_px:$x7px}
  }')"

mkdir -p "$HOME/.cache/eww"
echo "$result" >> "$HOME/.cache/eww/ai-usage-history.jsonl"

tail -n 288 "$HOME/.cache/eww/ai-usage-history.jsonl" > "$HOME/.cache/eww/ai-usage-history.jsonl.tmp"
mv "$HOME/.cache/eww/ai-usage-history.jsonl.tmp" "$HOME/.cache/eww/ai-usage-history.jsonl"

echo "$result"

"$HOME/.config/eww/scripts/ai-usage-chart.sh" claude five >/dev/null 2>&1
"$HOME/.config/eww/scripts/ai-usage-chart.sh" claude seven >/dev/null 2>&1
"$HOME/.config/eww/scripts/ai-usage-chart.sh" codex five >/dev/null 2>&1
"$HOME/.config/eww/scripts/ai-usage-chart.sh" codex seven >/dev/null 2>&1
