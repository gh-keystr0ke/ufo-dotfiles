#!/usr/bin/env bash
curl -s --max-time 3 'https://wttr.in/Paphos?format=%t' || echo "--"
