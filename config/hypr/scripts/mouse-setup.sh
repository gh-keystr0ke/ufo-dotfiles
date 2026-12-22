#!/usr/bin/env bash
# Restore the onboard G502 HERO settings (needs libratbag). They live in the mouse, not in the system.
#   "DPI up" -> button 6 (BTN_FORWARD, opens the workspace overview), "DPI down" and profile switch -> off
set -euo pipefail

mouse="$(ratbagctl list | grep -m1 'G502' | cut -d: -f1)" || { echo "G502 not found" >&2; exit 1; }
rb() { ratbagctl "$mouse" "$@"; }

rb profile 1 resolution 0 dpi set 400
rb profile 1 resolution 1 dpi set 800
rb profile 1 resolution 2 dpi set 1600
rb profile 1 resolution 3 dpi set 3600
rb profile 1 resolution default set 3
# after a replug the mouse may come up in profile 2, so keep both the same
rb profile 2 resolution 0 dpi set 3600
rb profile 2 resolution default set 0
for p in 1 2; do
  rb profile "$p" button 6 action set disabled
  rb profile "$p" button 7 action set button 6
  rb profile "$p" button 8 action set disabled
done

# the mouse only picks the changes up when it loads the profile again
sleep 1; rb profile active set 2
sleep 1.5; rb profile active set 1
echo "G502 configured"
