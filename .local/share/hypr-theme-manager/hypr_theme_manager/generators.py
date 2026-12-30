"""Target-specific configuration generators for Hypr Theme Manager."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .inspector import SystemInfo
from .models import IRIDESCENT_PALETTES, ThemeProfile, ThemeStyleSettings, clamp


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rgba_css(hex_color: str, alpha: float) -> str:
    r, g, b = hex_to_rgb(hex_color)
    a = round(clamp(alpha, 0.0, 1.0), 3)
    return f"rgba({r}, {g}, {b}, {a})"


def hex_alpha_rofi(hex_color: str, alpha: float) -> str:
    r, g, b = hex_to_rgb(hex_color)
    a_byte = int(round(clamp(alpha, 0.0, 1.0) * 255))
    return f"#{r:02X}{g:02X}{b:02X}{a_byte:02X}"


def hex_alpha_hypr(hex_color: str, alpha: float) -> str:
    r, g, b = hex_to_rgb(hex_color)
    a_byte = int(round(clamp(alpha, 0.0, 1.0) * 255))
    return f"rgba({r:02x}{g:02x}{b:02x}{a_byte:02x})"


def _luminance(hex_color: str) -> float:
    r, g, b = hex_to_rgb(hex_color)
    return 0.299 * r + 0.587 * g + 0.114 * b


def _text_palette(style: ThemeStyleSettings) -> tuple[str, str, str]:
    """Return (fg_primary, fg_muted, fg_hover) preserving opaque crisp text."""
    # High-opacity light tint uses dark ink; transparent or dark tint uses crisp light ink
    if style.background_opacity >= 0.45 and _luminance(style.tint_color) > 150:
        return "#12151c", "#4c5566", "#000000"
    return "#eceff4", "#9ca6b5", "#ffffff"


def _gradient_css(style: ThemeStyleSettings, overlay_alpha: float) -> str:
    if style.preset != "liquid_glass_gradient":
        return "none"
    stops = style.gradient_stops[:3]
    if len(stops) == 2:
        c0 = rgba_css(stops[0], overlay_alpha)
        c1 = rgba_css(stops[1], overlay_alpha)
        return f"linear-gradient({style.gradient_direction}, {c0} 0%, {c1} 100%)"
    c0 = rgba_css(stops[0], overlay_alpha)
    c1 = rgba_css(stops[1], overlay_alpha * 0.85)
    c2 = rgba_css(stops[2], overlay_alpha)
    return f"linear-gradient({style.gradient_direction}, {c0} 0%, {c1} 50%, {c2} 100%)"


def _edge_colors_css(style: ThemeStyleSettings) -> tuple[str, str, str]:
    """Return (top, side, bottom) border colors matching the selected preset."""
    bo = style.border_opacity
    if style.preset == "iridescent_glass":
        c1, c2, c3 = IRIDESCENT_PALETTES[style.iridescent_palette]
        return (
            rgba_css(c1, clamp(bo + 0.08, 0.08, 0.75)),
            rgba_css(c2, clamp(bo, 0.06, 0.65)),
            rgba_css(c3, clamp(bo * 0.7, 0.05, 0.55)),
        )
    if style.preset == "flat_transparency":
        edge = rgba_css("#ffffff", clamp(bo * 0.75, 0.04, 0.45))
        return edge, edge, edge
    if style.preset == "clear_glass":
        return (
            rgba_css("#ffffff", clamp(bo + 0.12, 0.08, 0.60)),
            rgba_css("#ffffff", clamp(bo * 0.65, 0.04, 0.40)),
            rgba_css("#ffffff", clamp(bo * 0.35, 0.03, 0.25)),
        )
    # tinted_glass, liquid_glass, liquid_glass_gradient
    return (
        rgba_css("#ffffff", clamp(bo, 0.06, 0.50)),
        rgba_css("#ffffff", clamp(bo * 0.48, 0.03, 0.30)),
        rgba_css("#ffffff", clamp(bo * 0.26, 0.02, 0.18)),
    )


def _iridescent_edge_gradient_css(style: ThemeStyleSettings) -> str:
    if style.preset == "iridescent_glass":
        c1, c2, c3 = IRIDESCENT_PALETTES[style.iridescent_palette]
        return (
            f"linear-gradient(125deg, {rgba_css(c1, 0.10)} 0%, "
            f"{rgba_css(c2, 0.05)} 50%, {rgba_css(c3, 0.09)} 100%)"
        )
    return _gradient_css(style, clamp(style.background_opacity + 0.12, 0.18, 0.48))


@dataclass
class PlannedWrite:
    """Represents a single deterministic file write or managed include update."""

    path: Path
    content: str
    description: str


def _ensure_line_in_file(path: Path, line: str, existing_text: str | None = None) -> str:
    text = existing_text if existing_text is not None else (path.read_text(encoding="utf-8") if path.exists() else "")
    lines = text.splitlines()
    if any(l.strip() == line.strip() for l in lines):
        return text if text.endswith("\n") else text + "\n"
    if lines and lines[-1].strip() != "":
        lines.append("")
    lines.append(line)
    return "\n".join(lines) + "\n"


def generate_hyprland(profile: ThemeProfile, sysinfo: SystemInfo) -> list[PlannedWrite]:
    """Generate ~/.config/hypr/theme_manager.lua and safely hook it in hyprland.lua."""
    g = profile.global_style
    use_acrylic = (
        sysinfo.supports_acrylic
        and not g.lightweight_mode
        and g.preset in ("clear_glass", "liquid_glass", "liquid_glass_gradient", "iridescent_glass")
        and g.blur_strength > 0.05
    )
    any_blur = g.blur_strength > 0.05
    for tid in sysinfo.targets:
        eff = profile.effective_style(tid)
        if eff is not None and eff.blur_strength > 0.05:
            any_blur = True
            if (
                sysinfo.supports_acrylic
                and not eff.lightweight_mode
                and eff.preset in ("clear_glass", "liquid_glass", "liquid_glass_gradient", "iridescent_glass")
            ):
                use_acrylic = True

    blur_size = max(1, min(8, round(2 + g.blur_strength * 4)))
    blur_passes = 1  # single-pass default for i5-10310U / Intel UHD efficiency
    refraction = round(clamp(g.blur_strength * 14.0, 4.0, 14.0), 1)
    aberration = 0.006 if g.preset == "iridescent_glass" else 0.003
    clarity = round(clamp(0.92 - g.blur_strength * 0.12, 0.78, 0.94), 2)
    tint_hypr = hex_alpha_hypr(g.tint_color, 0.08)

    shadow_enabled = g.shadow_strength > 0.04
    shadow_range = max(2, min(10, round(2 + g.shadow_strength * 8)))
    shadow_alpha = clamp(0.10 + g.shadow_strength * 0.35, 0.08, 0.48)

    lines = [
        "-- Managed by Hypr Theme Manager (do not edit manually; regenerated on Apply Theme)",
        "hl.config({",
        "  decoration = {",
        f"    rounding = {g.corner_radius},",
        "    shadow = {",
        f"      enabled = {'true' if shadow_enabled else 'false'},",
        f"      range = {shadow_range},",
        "      render_power = 3,",
        f'      color = "{hex_alpha_hypr("#000000", shadow_alpha)}",',
        "    },",
        "    blur = {",
        f"      enabled = {'true' if any_blur else 'false'},",
        f"      variant = {8 if use_acrylic else 0},",
        f"      size = {blur_size},",
        f"      passes = {blur_passes},",
        "      new_optimizations = true,",
        "      ignore_opacity = true,",
        "      xray = false,",
        f"      brightness = {0.98 if g.preset != 'tinted_glass' else 0.94},",
        "      contrast = 0.98,",
        "      vibrancy = 0.16,",
        "      vibrancy_darkness = 0.10,",
        f"      noise = {0.005 if use_acrylic else 0.0},",
        "      popups = false,",
        "      special = false,",
    ]
    if use_acrylic:
        lines.extend([
            "      acrylic = {",
            f"        refraction = {refraction},",
            "        bulb = 20,",
            f"        clarity = {clarity},",
            f"        aberration = {aberration},",
            f'        tint = "{tint_hypr}",',
            "      },",
        ])
    lines.extend([
        "    },",
        "  },",
        "})",
        "",
    ])

    # Waybar layer rule
    wb_eff = profile.effective_style("waybar")
    if wb_eff is not None:
        wb_blur = "true" if wb_eff.blur_strength > 0.05 else "false"
        lines.append(
            f'hl.layer_rule({{ name = "tm-waybar", match = {{ namespace = "^waybar$" }}, blur = {wb_blur}, ignore_alpha = 0.08 }})'
        )

    # Shared ^rofi$ namespace rule across all Rofi modes
    rofi_styles = [
        profile.effective_style(tid)
        for tid in ("rofi_launcher", "rofi_emoji", "rofi_cliphist", "rofi_wallpaper")
        if tid in sysinfo.targets and sysinfo.targets[tid].installed
    ]
    active_rofi_styles = [s for s in rofi_styles if s is not None]
    if active_rofi_styles:
        rofi_blur = "true" if any(s.blur_strength > 0.05 for s in active_rofi_styles) else "false"
        lines.append(
            f'hl.layer_rule({{ name = "tm-rofi", match = {{ namespace = "^rofi$" }}, blur = {rofi_blur}, ignore_alpha = 0.10, animation = "slide top" }})'
        )

    # SwayNC layer rules
    sw_eff = profile.effective_style("swaync")
    if sw_eff is not None:
        sw_blur = "true" if sw_eff.blur_strength > 0.05 else "false"
        lines.append(
            f'hl.layer_rule({{ name = "tm-swaync-notif", match = {{ namespace = "^swaync-notification-window$" }}, blur = {sw_blur}, ignore_alpha = 0.10, animation = "fade" }})'
        )
        lines.append(
            f'hl.layer_rule({{ name = "tm-swaync-cc", match = {{ namespace = "^swaync-control-center$" }}, blur = {sw_blur}, ignore_alpha = 0.10, animation = "fade" }})'
        )

    # wlogout layer rule
    wl_eff = profile.effective_style("wlogout")
    if wl_eff is not None:
        wl_blur = "true" if wl_eff.blur_strength > 0.05 else "false"
        lines.append(
            f'hl.layer_rule({{ name = "tm-wlogout", match = {{ namespace = "^logout_dialog$" }}, blur = {wl_blur}, ignore_alpha = 0.10, animation = "fade" }})'
        )

    # Thunar window rule (Kitty is intentionally excluded so it never changes)
    th_eff = profile.effective_style("thunar")
    if th_eff is not None:
        th_no_blur = "false" if th_eff.blur_strength > 0.05 else "true"
        th_op = round(clamp(0.82 + th_eff.background_opacity * 0.16, 0.78, 0.98), 2)
        lines.extend([
            "hl.window_rule({",
            '  name = "tm-thunar",',
            '  match = { class = "^(thunar|Thunar)$" },',
            f'  opacity = "{th_op:.2f} override {th_op:.2f}",',
            f"  rounding = {th_eff.corner_radius},",
            f"  no_blur = {th_no_blur},",
            "})",
        ])

    tm_lua_path = sysinfo.hyprland_config.parent / "theme_manager.lua"
    writes = [
        PlannedWrite(
            path=tm_lua_path,
            content="\n".join(lines) + "\n",
            description="Hyprland native Lua blur/rounding/rule overrides",
        )
    ]

    hook_line = 'pcall(require, "theme_manager")'
    hypr_text = sysinfo.hyprland_config.read_text(encoding="utf-8")
    if hook_line not in hypr_text:
        writes.append(
            PlannedWrite(
                path=sysinfo.hyprland_config,
                content=_ensure_line_in_file(sysinfo.hyprland_config, hook_line, hypr_text),
                description="Load theme_manager.lua safely at end of hyprland.lua",
            )
        )
    return writes


def generate_waybar(style: ThemeStyleSettings, sysinfo: SystemInfo) -> list[PlannedWrite]:
    fg, fg_muted, fg_hover = _text_palette(style)
    b_top, b_side, b_bot = _edge_colors_css(style)
    bg = rgba_css(style.tint_color, style.background_opacity)
    hover_bg = rgba_css(style.accent_color, 0.16)
    active_bg = rgba_css(style.accent_color, 0.28)
    grad = _iridescent_edge_gradient_css(style)
    rad = min(18, max(0, style.corner_radius))

    colors_css = "\n".join([
        "/* Managed by Hypr Theme Manager */",
        f"@define-color glass-bg           {bg};",
        f"@define-color glass-hover        {hover_bg};",
        f"@define-color glass-active       {active_bg};",
        f"@define-color glass-border-top   {b_top};",
        f"@define-color glass-border-side  {b_side};",
        f"@define-color glass-border-bot   {b_bot};",
        f"@define-color fg                 {fg};",
        f"@define-color fg-muted           {fg_muted};",
        f"@define-color fg-hover           {fg_hover};",
        "@define-color state-muted        #d97a78;",
        "@define-color state-warning      #d9bf82;",
        "@define-color state-critical     #e06c6a;",
        f"@define-color tooltip-bg         {rgba_css(style.tint_color, clamp(style.background_opacity + 0.35, 0.68, 0.90))};",
        f"@define-color tooltip-fg         {fg};",
        f"@define-color tooltip-border     {b_side};",
        "",
    ])

    bg_image_line = f"    background-image: {grad};" if grad != "none" else "    background-image: none;"

    style_css = f"""@import 'colors.css';

