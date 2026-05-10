#!/usr/bin/env bash
set -euo pipefail

cache="$HOME/.cache/eww/cpu.stat"
mkdir -p "$HOME/.cache/eww"

read -r _ user nice system idle iowait irq softirq steal _ < /proc/stat

idle_all=$((idle + iowait))
non_idle=$((user + nice + system + irq + softirq + steal))
total=$((idle_all + non_idle))

cpu_pct=0

if [ -f "$cache" ]; then
  read -r prev_total prev_idle < "$cache"

  total_delta=$((total - prev_total))
  idle_delta=$((idle_all - prev_idle))

  if [ "$total_delta" -gt 0 ]; then
    cpu_pct=$(( (100 * (total_delta - idle_delta)) / total_delta ))
  fi
fi

echo "$total $idle_all" > "$cache"

mem_total_kb="$(awk "/MemTotal/ {print \$2}" /proc/meminfo)"
mem_avail_kb="$(awk "/MemAvailable/ {print \$2}" /proc/meminfo)"
mem_used_kb=$((mem_total_kb - mem_avail_kb))
ram_pct=$((100 * mem_used_kb / mem_total_kb))

ram_used_gb="$(awk -v kb="$mem_used_kb" "BEGIN {printf \"%.1f\", kb/1024/1024}")"
ram_total_gb="$(awk -v kb="$mem_total_kb" "BEGIN {printf \"%.1f\", kb/1024/1024}")"

disk_pct="$(df -P "$HOME" | awk "NR==2 {gsub(/%/, \"\", \$5); print \$5}")"
load="$(cut -d " " -f1-3 /proc/loadavg)"
uptime_pretty="$(uptime -p | sed "s/up //")"

temp="--"
if command -v sensors >/dev/null 2>&1; then
  temp="$(sensors 2>/dev/null | awk "/Tctl|Package id 0|CPU/ {gsub(/[+°C]/, \"\", \$2); print int(\$2) \"°C\"; exit}")"
fi

px() {
  awk -v p="$1" 'BEGIN {
if (p < 0) p = 0;
if (p > 100) p = 100;

if (p == 0) {
printf "0";
} else {
w = int(p * 0.68);
if (w < 8) w = 8;
printf "%d", w;
}
}'
}

jq -nc \
  --argjson cpu_pct "$cpu_pct" \
  --argjson ram_pct "$ram_pct" \
  --argjson disk_pct "$disk_pct" \
  --argjson cpu_px "$(px "$cpu_pct")" \
  --argjson ram_px "$(px "$ram_pct")" \
  --arg ram_used_gb "$ram_used_gb" \
  --arg ram_total_gb "$ram_total_gb" \
  --arg load "$load" \
  --arg uptime "$uptime_pretty" \
  --arg temp "$temp" \
  "{
    cpu_pct: \$cpu_pct,
    ram_pct: \$ram_pct,
    disk_pct: \$disk_pct,
    cpu_px: \$cpu_px,
    ram_px: \$ram_px,
    ram_used_gb: \$ram_used_gb,
    ram_total_gb: \$ram_total_gb,
    load: \$load,
    uptime: \$uptime,
    temp: \$temp
  }"
