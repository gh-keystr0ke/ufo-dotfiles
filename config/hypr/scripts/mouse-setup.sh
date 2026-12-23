#!/usr/bin/env bash
# Restore the onboard G502 HERO settings (needs libratbag). They live in the mouse, not in the system.
# Run by dotrollback; safe to run by hand at any time, whatever state the mouse is in.
#   profiles 1 and 2: identical (after a replug the mouse may come up in either), the others are off
#   every DPI stage has the same value, so no stage switch can change the speed
#   "DPI up" -> button 6 (BTN_FORWARD, opens the workspace overview), "DPI down" and profile switch -> off
set -uo pipefail

DPI=4800
RATE=500
COLOR=ffffff
PROFILES=(1 2)
STAGES=(0 1 2 3 4)

exec 9>"${XDG_RUNTIME_DIR:-/tmp}/mouse-setup.lock"
flock -w 60 9 || { echo "G502: another mouse-setup is still running" >&2; exit 1; }

command -v ratbagctl >/dev/null || { echo "G502: ratbagctl not found, install libratbag" >&2; exit 1; }

find_mouse() { timeout 15 ratbagctl list 2>/dev/null | grep -m1 'G502' | cut -d: -f1; }
rb() { timeout 15 ratbagctl "$mouse" "$@"; }
# Queue a change without writing it: one write per profile is faster and less likely to be cut off.
q() { timeout 15 ratbagctl --nocommit "$mouse" "$@"; }

apply() {
  local p s
  for p in "${PROFILES[@]}"; do
    q profile "$p" enable
    for s in "${STAGES[@]}"; do q profile "$p" resolution "$s" dpi set "$DPI"; done
    q profile "$p" rate set "$RATE"
    q profile "$p" button 5 action set special resolution-alternate
    q profile "$p" button 6 action set disabled
    q profile "$p" button 7 action set button 6
    q profile "$p" button 8 action set disabled
    q profile "$p" led 0 set mode on
    q profile "$p" led 0 set color "$COLOR"
    q profile "$p" led 1 set mode on
    q profile "$p" led 1 set color "$COLOR"
    rb profile "$p" resolution default set 0
  done
  # the mouse only picks the changes up when it loads the profile again
  sleep 1; rb profile active set 2
  sleep 1.5; rb profile active set 1
  for p in 0 3 4; do q profile "$p" disable; done
  rb profile 1 resolution active set 0
  sleep 1
}

# Exit codes of ratbagctl do not show failed writes, so read everything back.
verify() {
  local info p block ok=0
  info="$(rb info)" || return 1
  check() { grep -qE "$1" <<<"$block" || { echo "G502: profile $p: expected '$2'" >&2; ok=1; }; }
  for p in "${PROFILES[@]}"; do
    block="$(awk -v p="Profile $p:" '/^Profile /{on=index($0,p)==1} on' <<<"$info")"
    if head -1 <<<"$block" | grep -q disabled; then echo "G502: profile $p is disabled" >&2; ok=1; fi
    check "^ +0: ${DPI}dpi.*\(default\)" "${DPI}dpi"
    if grep -E '^ +[0-4]: [0-9]+dpi' <<<"$block" | grep -v '(disabled)' | grep -qv ": ${DPI}dpi"; then
      echo "G502: profile $p has a stage with another DPI" >&2; ok=1
    fi
    check "Report Rate: ${RATE}Hz" "${RATE}Hz"
    check "Button: 5 is mapped to 'resolution-alternate'" "button 5"
    check "Button: 6 is mapped to '?(none|disabled)" "button 6 off"
    check "Button: 7 is mapped to 'button 6'" "button 7 -> button 6"
    check "Button: 8 is mapped to '?(none|disabled)" "button 8 off"
    check "LED: 0, .*mode: on, color: $COLOR" "LED 0"
    check "LED: 1, .*mode: on, color: $COLOR" "LED 1"
  done
  grep -q '^Profile 1:.*(active)' <<<"$info" || { echo "G502: profile 1 is not active" >&2; ok=1; }
  return "$ok"
}

mouse="$(find_mouse)"
[ -n "$mouse" ] || { echo "G502 not found, skipped" >&2; exit 1; }

for attempt in 1 2 3; do
  if apply && verify; then
    echo "G502 configured: $DPI DPI"
    exit 0
  fi
  echo "G502: attempt $attempt failed" >&2
  sleep 2
  mouse="$(find_mouse)"
  [ -n "$mouse" ] || { echo "G502 disappeared" >&2; exit 1; }
done
echo "G502: could not apply the settings; replug the mouse and run $0 again" >&2
exit 1
