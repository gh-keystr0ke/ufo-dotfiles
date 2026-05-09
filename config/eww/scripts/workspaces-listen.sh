#!/usr/bin/env bash

emit() {
  ~/.config/eww/scripts/workspaces.sh
}

emit

i3-msg -t subscribe -m '["workspace"]' | while read -r _; do
  emit
done
