#!/usr/bin/env bash

mask="$(xset -q | awk '/LED mask/ {print $NF}')"

case "$mask" in
  00001000) echo "RU" ;;
  *) echo "EN" ;;
esac
