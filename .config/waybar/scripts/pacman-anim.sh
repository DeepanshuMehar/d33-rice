#!/usr/bin/env bash
# Trigger the live-Waybar Pac-Man overlay (no screenshots, no Waybar restarts)

unset GTK3_MODULES
LOCK_FILE="/run/user/$(id -u)/waybar-pacman.lock"

if [ -f "$LOCK_FILE" ] && kill -0 "$(cat "$LOCK_FILE" 2>/dev/null)" 2>/dev/null; then
    exit 0
fi
echo $$ > "$LOCK_FILE"
trap 'rm -f "$LOCK_FILE"' EXIT

python3 "$HOME/.config/waybar/scripts/pacman-overlay.py"
