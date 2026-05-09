#!/usr/bin/env bash

last=""

emit_if_changed() {
  current="$("$HOME/.config/eww/scripts/layout.sh")"

  if [ "$current" != "$last" ]; then
    echo "$current"
    last="$current"
  fi
}

emit_if_changed

xinput test-xi2 --root | while read -r line; do
  case "$line" in
    *RawKeyPress*|*RawKeyRelease*|*KeyPress*|*KeyRelease*)
      emit_if_changed
      ;;
  esac
done
