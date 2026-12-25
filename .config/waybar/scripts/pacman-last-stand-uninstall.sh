#!/usr/bin/env bash
# Roll back / uninstall THE LAST STAND Waybar Pac-Man Easter egg

set -e
BACKUP_DIR="$HOME/.config/waybar/pacman-backups"

pkill -f pacman-overlay.py 2>/dev/null || true
rm -f "/run/user/$(id -u)/waybar-pacman.lock" "/run/user/$(id -u)/waybar-pacman.sock" "/run/user/$(id -u)"/waybar-mod-*.png

if [ -d "$BACKUP_DIR" ]; then
    [ -f "$BACKUP_DIR/config.jsonc" ] && cp -a "$BACKUP_DIR/config.jsonc" "$HOME/.config/waybar/config.jsonc"
    [ -f "$BACKUP_DIR/waybar_pacman.c" ] && cp -a "$BACKUP_DIR/waybar_pacman.c" "$HOME/.config/waybar/scripts/waybar_pacman.c"
    [ -f "$BACKUP_DIR/pacman-overlay.py" ] && cp -a "$BACKUP_DIR/pacman-overlay.py" "$HOME/.config/waybar/scripts/pacman-overlay.py"
    [ -f "$BACKUP_DIR/pacman-anim.sh" ] && cp -a "$BACKUP_DIR/pacman-anim.sh" "$HOME/.config/waybar/scripts/pacman-anim.sh"
    echo "Restored backed-up files from $BACKUP_DIR."
else
    rm -f "$HOME/.config/waybar/pacman-last-stand.conf" \
          "$HOME/.config/waybar/scripts/libwaybar_pacman.so" \
          "$HOME/.config/waybar/scripts/waybar_pacman.c" \
          "$HOME/.config/waybar/scripts/pacman-overlay.py" \
          "$HOME/.config/waybar/scripts/pacman-anim.sh"
    echo "Removed Last Stand files."
fi

pkill -x waybar 2>/dev/null || true
sleep 0.3
setsid -f waybar >/dev/null 2>&1
echo "Waybar restarted."
