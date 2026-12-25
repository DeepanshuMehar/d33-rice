#!/usr/bin/env bash
# Toggle or cycle hyprsunset night mode and report JSON state for Waybar (signal 9)

TEMP_FILE="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/night-mode-temp"
TEMP=$(cat "$TEMP_FILE" 2>/dev/null || echo "${NIGHT_MODE_TEMP:-6500}")

case "${1:-}" in
    toggle)
        if pgrep -x hyprsunset >/dev/null 2>&1; then
            pkill -x hyprsunset 2>/dev/null || true
        else
            setsid -f hyprsunset -t "$TEMP" >/dev/null 2>&1
        fi
        sleep 0.1
        pkill -RTMIN+9 -x waybar 2>/dev/null || true
        exit 0
        ;;
    cycle)
        case "$TEMP" in
            6500) NEXT=4800 ;;
            4800) NEXT=3800 ;;
            *)    NEXT=6500 ;;
        esac
        echo "$NEXT" > "$TEMP_FILE"
        pkill -x hyprsunset 2>/dev/null || true
        sleep 0.1
        setsid -f hyprsunset -t "$NEXT" >/dev/null 2>&1
        notify-send "󰖔  Night Mode" "Temperature set to ${NEXT}K" -t 1200
        sleep 0.1
        pkill -RTMIN+9 -x waybar 2>/dev/null || true
        exit 0
        ;;
esac

if pgrep -x hyprsunset >/dev/null 2>&1; then
    printf '{"text":"󰖔","tooltip":"Night Mode: ON (%sK)\\nLeft-click: Toggle  •  Right-click: Cycle temp","class":"on"}\n' "$TEMP"
else
    printf '{"text":"󰖙","tooltip":"Night Mode: OFF (%sK)\\nLeft-click: Toggle  •  Right-click: Cycle temp","class":"off"}\n' "$TEMP"
fi