* {{
    font-family: "JetBrainsMono Nerd Font", monospace;
    font-size: 12.5px;
    font-weight: 500;
    border: none;
    box-shadow: none;
    text-shadow: none;
    background-image: none;
    padding: 0;
    margin: 0;
}}

window#waybar {{
    background: transparent;
}}

.modules-left,
.modules-right,
#mpris {{
    background-color: @glass-bg;
{bg_image_line}
    border: 1px solid @glass-border-side;
    border-top-color: @glass-border-top;
    border-bottom-color: @glass-border-bot;
    border-radius: {rad}px;
}}

.modules-left {{
    margin: 4px 0 0 8px;
    padding: 0 8px;
}}

.modules-right {{
    margin: 4px 8px 0 0;
    padding: 0 8px;
}}

#mpris {{
    margin-top: 4px;
    padding: 0 16px;
    color: @fg;
    transition: background-color 140ms ease-out, color 140ms ease-out;
}}

#image.pacman,
#custom-arch,
#workspaces,
#custom-cpu,
#custom-updates,
#custom-swaync,
#tray,
#network,
#bluetooth,
#custom-nightmode,
#backlight,
#pulseaudio,
#battery,
#custom-hyprpower,
#custom-weather,
#clock,
#custom-wlogout {{
    background: transparent;
    border: none;
    box-shadow: none;
    color: @fg;
    padding: 0 8px;
    margin: 3px 2px;
    border-radius: {max(4, min(12, rad - 4))}px;
    transition: background-color 140ms ease-out, color 140ms ease-out;
}}

