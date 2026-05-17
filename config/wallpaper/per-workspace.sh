#!/usr/bin/env bash
set -euo pipefail

dir="$HOME/Pictures/backgrounds"
exts=(jpg jpeg png webp)
pidfile="$HOME/.cache/per-workspace-wallpaper.pid"

mkdir -p "$(dirname "$pidfile")"

if [ -f "$pidfile" ]; then
  old="$(cat "$pidfile" 2>/dev/null || true)"
  if [ -n "$old" ] && [ "$old" != "$$" ] && kill -0 "$old" 2>/dev/null; then
    kill "$old" 2>/dev/null || true
    for _ in 1 2 3 4 5 6 7 8 9 10; do
      kill -0 "$old" 2>/dev/null || break
      sleep 0.1
    done
  fi
fi
echo $$ > "$pidfile"
trap 'rm -f "$pidfile"' EXIT

file_for_num() {
  local num="$1"
  for ext in "${exts[@]}"; do
    local f="$dir/$num.$ext"
    if [ -f "$f" ]; then
      printf '%s\n' "$f"
      return 0
    fi
  done
  return 1
}

available_nums() {
  local file base name ext e
  for file in "$dir"/*; do
    [ -f "$file" ] || continue
    base="${file##*/}"
    name="${base%.*}"
    ext="${base##*.}"
    [[ "$name" =~ ^[0-9]+$ ]] || continue
    for e in "${exts[@]}"; do
      if [ "$ext" = "$e" ]; then
        printf '%s\n' "$name"
        break
      fi
    done
  done | sort -nu
}

pick_for_num() {
  local num="$1"
  local f
  if f="$(file_for_num "$num")"; then
    printf '%s\n' "$f"
    return 0
  fi
  local nums=()
  while IFS= read -r n; do
    nums+=("$n")
  done < <(available_nums)
  local count="${#nums[@]}"
  [ "$count" -gt 0 ] || return 1
  local idx=$(( (num - 1) % count ))
  [ "$idx" -ge 0 ] || idx=$(( idx + count ))
  file_for_num "${nums[$idx]}"
}

apply_for_num() {
  local num="${1:-}"
  [ -n "$num" ] && [ "$num" != "-1" ] || return 0
  local f
  if f="$(pick_for_num "$num")"; then
    nitrogen --set-zoom-fill --save "$f" >/dev/null 2>&1 || \
      nitrogen --set-scaled --save "$f" >/dev/null 2>&1 || true
  fi
}

apply_for_num "$(i3-msg -t get_workspaces | jq -r '.[] | select(.focused) | .num // -1')"

i3-msg -t subscribe -m '["workspace"]' \
  | jq --unbuffered -r 'select(.change == "focus") | (.current.num // -1)' \
  | while IFS= read -r num; do
      apply_for_num "$num"
    done
