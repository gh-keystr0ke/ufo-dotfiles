#!/usr/bin/env bash
set -euo pipefail

if [ "${XDG_CURRENT_DESKTOP:-}" != "Hyprland" ] && [ -z "${HYPRLAND_INSTANCE_SIGNATURE:-}" ]; then
  echo "xremap start: no active Hyprland session; not starting" >&2
  exit 0
fi

mkdir -p "$HOME/.cache"

systemctl --user import-environment \
  HYPRLAND_INSTANCE_SIGNATURE WAYLAND_DISPLAY XDG_CURRENT_DESKTOP
systemctl --user link "$HOME/.config/xremap/xremap.service" >/dev/null
systemctl --user daemon-reload
systemctl --user restart xremap.service