#image.pacman,
#custom-arch {{
    padding: 0 10px 0 4px;
    min-width: 24px;
}}

#custom-wlogout {{
    padding: 0 2px 0 10px;
}}

#tray {{
    padding: 0 6px;
}}

#tray > .passive {{
    -gtk-icon-effect: dim;
}}

#tray > .needs-attention {{
    -gtk-icon-effect: highlight;
}}

#image.pacman:hover,
#custom-arch:hover,
#custom-cpu:hover,
#custom-updates:hover,
#custom-swaync:hover,
#network:hover,
#bluetooth:hover,
#custom-nightmode:hover,
#backlight:hover,
#pulseaudio:hover,
#battery:hover,
#custom-hyprpower:hover,
#custom-weather:hover,
#clock:hover,
#custom-wlogout:hover,
#mpris:hover {{
    background-color: @glass-hover;
    color: @fg-hover;
}}

#custom-swaync,
#network,
#bluetooth,
#custom-nightmode,
#pulseaudio.mic,
#custom-hyprpower,
#custom-wlogout {{
    font-size: 14px;
}}

#custom-swaync {{
    color: #89b4fa;
}}

#network {{
    color: #94e2d5;
}}

#bluetooth {{
    color: #89b4fa;
}}

#custom-nightmode {{
    color: #f9e2af;
}}

#pulseaudio.mic {{
    color: #a6e3a1;
}}

#custom-wlogout {{
    color: #f38ba8;
}}

#workspaces {{
    padding: 0 4px;
    margin: 3px 4px;
}}

#workspaces button {{
    background: transparent;
    border: none;
    box-shadow: none;
    color: @fg-muted;
    padding: 0 7px;
    margin: 2px 2px;
    min-height: 22px;
    min-width: 22px;
    border-radius: {max(4, min(12, rad - 4))}px;
    transition: background-color 140ms ease-out, color 140ms ease-out;
}}

#workspaces button:hover {{
    background-color: @glass-hover;
    color: @fg-hover;
}}

#workspaces button.active {{
    background-color: @glass-active;
    color: @fg-hover;
    padding: 0 11px;
}}

#pulseaudio.muted {{
    color: @state-muted;
}}

#battery.charging,
#battery.plugged {{
    color: #a6e3a1;
}}

#battery.warning {{
    color: @state-warning;
}}

#battery.critical {{
    color: @state-critical;
}}

#bluetooth.disabled {{
    color: @fg-muted;
}}

#bluetooth.connected {{
    color: #74c7ec;
}}

#custom-nightmode.on {{
    color: #fab387;
}}

#network.disconnected {{
    color: @state-critical;
}}

#custom-swaync.notification {{
    color: #89b4fa;
}}

#custom-hyprpower.on {{
    color: #ff4d4d;
}}

