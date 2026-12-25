# Hypr Theme Manager — Profile Format (`schema_version: "1.0.0"`)

Profiles are stored as UTF-8 JSON files under `~/.config/hypr-theme-manager/profiles/<id>.json`.
Active desktop state is stored in `~/.config/hypr-theme-manager/state.json`.

## Top-Level Schema (`1.0.0`)

```json
{
  "schema_version": "1.0.0",
  "id": "mixed-optical-showcase",
  "name": "Mixed Optical Showcase",
  "description": "Human-readable description",
  "updated_at": "2026-12-25T16:54:00+00:00",
  "adaptive_wallpaper_tint": false,
  "global_style": { ...ThemeStyleSettings... },
  "targets": {
    "waybar": { "mode": "custom", "style": { ...ThemeStyleSettings... } },
    "rofi_launcher": { "mode": "follow_global", "style": { ... } },
    "kitty": { "mode": "keep_existing", "style": { ... } }
  }
}
```

## `ThemeStyleSettings` Fields

- `preset`: One of `flat_transparency`, `tinted_glass`, `clear_glass`, `liquid_glass`, `liquid_glass_gradient`, `iridescent_glass`.
- `tint_color`: `#RRGGBB` hex surface tint.
- `background_opacity`: Float `0.05`–`0.96`.
- `blur_strength`: Float `0.0`–`1.0` (`0.0` disables blur for that surface/target).
- `border_opacity`: Float `0.0`–`0.85`.
- `corner_radius`: Integer `0`–`24` (px).
- `shadow_strength`: Float `0.0`–`1.0`.
- `accent_color`: `#RRGGBB` hex accent.
- `gradient_stops`: List of 2 or 3 `#RRGGBB` hex colors (used by `liquid_glass_gradient`).
- `gradient_direction`: One of `135deg`, `180deg`, `90deg`, `45deg`.
- `iridescent_palette`: One of `cyan_violet`, `violet_amber`, `cyan_amber`.
- `lightweight_mode`: Boolean; forces single-pass Kawase (or no blur) and static CSS gradients without Acrylic refraction.

## `TargetConfig.mode` Values

- `follow_global`: Inherits `global_style`.
- `custom`: Uses per-target `style` overrides.
- `keep_existing`: Leaves that target's existing files and Hyprland rules untouched.
