#!/usr/bin/env bash
# Signal 9 handles clicks. Waybar also refreshes after external profile changes.
set -eu
session=(--env "HYPRLAND_INSTANCE_SIGNATURE=${HYPRLAND_INSTANCE_SIGNATURE:?}" -u "$UID")
state="${XDG_RUNTIME_DIR:?}/night-mode-temp"
temp=${NIGHT_MODE_TEMP:-6500}
if [[ -r $state ]]; then read -r temp < "$state" || :; fi
[[ $temp =~ ^[0-9]+$ ]] || temp=6500

running=false
active=false
if pgrep "${session[@]}" -x hyprsunset >/dev/null; then
    running=true
    active=true
    profile=$(hyprctl hyprsunset profile 2>/dev/null) || profile=
    if [[ $profile =~ Temperature:[[:space:]]*([0-9]+) ]]; then temp=${BASH_REMATCH[1]}; fi
    if [[ $profile =~ Identity:[[:space:]]*(true|1) ]]; then active=false; fi
fi

case "${1:-status}" in
    toggle)
        if "$active"; then
            printf '%s\n' "$temp" > "$state"
            pkill -TERM "${session[@]}" -x hyprsunset || :
            for _ in {1..10}; do
                pgrep "${session[@]}" -x hyprsunset >/dev/null || break
                sleep .02
            done
        elif "$running"; then
            hyprctl hyprsunset temperature "$temp" >/dev/null
        else
            setsid -f hyprsunset -t "$temp" >/dev/null 2>&1
        fi ;;
    cycle)
        case "$temp" in 6500) temp=4800 ;; 4800) temp=3800 ;; *) temp=6500 ;; esac
        if "$running"; then
            hyprctl hyprsunset temperature "$temp" >/dev/null
        else
            setsid -f hyprsunset -t "$temp" >/dev/null 2>&1
        fi
        printf '%s\n' "$temp" > "$state"
        notify-send "󰖔  Night Mode" "Temperature set to ${temp}K" -t 1200 || : ;;
    status)
        if "$active"; then
            printf '{"text":"󰖔","tooltip":"Night Mode: ON (%sK)\\nLeft-click: Toggle  •  Right-click: Cycle temp","class":"on"}\n' "$temp"
        else
            printf '{"text":"󰖙","tooltip":"Night Mode: OFF (%sK)\\nLeft-click: Toggle  •  Right-click: Cycle temp","class":"off"}\n' "$temp"
        fi
        exit ;;
    *) exit 2 ;;
esac
if ! "$running"; then
    for _ in {1..10}; do
        pgrep "${session[@]}" -x hyprsunset >/dev/null && break
        sleep .02
    done
fi
pkill -RTMIN+9 "${session[@]}" -x waybar || :