#mpris.paused {{
    color: @fg-muted;
}}

tooltip {{
    background-color: @tooltip-bg;
    border: 1px solid @tooltip-border;
    border-top-color: @glass-border-top;
    border-radius: {max(6, min(14, rad - 2))}px;
}}

tooltip label {{
    color: @tooltip-fg;
    font-size: 12px;
    font-weight: 500;
    padding: 6px 10px;
}}
"""
    t = sysinfo.targets["waybar"]
    return [
        PlannedWrite(t.config_files[0], colors_css, "Waybar optical glass colors"),
        PlannedWrite(t.config_files[1], style_css, "Waybar 3-section floating glass stylesheet"),
    ]


def generate_swaync(style: ThemeStyleSettings, sysinfo: SystemInfo) -> list[PlannedWrite]:
    fg, fg_muted, _ = _text_palette(style)
    b_top, b_side, b_bot = _edge_colors_css(style)
    shell_bg = rgba_css(style.tint_color, style.background_opacity)
    card_bg = rgba_css(style.tint_color, clamp(style.background_opacity + 0.08, 0.14, 0.94))
    surface_bg = rgba_css("#ffffff" if fg == "#eceff4" else "#000000", 0.07)
    surface_alt = rgba_css("#ffffff" if fg == "#eceff4" else "#000000", 0.12)
    hover_bg = rgba_css(style.accent_color, 0.16)
    grad = _iridescent_edge_gradient_css(style)
    rad = style.corner_radius
    inner_rad = max(4, rad - 4)

    colors_css = "\n".join([
        "/* Managed by Hypr Theme Manager */",
        f"@define-color glass-shell        {shell_bg};",
        f"@define-color glass-card         {card_bg};",
        f"@define-color glass-surface      {surface_bg};",
        f"@define-color glass-surface-alt  {surface_alt};",
        f"@define-color glass-hover        {hover_bg};",
        f"@define-color glass-border-top   {b_top};",
        f"@define-color glass-border-side  {b_side};",
        f"@define-color glass-border-bot   {b_bot};",
        f"@define-color text-primary       {fg};",
        f"@define-color text-secondary     {fg};",
        f"@define-color text-muted         {fg_muted};",
        "@define-color text-disabled      #757f8e;",
        f"@define-color accent             {style.accent_color};",
        f"@define-color accent-soft        {rgba_css(style.accent_color, 0.28)};",
        f"@define-color accent-border      {rgba_css(style.accent_color, 0.65)};",
        "@define-color accent-fg          #ffffff;",
        f"@define-color low-bg             {rgba_css(style.tint_color, clamp(style.background_opacity - 0.04, 0.10, 0.88))};",
        "@define-color critical-bg        rgba(64, 22, 28, 0.56);",
        "@define-color critical-border    rgba(242, 120, 116, 0.58);",
        "@define-color critical-fg        #ff9a96;",
        "@define-color critical-hover-bg  rgba(232, 103, 99, 0.26);",
        "@define-color switch-off-bg      rgba(255, 255, 255, 0.16);",
        "@define-color switch-knob        #ffffff;",
        "@define-color slider-trough      rgba(255, 255, 255, 0.16);",
        "@define-color mpris-overlay-bg   rgba(16, 20, 28, 0.48);",
        "",
    ])

    bg_grad = f"  background-image: {grad};" if grad != "none" else "  background-image: none;"

    style_css = f"""@import "colors.css";

* {{
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12px;
  background-clip: padding-box;
}}

window,
notificationwindow,
blankwindow,
.blank-window,
.floating-notifications {{
  background: transparent;
}}

.control-center {{
  background-color: @glass-shell;
{bg_grad}
  color: @text-primary;
  border: 1px solid @glass-border-side;
  border-top-color: @glass-border-top;
  border-bottom-color: @glass-border-bot;
  border-radius: {rad}px;
  padding: 10px;
  box-shadow: none;
}}

.control-center .control-center-list {{
  background: transparent;
}}

.control-center .control-center-list-placeholder {{
  color: @text-muted;
  padding: 24px 12px;
}}

.notification-row {{
  outline: none;
  background: transparent;
  margin: 0;
  padding: 0;
}}

.notification-row .notification-background {{
  padding: 4px 2px;
}}

.floating-notifications .notification-row .notification-background {{
  padding: 5px 8px;
}}

.notification-row .notification-background .notification {{
  background-color: @glass-card;
{bg_grad}
  color: @text-primary;
  border: 1px solid @glass-border-side;
  border-top-color: @glass-border-top;
  border-bottom-color: @glass-border-bot;
  border-radius: {max(4, rad - 2)}px;
  padding: 0;
  box-shadow: none;
  transition: background-color 120ms ease-out, border-color 120ms ease-out;
}}

.notification-row .notification-background .notification.low {{
  background-color: @low-bg;
}}

.notification-row .notification-background .notification.critical {{
  background-color: @critical-bg;
  border-color: @critical-border;
}}

.notification-row .notification-background .notification .notification-default-action {{
  background: transparent;
  color: @text-primary;
  border: none;
  border-radius: {max(4, rad - 2)}px;
  padding: 8px 10px;
  margin: 0;
  box-shadow: none;
  transition: background-color 120ms ease-out;
}}

.notification-row .notification-background .notification .notification-default-action:hover {{
  -gtk-icon-filter: none;
  background-color: @glass-hover;
}}

.notification-row .notification-background .notification .notification-default-action:not(:only-child) {{
  border-bottom-left-radius: 0;
  border-bottom-right-radius: 0;
}}

.notification-row .notification-background .notification .notification-default-action .notification-content {{
  background: transparent;
  border-radius: {inner_rad}px;
  padding: 0;
}}

.notification-row .notification-background .notification .notification-default-action .notification-content .image {{
  -gtk-icon-filter: none;
  -gtk-icon-size: 48px;
  border-radius: {max(4, inner_rad - 2)}px;
  margin: 2px 10px 2px 2px;
}}

