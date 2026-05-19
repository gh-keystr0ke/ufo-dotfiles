#!/usr/bin/env bash

eww kill >/dev/null 2>&1
sleep 0.3
eww daemon
sleep 0.3
eww open topbar
~/.config/eww/scripts/topbar-apply.sh >/dev/null 2>&1 || true
