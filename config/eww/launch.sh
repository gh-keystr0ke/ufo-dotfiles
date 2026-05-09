#!/usr/bin/env bash

/usr/local/bin/eww kill >/dev/null 2>&1
sleep 0.3
/usr/local/bin/eww daemon
sleep 0.3
/usr/local/bin/eww open topbar
