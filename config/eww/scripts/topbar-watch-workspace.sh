#!/usr/bin/env bash
set -euo pipefail

lock_file="${XDG_RUNTIME_DIR:-/tmp}/eww-topbar-workspace.lock"
apply="$HOME/.config/eww/scripts/topbar-apply.sh"

exec 9>"$lock_file"
flock -n 9 || exit 0

"$apply" || true

i3-msg -t subscribe -m '["workspace"]' | while IFS= read -r _; do
  "$apply" || true
done
