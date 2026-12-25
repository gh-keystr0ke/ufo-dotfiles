#!/usr/bin/env bash
# list            -> containers as JSON (running first)
# start|stop NAME -> run the action, then refresh the card
set -uo pipefail
case "${1:-list}" in
  list)
    if ! out="$(docker ps -a --format '{{json .}}' 2>/dev/null)"; then
      echo '{"ok":false,"running":0,"total":0,"items":[]}'; exit 0
    fi
    jq -cs '
      map({name: .Names, state: .State, image: .Image,
           up: (.State == "running"),
           bad: ((.Status | test("unhealthy")) or .State == "restarting" or .State == "dead"),
           status: (.Status
             | sub("^Up "; "") | sub("^Exited \\((?<c>\\d+)\\) "; "exit \(.c) · ")
             | sub("About an? "; "1 ") | sub("Less than a second"; "0 s")
             | sub(" \\(.*\\)$"; "")
             | sub(" seconds?"; "s") | sub(" minutes?"; "m") | sub(" hours?"; "h")
             | sub(" days?"; "d") | sub(" weeks?"; "w") | sub(" months?"; "mo"))})
      | sort_by([(.up | not), .name])
      | {ok: true, running: (map(select(.up)) | length), total: length, items: .}' <<<"$out"
    ;;
  start|stop)
    docker "$1" "$2" >/dev/null 2>&1 || notify-send "Docker" "Failed: $1 $2"
    touch "$HOME/.cache/eww/docker.kick"
    ;;
esac
