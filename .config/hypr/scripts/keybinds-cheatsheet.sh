#!/usr/bin/env bash
# Toggleable frosted-glass Keybinds Cheatsheet Popup (Super + K)

if pkill -x rofi 2>/dev/null; then
    exit 0
fi

THEME="$HOME/.config/rofi/theme-switcher/theme.rasi"
OVERRIDE='window { width: 560px; height: 470px; border-radius: 14px; } listview { lines: 16; } element { padding: 4px 8px; } element-text { font: "JetBrainsMono Nerd Font 10"; }'

cat <<'EOF' | rofi -dmenu -i -no-custom -p "󰌌 Keybinds (Esc / Enter / Super+K)" -theme "$THEME" -theme-str "$OVERRIDE" >/dev/null
── APPS & LAUNCHERS ──────────────────────────────
Super + Return         Terminal (kitty)
Super + E              File Manager (thunar)
Super + B              Browser (firefox)
Super + D              App Launcher (rofi)
Super + Shift + D      Music Dashboard (WS 1)
Super + G              Emoji Picker (rofi)
Super + Ctrl/Alt + V   Clipboard History (cliphist)
Super + N              Notification Center (swaync)
Super + K              Toggle This Keybinds Popup
XF86Calc / Super+Alt+C Calculator (fend)

── THEMES & WALLPAPERS ───────────────────────────
Super + Shift + T      Theme Switcher Popup
Super + Alt + T        Theme Manager GUI
Super + W              Wallpaper Picker (rofi)
Super + Shift + W      Random Wallpaper

── WINDOWS & WORKSPACES ──────────────────────────
Super + Q / C          Close Active Window
Super + F              Toggle Fullscreen
Super + V / Shift+Spc  Toggle Floating
Super + J              Toggle Split (dwindle)
Super + P              Pseudotile
Super + Arrow Keys     Move Focus
Super + Shift + Arrows Resize Window
Super + Alt + H/J/K/Down  Swap Window
Super + 1..0           Switch Workspace 1-10
Super + Shift + 1..0   Move Window to Workspace
Super + S              Toggle Scratchpad (magic)
Super + Alt + S        Move Window to Scratchpad
Super + Scroll         Cycle Workspaces

── SCREENSHOTS & OCR ─────────────────────────────
Print / Super+Shift+S  Region Screenshot (clipboard)
Super + Print          Fullscreen Screenshot (save)
Super + T              OCR Text Extractor (clipboard)

── SYSTEM & ZOOM ─────────────────────────────────
Super + X / Shift + E  Power Menu (wlogout)
Super + F11            Toggle hyprpower (pause effects)
Super + Alt + L        Lock Screen (hyprlock)
Super + Alt + R        Reload Waybar & SwayNC
Super + Ctrl + B       Toggle Waybar
Super + M              Exit Hyprland
Super + Z / KP+ / -    Screen Zoom In/Out
EOF
