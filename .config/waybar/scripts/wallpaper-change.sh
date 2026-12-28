#!/bin/bash
WALLDIR="$HOME/Pictures/wallpapers"
WP="$(find "$WALLDIR" -type f ! -name '.*' | shuf -n 1)"
awww img "$WP" --transition-type center || exit 1
python3 "$HOME/.config/hypr/scripts/wallpaper-theme.py" --wait
