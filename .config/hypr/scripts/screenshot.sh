#!/usr/bin/env bash
# Clean screenshot & OCR helper using grim + slurp (prevents stuck overlays)

set -u
MODE="${1:-region}"
OUT_DIR="$HOME/Pictures/Screenshots"
mkdir -p "$OUT_DIR"

# Always clear any leftover selection/freeze overlay first
pkill -x slurp 2>/dev/null || true
pkill -x hyprpicker 2>/dev/null || true

SLURP_ARGS=(-d -w 2 -b '#00000066' -c '#FFD700FF' -s '#FFD70018')
export XCURSOR_THEME="${XCURSOR_THEME:-breeze_cursors}"
export XCURSOR_SIZE=24

case "$MODE" in
    region)
        GEOM=$(slurp "${SLURP_ARGS[@]}") || exit 0
        [ -z "$GEOM" ] && exit 0
        grim -g "$GEOM" - | wl-copy && notify-send "Screenshot" "Region copied to clipboard" -t 1500
        ;;
    full)
        FILE="$OUT_DIR/screenshot_$(date +%Y-%m-%d_%H-%M-%S).png"
        grim "$FILE" && wl-copy < "$FILE" && notify-send "Screenshot" "Saved & copied: $(basename "$FILE")" -t 1800
        ;;
    ocr)
        GEOM=$(slurp "${SLURP_ARGS[@]}") || exit 0
        [ -z "$GEOM" ] && exit 0
        TEXT=$(grim -g "$GEOM" - | tesseract stdin stdout 2>/dev/null)
        if [ -n "$TEXT" ]; then
            printf '%s' "$TEXT" | wl-copy
            notify-send "OCR" "Text copied to clipboard" -t 1500
        else
            notify-send "OCR" "No text detected" -t 1500
        fi
        ;;
    cancel)
        pkill -x slurp 2>/dev/null || true
        pkill -x hyprpicker 2>/dev/null || true
        ;;
esac
