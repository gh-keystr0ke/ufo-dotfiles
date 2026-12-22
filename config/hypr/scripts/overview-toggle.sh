#!/usr/bin/env bash
# Show or hide the workspace overview; start its daemon if it is not running.
sig="${HYPRLAND_INSTANCE_SIGNATURE: -12}"
pid="$(cat "$XDG_RUNTIME_DIR/hypr-overview-$sig.pid" 2>/dev/null)"
if [[ "$pid" =~ ^[0-9]+$ ]] && grep -qz 'overview\.py' "/proc/$pid/cmdline" 2>/dev/null; then
  exec kill -USR1 "$pid"
fi
exec "$HOME/.config/hypr/scripts/overview.py" --show
