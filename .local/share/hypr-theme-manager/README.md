# Hypr Theme Manager

Lightweight GTK4 + Libadwaita theme studio for Arch Linux + Hyprland (`0.57.2` native Lua).

## Project Location & Launch

- Source: `~/.local/share/hypr-theme-manager/`
- Launcher script: `~/.local/bin/hypr-theme-manager`
- Desktop entry: `~/.local/share/applications/hypr-theme-manager.desktop` (appears in Rofi App Launcher as **Hypr Theme Manager**)
- CLI flags:
  - `hypr-theme-manager --inspect` — print inspected Hyprland version, blur variants, and detected targets
  - `hypr-theme-manager --apply-profile <id> [--dry-run]` — validate and apply a saved profile
  - `hypr-theme-manager --restore` — restore the previous theme backup

## Installation / Prerequisites (Already Installed on This Machine)

- Python 3 + `python-gobject` (`Gtk 4.0`, `Adw 1`)
- `hyprland` (`0.57.2`), `lua` (`luac`), `waybar`, `swaync`, `rofi`, `kitty`, `thunar`, `wlogout`
- Optional font: `ttf-inter` / `inter-font` (falls back cleanly to `Adwaita Sans` + `JetBrainsMono Nerd Font Propo` when Inter/Geist are absent).

## Compatibility & Compositor Limitations

1. **Global Blur Variant**: Hyprland `decoration.blur.variant` (`acrylic` = `8`, `kawase` = `0`) and `passes` are global compositor properties. Individual targets can enable/disable blur (`hl.layer_rule` / `hl.window_rule`) but cannot run two different Hyprland shader variants simultaneously.
2. **Shared Rofi Layer Namespace**: `rofi_launcher`, `rofi_emoji`, `rofi_cliphist`, and `rofi_wallpaper` all map to Hyprland layer namespace `^rofi$`. Their `.rasi` themes, colors, gradients, borders, and corner radii are independent, while compositor blur on/off is shared across `^rofi$`.
3. **Kitty Terminal**: Kitty does not support multi-stop CSS background gradients or directional edge illumination; gradients fall back to tinted opacity + accent borders.
4. **Thunar (GTK3)**: `theme-manager.css` is scoped to `.thunar` selectors in `~/.config/gtk-3.0/gtk.css` without touching `@import 'colors.css';`. Already-open Thunar windows must be closed and reopened to pick up GTK3 CSS edits.
5. **Simulated Preview**: The in-app preview panel uses GTK4 widgets to illustrate pending settings safely without modifying desktop files. True Hyprland Acrylic edge refraction and background diffusion appear only after clicking **Apply Theme**.
6. **Wallpaper Integration**: `~/.config/hypr/scripts/wallpaper-theme.py` checks `~/.config/hypr-theme-manager/state.json` and preserves your applied Theme Manager styles unless **Adaptive Wallpaper Tint** is enabled.
