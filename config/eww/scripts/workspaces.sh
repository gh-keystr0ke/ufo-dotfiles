#!/usr/bin/env bash

i3-msg -t get_workspaces | jq -c '
  map({
    name: .name,
    focused: .focused,
    urgent: .urgent
  })
'
