#!/usr/bin/env bash
# Glue between the note viewer window and desk-notes.py.
# The widget passes its config directory as the first argument.
dir="$1"; action="$2"; shift 2
ew() { eww -c "$dir" "$@"; }
notes="$HOME/.config/eww/scripts/desk-notes.py"
show() { local j; j="$("$notes" show "$1")" && ew update "note=$j"; }
case "$action" in
  open)   show "$1" && ew open note_view ;;
  close)  ew close note_view ;;
  toggle) "$notes" toggle "$1" "$2" "$3"; show "$1" ;;
  add)    "$notes" add "$1"; ew update "note-input="; show "$1" ;;
esac