.notification-row .notification-background .notification .notification-default-action .notification-content .app-icon {{
  -gtk-icon-filter: none;
  -gtk-icon-size: 18px;
  -gtk-icon-shadow: none;
  margin: 4px;
}}

.notification-row .notification-background .notification .notification-default-action .notification-content .text-box label {{
  filter: none;
  opacity: 1;
}}

.notification-row .notification-background .notification .notification-default-action .notification-content .text-box .summary {{
  font-size: 11pt;
  font-weight: 700;
  color: @text-primary;
  background: transparent;
  margin-bottom: 2px;
}}

.notification.critical .notification-default-action .notification-content .text-box .summary {{
  color: @critical-fg;
}}

.notification-row .notification-background .notification .notification-default-action .notification-content .text-box .time {{
  font-size: 10.5px;
  font-weight: 600;
  color: @text-muted;
  background: transparent;
  margin-right: 26px;
}}

.notification-row .notification-background .notification .notification-default-action .notification-content .text-box .body {{
  font-size: 11pt;
  font-weight: 400;
  color: @text-secondary;
  background: transparent;
}}

.notification-row .notification-background .notification .notification-default-action .notification-content progressbar {{
  margin-top: 6px;
}}

.notification-row .notification-background .notification .notification-default-action .notification-content progressbar trough {{
  background: @slider-trough;
  border-radius: 99px;
  min-height: 4px;
}}

.notification-row .notification-background .notification .notification-default-action .notification-content progressbar progress {{
  background: @accent;
  border-radius: 99px;
  min-height: 4px;
}}

.notification-row .notification-background .notification .notification-default-action .notification-content .body-image {{
  margin-top: 6px;
  border-radius: 8px;
  background-color: transparent;
  -gtk-icon-filter: none;
}}

.close-button {{
  background-color: @glass-surface-alt;
  color: @text-primary;
  border: 1px solid @glass-border-side;
  border-top-color: @glass-border-top;
  border-radius: 99px;
  padding: 0;
  margin: 8px 8px 0 0;
  min-width: 22px;
  min-height: 22px;
  box-shadow: none;
  transition: background-color 120ms ease-out, border-color 120ms ease-out, color 120ms ease-out;
}}

.close-button:hover {{
  background-color: @critical-hover-bg;
  color: @critical-fg;
  border-color: @critical-border;
}}

.notification-row .notification-background .notification .notification-alt-actions {{
  background: transparent;
  border-top: 1px solid @glass-border-side;
  padding: 4px;
}}

.notification-row .notification-background .notification .notification-action {{
  margin: 2px;
  padding: 0;
}}

.notification-row .notification-background .notification .notification-action > button {{
  background-color: @glass-surface;
  color: @text-primary;
  border: 1px solid @glass-border-side;
  border-top-color: @glass-border-top;
  border-radius: {inner_rad}px;
  padding: 5px 8px;
  box-shadow: none;
}}

.notification-row .notification-background .notification .notification-action > button:hover {{
  background-color: @glass-hover;
}}

.notification-row .notification-background .notification .notification-default-action .notification-content .inline-reply {{
  margin-top: 6px;
}}

.notification-row .notification-background .notification .notification-default-action .notification-content .inline-reply .inline-reply-entry {{
  background-color: @glass-surface;
  color: @text-primary;
  caret-color: @accent;
  border: 1px solid @glass-border-side;
  border-radius: {inner_rad}px;
  padding: 4px 8px;
}}

.notification-row .notification-background .notification .notification-default-action .notification-content .inline-reply .inline-reply-button {{
  margin-left: 6px;
  background-color: @glass-surface-alt;
  color: @text-primary;
  border: 1px solid @glass-border-side;
  border-radius: {inner_rad}px;
  padding: 4px 10px;
}}

.notification-row .notification-background .notification .notification-default-action .notification-content .inline-reply .inline-reply-button:hover {{
  background-color: @accent-soft;
  border-color: @accent-border;
}}

.notification-row .notification-background .notification .notification-default-action .notification-content .inline-reply .inline-reply-button:disabled {{
  background: transparent;
  color: @text-disabled;
}}

.notification-group {{
  background: transparent;
  border-radius: {rad}px;
}}

.notification-group .notification-group-headers,
.notification-group .notification-group-buttons {{
  margin: 4px 8px;
  color: @text-secondary;
}}

.notification-group .notification-group-headers .notification-group-icon {{
  color: @text-primary;
  -gtk-icon-size: 20px;
  margin-right: 6px;
}}

.notification-group .notification-group-headers .notification-group-header {{
  color: @text-primary;
  font-weight: 700;
}}

.notification-group .notification-group-close-button .close-button {{
  margin: 6px 8px;
}}

.widget-title,
.widget-dnd,
.widget-inhibitors,
.widget-buttons-grid,
.widget-volume,
.widget-backlight {{
  background-color: @glass-surface;
  color: @text-primary;
  border: 1px solid @glass-border-side;
  border-top-color: @glass-border-top;
  border-bottom-color: @glass-border-bot;
  border-radius: {inner_rad}px;
  margin: 4px 2px;
  padding: 8px 10px;
  box-shadow: none;
}}

.widget-title {{
  margin-top: 2px;
}}

.widget-title > label {{
  color: @text-primary;
  font-size: 13.5px;
  font-weight: 700;
  margin-right: 8px;
}}

.widget-title > button {{
  font-size: 11px;
  font-weight: 600;
  color: @text-primary;
  background-color: @glass-surface-alt;
  border: 1px solid @glass-border-side;
  border-radius: {max(4, inner_rad - 2)}px;
  padding: 4px 10px;
}}

.widget-title > button:hover {{
  background-color: @critical-hover-bg;
  color: @critical-fg;
  border-color: @critical-border;
}}

.widget-dnd {{
  padding: 7px 10px;
}}

.widget-dnd > label {{
  color: @text-secondary;
  font-size: 12px;
  font-weight: 600;
}}

