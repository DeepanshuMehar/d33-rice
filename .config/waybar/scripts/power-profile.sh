#!/usr/bin/env bash
# Cycle power-profiles-daemon profile on battery icon click

CURRENT=$(powerprofilesctl get 2>/dev/null || echo "balanced")
case "$CURRENT" in
    power-saver) NEXT="balanced";    ICON="󰾅"; LABEL="Balanced" ;;
    balanced)    NEXT="performance"; ICON="󰓅"; LABEL="Performance" ;;
    *)           NEXT="power-saver"; ICON="󰌪"; LABEL="Power Saver" ;;
esac

if powerprofilesctl set "$NEXT" 2>/dev/null; then
    notify-send "$ICON  Power Profile" "Switched to $LABEL" -t 1500
else
    notify-send "Power Profile" "Failed to switch profile" -t 1500
fi
