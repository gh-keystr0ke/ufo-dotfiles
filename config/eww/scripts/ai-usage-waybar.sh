#!/usr/bin/env bash
# Waybar custom module: refreshes the cache and prints a status icon.
json="$("$HOME/.config/eww/scripts/ai-usage-refresh.sh")"
[ -n "$json" ] || { echo '{"text":"󰚩","class":"unknown","tooltip":"AI usage: no data"}'; exit 0; }
echo "$json" | jq -c '
  def row(p): if p.kind == "count"
    then "\(p.name): \(p.five) requests in 5h · \(p.seven) in 7d"
    else "\(p.name): 5h \(p.five)% (\(p.reset5)) · 7d \(p.seven)% (\(p.reset7))\(if p.stale then " ⚠" else "" end)" end;
  {
    text: "󰚩",
    class: (if .max >= 85 then "crit" elif .max >= 60 then "warn" else "ok" end),
    tooltip: ([row(.claude), row(.codex), row(.gemini)] | join("\n")) + "\nupdated \(.updated)",
    percentage: .max
  }'