.widget-dnd > switch {{
  background: @switch-off-bg;
  border: 1px solid @glass-border-side;
  border-radius: 99px;
  padding: 2px;
  min-width: 38px;
  min-height: 20px;
}}

.widget-dnd > switch:checked {{
  background: @accent;
  border-color: @accent-border;
}}

.widget-dnd > switch slider {{
  background: @switch-knob;
  border-radius: 99px;
  min-width: 16px;
  min-height: 16px;
  margin: 0;
}}

.widget-inhibitors > label {{
  color: @text-secondary;
  font-size: 12px;
  font-weight: 600;
}}

.widget-inhibitors > button {{
  background-color: @glass-surface-alt;
  color: @text-primary;
  border: 1px solid @glass-border-side;
  border-radius: {max(4, inner_rad - 2)}px;
  padding: 4px 10px;
}}

.widget-buttons-grid {{
  padding: 6px;
}}

.widget-buttons-grid flowboxchild > button {{
  margin: 3px;
  padding: 8px 6px;
  min-height: 28px;
  background-color: @glass-surface-alt;
  color: @text-primary;
  border: 1px solid @glass-border-side;
  border-top-color: @glass-border-top;
  border-radius: {max(4, inner_rad - 2)}px;
}}

.widget-buttons-grid flowboxchild > button > label {{
  font-size: 14px;
  opacity: 1;
}}

.widget-buttons-grid flowboxchild > button:hover {{
  background-color: @glass-hover;
}}

.widget-buttons-grid flowboxchild > button.active,
.widget-buttons-grid flowboxchild > button:checked,
.widget-buttons-grid flowboxchild > button.toggle:checked {{
  background-color: @accent-soft;
  color: @accent-fg;
  border-color: @accent-border;
}}

.widget-mpris {{
  background: transparent;
  padding: 0;
  margin: 4px 2px;
}}

.widget-mpris .widget-mpris-player {{
  background-color: @glass-surface;
  border: 1px solid @glass-border-side;
  border-top-color: @glass-border-top;
  border-radius: {inner_rad}px;
  margin: 0;
  padding: 0;
}}

.widget-mpris .widget-mpris-player .mpris-background {{
  filter: none;
  opacity: 0.16;
}}

.widget-mpris .widget-mpris-player .mpris-overlay {{
  background-color: @mpris-overlay-bg;
  padding: 10px;
}}

.widget-mpris .widget-mpris-player .mpris-overlay .widget-mpris-album-art {{
  -gtk-icon-size: 56px;
  border-radius: {max(4, inner_rad - 2)}px;
  border: 1px solid @glass-border-side;
  margin-right: 10px;
}}

.widget-mpris .widget-mpris-player .mpris-overlay .widget-mpris-title {{
  font-size: 12.5px;
  font-weight: 700;
  color: @text-primary;
}}

.widget-mpris .widget-mpris-player .mpris-overlay .widget-mpris-subtitle {{
  font-size: 11px;
  color: @text-muted;
}}

.widget-mpris .widget-mpris-player .mpris-overlay > box > button,
.widget-mpris > box > button {{
  background-color: @glass-surface-alt;
  color: @text-primary;
  border: 1px solid @glass-border-side;
  border-radius: {max(4, inner_rad - 2)}px;
  margin: 3px;
  padding: 4px 8px;
}}

.widget-mpris .widget-mpris-player .mpris-overlay > box > button:hover,
.widget-mpris > box > button:hover {{
  background-color: @glass-hover;
}}

.widget-volume label,
.widget-backlight label {{
  color: @text-primary;
  font-size: 13px;
  margin-right: 6px;
}}

.widget-volume scale,
.widget-backlight scale {{
  padding: 4px 0;
}}

.widget-volume scale trough,
.widget-backlight scale trough {{
  background: @slider-trough;
  border-radius: 99px;
  min-height: 6px;
}}

.widget-volume scale trough highlight,
.widget-backlight scale trough highlight {{
  background: @accent;
  border-radius: 99px;
  min-height: 6px;
}}

.widget-volume scale slider,
.widget-backlight scale slider {{
  background: @text-primary;
  border: 1px solid @accent-border;
  border-radius: 99px;
  min-width: 14px;
  min-height: 14px;
  margin: -4px 0;
}}

.per-app-volume {{
  background-color: @glass-surface-alt;
  border: 1px solid @glass-border-side;
  border-radius: {max(4, inner_rad - 2)}px;
  margin-top: 6px;
  padding: 4px 6px;
}}

.widget-label > label {{
  font-size: 11.5px;
  color: @text-muted;
  margin: 4px 6px;
}}
"""
    t = sysinfo.targets["swaync"]
    return [
        PlannedWrite(t.config_files[0], colors_css, "SwayNC optical glass colors"),
        PlannedWrite(t.config_files[1], style_css, "SwayNC GTK4 stylesheet"),
    ]


def generate_rofi_target(target_id: str, style: ThemeStyleSettings, sysinfo: SystemInfo) -> list[PlannedWrite]:
    """Generate Rofi palette + non-destructive theme-manager.rasi override preserving layout."""
    t = sysinfo.targets[target_id]
    onedark_path, theme_path = t.config_files[0], t.config_files[1]
    tm_rasi_path = theme_path.parent / "assets/theme-manager.rasi"

    fg, fg_muted, _ = _text_palette(style)
    bg_hex = hex_alpha_rofi(style.tint_color, style.background_opacity)
    alt_hex = hex_alpha_rofi("#FFFFFF" if fg == "#eceff4" else "#000000", 0.08)
    sel_hex = hex_alpha_rofi(style.accent_color, 0.28)
    sel_border = hex_alpha_rofi(style.accent_color, 0.50)

    if style.preset == "iridescent_glass":
        c1, c2, c3 = IRIDESCENT_PALETTES[style.iridescent_palette]
        border_hex = hex_alpha_rofi(c1, clamp(style.border_opacity + 0.12, 0.12, 0.72))
        grad_expr = (
            f"linear-gradient(135deg, {hex_alpha_rofi(c1, 0.14)}, "
            f"{hex_alpha_rofi(c2, 0.06)}, {hex_alpha_rofi(c3, 0.12)})"
        )
    elif style.preset == "liquid_glass_gradient":
        border_hex = hex_alpha_rofi("#FFFFFF" if fg == "#eceff4" else "#000000", clamp(style.border_opacity, 0.06, 0.65))
        stops = style.gradient_stops[:3]
        stop_strs = [hex_alpha_rofi(s, clamp(style.background_opacity + 0.12, 0.18, 0.50)) for s in stops]
        grad_expr = f"linear-gradient({style.gradient_direction}, {', '.join(stop_strs)})"
    else:
        border_hex = hex_alpha_rofi("#FFFFFF" if fg == "#eceff4" else "#000000", clamp(style.border_opacity, 0.06, 0.65))
        grad_expr = "linear-gradient(180deg, #FFFFFF14, #FFFFFF04)" if style.preset in ("liquid_glass", "clear_glass") else "none"

    onedark_content = "\n".join([
        "/* Managed by Hypr Theme Manager */",
        "* {",
        f"    background:       {bg_hex};",
        f"    background-alt:   {alt_hex};",
        f"    foreground:       {fg}FF;",
        f"    foreground-muted: {fg_muted}FF;",
        f"    selected:         {sel_hex};",
        f"    selected-border:  {sel_border};",
        f"    glass-border:     {border_hex};",
        "    active:           #98C379FF;",
        "    urgent:           #E86763FF;",
        "}",
        "",
    ])

    rad = style.corner_radius
    inner_rad = max(4, rad - 4)
    bg_img_line = f"    background-image:   {grad_expr};" if grad_expr != "none" else ""
    tm_rasi_content = f"""/* Managed by Hypr Theme Manager — preserves original layout & sizing */
window {{
    transparency:       "real";
    border:             1px solid;
    border-color:       @glass-border;
    border-radius:      {rad}px;
    background-color:   @background;
{bg_img_line}
}}

mainbox {{
    background-color:   transparent;
    border:             0px solid;
    padding:            12px;
    spacing:            4px;
}}

inputbar {{
    background-color:   @background-alt;
    text-color:         @foreground;
    border:             1px solid;
    border-color:       @glass-border;
    border-radius:      {inner_rad}px;
    padding:            8px 12px;
    spacing:            8px;
}}

prompt {{
    font:               "JetBrainsMono Nerd Font 11";
    background-color:   transparent;
    text-color:         @foreground;
    padding:            0px 4px 0px 0px;
    border:             0px solid;
}}

entry {{
    background-color:   transparent;
    text-color:         @foreground;
    placeholder-color:  @foreground-muted;
    padding:            0px;
}}

listview {{
    background-color:   transparent;
    spacing:            4px;
}}

element {{
    background-color:   transparent;
    text-color:         @foreground;
    border:             1px solid;
    border-color:       transparent;
    border-radius:      {inner_rad}px;
    padding:            6px 10px;
}}

element normal.normal,
element alternate.normal {{
    background-color:   transparent;
    text-color:         @foreground;
}}

element selected.normal {{
    background-color:   @selected;
    border-color:       @selected-border;
    text-color:         @foreground;
}}
"""
    import_line = '@import "assets/theme-manager.rasi"'
    theme_text = theme_path.read_text(encoding="utf-8")
    writes = [
        PlannedWrite(onedark_path, onedark_content, f"{t.name} color palette"),
        PlannedWrite(tm_rasi_path, tm_rasi_content, f"{t.name} glass style override"),
    ]
    if import_line not in theme_text:
        writes.append(
            PlannedWrite(
                theme_path,
                _ensure_line_in_file(theme_path, import_line, theme_text),
                f"Import theme-manager.rasi in {t.name}",
            )
        )
    return writes


def generate_kitty(style: ThemeStyleSettings, sysinfo: SystemInfo) -> list[PlannedWrite]:
    t = sysinfo.targets["kitty"]
    kitty_conf = t.config_files[0]
    tm_conf = t.config_files[1]

    fg, _, _ = _text_palette(style)
    bg_hex = style.tint_color
    op = round(clamp(style.background_opacity, 0.25, 1.0), 2)

    tm_content = "\n".join([
        "# Managed by Hypr Theme Manager",
        f"background            {bg_hex}",
        f"foreground            {fg}",
        f"background_opacity    {op:.2f}",
        f"selection_background  {style.accent_color}",
        f"active_tab_background {style.accent_color}",
        f"active_border_color   {style.accent_color}",
        f"inactive_border_color {style.tint_color}",
        "",
    ])
    writes = [PlannedWrite(tm_conf, tm_content, "Kitty glass opacity & palette include")]
    inc_line = "include theme-manager.conf"
    kitty_text = kitty_conf.read_text(encoding="utf-8")
    if inc_line not in kitty_text:
        writes.append(
            PlannedWrite(
                kitty_conf,
                _ensure_line_in_file(kitty_conf, inc_line, kitty_text),
                "Include theme-manager.conf in kitty.conf",
            )
        )
    return writes


def generate_thunar(style: ThemeStyleSettings, sysinfo: SystemInfo) -> list[PlannedWrite]:
    t = sysinfo.targets["thunar"]
    gtk_css = t.config_files[0]
    tm_css = t.config_files[1]

    fg, fg_muted, _ = _text_palette(style)
    b_top, b_side, _ = _edge_colors_css(style)
    bg = rgba_css(style.tint_color, clamp(style.background_opacity + 0.14, 0.28, 0.94))
    sidebar_bg = rgba_css(style.tint_color, clamp(style.background_opacity + 0.08, 0.22, 0.90))
    grad = _iridescent_edge_gradient_css(style)
    bg_img = f"  background-image: {grad};" if grad != "none" else "  background-image: none;"

    css_content = f"""/* Managed by Hypr Theme Manager — scoped to Thunar file manager */
window.thunar,
.thunar .view,
.thunar iconview {{
  background-color: {bg};
{bg_img}
  color: {fg};
}}

.thunar headerbar {{
  background-color: {sidebar_bg};
  color: {fg};
  border-bottom: 1px solid {b_side};
}}

.thunar .sidebar,
.thunar .sidebar row {{
  background-color: {sidebar_bg};
  color: {fg};
}}

.thunar .sidebar row:selected,
.thunar iconview:selected {{
  background-color: {rgba_css(style.accent_color, 0.30)};
  color: {fg};
}}

.thunar statusbar {{
  background-color: {sidebar_bg};
  color: {fg_muted};
  border-top: 1px solid {b_top};
}}

dialog,
messagedialog,
window.dialog {{
  background-color: {bg};
{bg_img}
  color: {fg};
}}

dialog headerbar,
window.dialog headerbar {{
  background-color: {sidebar_bg};
  color: {fg};
  border-bottom: 1px solid {b_side};
}}

dialog entry,
window.dialog entry {{
  background-color: rgba(255, 255, 255, 0.08);
  color: {fg};
  border: 1px solid {b_side};
  border-radius: 10px;
}}

dialog entry:focus,
window.dialog entry:focus {{
  border-color: {rgba_css(style.accent_color, 0.70)};
}}

dialog button,
window.dialog button {{
  background-color: rgba(255, 255, 255, 0.09);
  background-image: none;
  color: {fg};
  border: 1px solid {b_side};
  border-radius: 10px;
}}

dialog button:hover,
window.dialog button:hover {{
  background-color: {rgba_css(style.accent_color, 0.25)};
  border-color: {rgba_css(style.accent_color, 0.65)};
}}
"""
    writes = [PlannedWrite(tm_css, css_content, "Thunar GTK3 glass override")]
    imp_line = "@import 'theme-manager.css';"
    gtk_text = gtk_css.read_text(encoding="utf-8")
    if imp_line not in gtk_text:
        writes.append(
            PlannedWrite(
                gtk_css,
                _ensure_line_in_file(gtk_css, imp_line, gtk_text),
                "Import theme-manager.css in gtk-3.0/gtk.css",
            )
        )
    return writes


def generate_wlogout(style: ThemeStyleSettings, sysinfo: SystemInfo) -> list[PlannedWrite]:
    t = sysinfo.targets["wlogout"]
    style_path = t.config_files[0]
    fg, _, fg_hover = _text_palette(style)
    b_top, b_side, b_bot = _edge_colors_css(style)
    win_bg = rgba_css(style.tint_color, clamp(style.background_opacity, 0.20, 0.65))
    btn_bg = rgba_css(style.tint_color, clamp(style.background_opacity + 0.16, 0.28, 0.85))
    btn_hover = rgba_css(style.accent_color, 0.28)
    grad = _iridescent_edge_gradient_css(style)
    bg_img = f"  background-image: {grad};" if grad != "none" else "  background-image: none;"
    icons_dir = style_path.parent / "icons"

    content = f"""/* Managed by Hypr Theme Manager */
* {{
  background-image: none;
  box-shadow: none;
  font-family: "Inter", "Geist", "Adwaita Sans", "JetBrainsMono Nerd Font", sans-serif;
}}

window {{
  background-color: {win_bg};
}}

button {{
  border-radius: {style.corner_radius}px;
  color: {fg};
  background-color: {btn_bg};
{bg_img}
  border: 1px solid {b_side};
  border-top-color: {b_top};
  border-bottom-color: {b_bot};
  background-repeat: no-repeat;
  background-position: center;
  background-size: 16%;
  margin: 6px;
  font-size: 14px;
  transition: background-color 140ms ease-out, border-color 140ms ease-out;
}}

button:focus, button:active, button:hover {{
  background-color: {btn_hover};
  border-color: {rgba_css(style.accent_color, 0.65)};
  color: {fg_hover};
  outline-style: none;
  background-size: 20%;
}}

#lock {{
  background-image: url("{icons_dir / 'lock.png'}");
}}

#logout {{
  background-image: url("{icons_dir / 'logout.png'}");
}}

#suspend {{
  background-image: url("{icons_dir / 'suspend.png'}");
}}

#hibernate {{
  background-image: url("{icons_dir / 'hibernate.png'}");
}}

#shutdown {{
  background-image: url("{icons_dir / 'shutdown.png'}");
}}

#reboot {{
  background-image: url("{icons_dir / 'reboot.png'}");
}}
"""
    return [PlannedWrite(style_path, content, "wlogout glass stylesheet")]


def build_plan(profile: ThemeProfile, sysinfo: SystemInfo) -> tuple[list[PlannedWrite], list[str]]:
    """Build all file writes and notes for the given profile."""
    writes: list[PlannedWrite] = []
    notes: list[str] = []

    writes.extend(generate_hyprland(profile, sysinfo))

    dispatch = {
        "waybar": generate_waybar,
        "swaync": generate_swaync,
        "rofi_launcher": lambda s, si: generate_rofi_target("rofi_launcher", s, si),
        "rofi_emoji": lambda s, si: generate_rofi_target("rofi_emoji", s, si),
        "rofi_cliphist": lambda s, si: generate_rofi_target("rofi_cliphist", s, si),
        "rofi_wallpaper": lambda s, si: generate_rofi_target("rofi_wallpaper", s, si),
        "thunar": generate_thunar,
        "wlogout": generate_wlogout,
    }

    if "kitty" in sysinfo.targets and sysinfo.targets["kitty"].installed:
        notes.append("Kitty Terminal: disabled (always keeps its own kitty.conf & Hyprland rule).")

    for tid, fn in dispatch.items():
        target = sysinfo.targets.get(tid)
        if not target or not target.installed:
            continue
        eff = profile.effective_style(tid)
        if eff is None:
            notes.append(f"{target.name}: kept existing appearance untouched.")
            continue
        writes.extend(fn(eff, sysinfo))
        if target.capabilities.requires_reopen:
            notes.append(f"{target.name}: reopen existing windows to load updated GTK3 CSS.")

    return writes, notes
