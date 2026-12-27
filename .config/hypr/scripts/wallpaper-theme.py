#!/usr/bin/env python3
"""Update Hyprland border/acrylic tint and Liquid Glass contrast (Waybar, SwayNC, Rofi) from current wallpaper."""

import colorsys
import os
import re
import subprocess
import time
from pathlib import Path
from PIL import Image


def get_current_wallpaper() -> str | None:
    try:
        out = subprocess.check_output(["awww", "query"], text=True, stderr=subprocess.DEVNULL)
        m = re.search(r"currently displaying:\s*image:\s*(.+)", out)
        if m:
            path = m.group(1).strip()
            if os.path.isfile(path):
                return path
    except Exception:
        pass
    return None


def analyze_image(path: str) -> tuple[str, float, tuple[int, int, int]]:
    img = Image.open(path).convert("RGB")
    w, h = img.size
    top_strip = img.crop((0, 0, w, max(1, h // 8))).resize((64, 16))
    pixels_top = list(top_strip.get_flattened_data() if hasattr(top_strip, "get_flattened_data") else top_strip.getdata())
    avg_lum = sum(0.299 * r + 0.587 * g + 0.114 * b for r, g, b in pixels_top) / len(pixels_top)

    small = img.resize((48, 48))
    best_score = -1.0
    best_rgb = (104, 142, 233)
    small_pixels = small.get_flattened_data() if hasattr(small, "get_flattened_data") else small.getdata()
    for r, g, b in small_pixels:
        _, s_val, v_val = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
        score = s_val * 2.0 + (1.0 - abs(v_val - 0.65))
        if score > best_score:
            best_score = score
            best_rgb = (r, g, b)

    # Subtle desaturated crystal tint derived from wallpaper accent
    tint_r = int(218 * 0.78 + best_rgb[0] * 0.22)
    tint_g = int(226 * 0.78 + best_rgb[1] * 0.22)
    tint_b = int(238 * 0.78 + best_rgb[2] * 0.22)

    hex_color = f"{best_rgb[0]:02x}{best_rgb[1]:02x}{best_rgb[2]:02x}"
    return hex_color, avg_lum, (tint_r, tint_g, tint_b)


def update_hypr_colors(hex_color: str, tint_rgb: tuple[int, int, int], is_bright: bool) -> None:
    tint_alpha = "1c" if is_bright else "14"
    acrylic_tint = f"{tint_rgb[0]:02x}{tint_rgb[1]:02x}{tint_rgb[2]:02x}{tint_alpha}"
    colors_lua = Path.home() / ".config/hypr/colors.lua"
    if colors_lua.exists():
        text = colors_lua.read_text()
        text = re.sub(
            r'active_border\s*=\s*"[^"]*"',
            f'active_border   = "rgba({hex_color}ff)"',
            text,
        )
        if "acrylic_tint" in text:
            text = re.sub(
                r'acrylic_tint\s*=\s*"[^"]*"',
                f'acrylic_tint    = "rgba({acrylic_tint})"',
                text,
            )
        colors_lua.write_text(text)

    for key, val in [
        ("general:col.active_border", f"rgba({hex_color}ff)"),
        ("decoration:blur:acrylic:tint", f"rgba({acrylic_tint})"),
    ]:
        subprocess.run(
            ["hyprctl", "keyword", key, val],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


def update_waybar_colors(avg_lum: float, tint_rgb: tuple[int, int, int]) -> None:
    colors_css = Path.home() / ".config/waybar/colors.css"
    if not colors_css.exists():
        return

    is_bright = avg_lum > 145
    tr, tg, tb = tint_rgb
    if is_bright:
        fg = "#12151c"
        fg_muted = "#4c5566"
        fg_hover = "#000000"
        bg = f"rgba({min(255, tr + 16)}, {min(255, tg + 16)}, {min(255, tb + 12)}, 0.34)"
        hover = "rgba(0, 0, 0, 0.07)"
        active = "rgba(0, 0, 0, 0.13)"
        b_top = "rgba(255, 255, 255, 0.45)"
        b_side = "rgba(0, 0, 0, 0.10)"
        b_bot = "rgba(0, 0, 0, 0.14)"
    else:
        fg = "#eceff4"
        fg_muted = "#98a1b0"
        fg_hover = "#ffffff"
        bg = "rgba(14, 16, 20, 0.24)"
        hover = "rgba(255, 255, 255, 0.07)"
        active = "rgba(255, 255, 255, 0.14)"
        b_top = "rgba(255, 255, 255, 0.19)"
        b_side = "rgba(255, 255, 255, 0.09)"
        b_bot = "rgba(255, 255, 255, 0.05)"

    replacements = {
        "glass-bg": bg,
        "glass-hover": hover,
        "glass-active": active,
        "glass-border-top": b_top,
        "glass-border-side": b_side,
        "glass-border-bot": b_bot,
        "fg": fg,
        "fg-muted": fg_muted,
        "fg-hover": fg_hover,
    }

    lines = colors_css.read_text().splitlines()
    new_lines = []
    for line in lines:
        m = re.match(r"^@define-color\s+([\w-]+)\s+(.+);$", line)
        if m and m.group(1) in replacements:
            new_lines.append(f"@define-color {m.group(1)} {replacements[m.group(1)]};")
        else:
            new_lines.append(line)

    colors_css.write_text("\n".join(new_lines) + "\n")
    subprocess.run(["pkill", "-x", "waybar"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.20)
    env = os.environ.copy()
    env["GTK3_MODULES"] = str(Path.home() / ".config/waybar/scripts/libwaybar_pacman.so")
    subprocess.Popen(["waybar"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def update_swaync_colors(avg_lum: float, tint_rgb: tuple[int, int, int]) -> None:
    colors_css = Path.home() / ".config/swaync/colors.css"
    if not colors_css.exists():
        return

    is_bright = avg_lum > 145
    tr, tg, tb = tint_rgb
    if is_bright:
        updates = {
            "glass-shell": f"rgba({min(255, tr + 14)}, {min(255, tg + 14)}, {min(255, tb + 10)}, 0.48)",
            "glass-card": f"rgba({min(255, tr + 18)}, {min(255, tg + 18)}, {min(255, tb + 14)}, 0.54)",
            "glass-surface": "rgba(255, 255, 255, 0.28)",
            "glass-surface-alt": "rgba(255, 255, 255, 0.40)",
            "glass-hover": "rgba(255, 255, 255, 0.52)",
            "glass-border-top": "rgba(255, 255, 255, 0.78)",
            "glass-border-left": "rgba(255, 255, 255, 0.50)",
            "glass-border-right": "rgba(0, 0, 0, 0.12)",
            "glass-border-bot": "rgba(0, 0, 0, 0.16)",
            "text-primary": "#11141b",
            "text-secondary": "#1e2430",
            "text-muted": "#465063",
            "text-shadow-color": "rgba(255, 255, 255, 0.40)",
        }
    else:
        r_base = max(14, int(tr * 0.11))
        g_base = max(17, int(tg * 0.12))
        b_base = max(24, int(tb * 0.15))
        updates = {
            "glass-shell": f"rgba({r_base}, {g_base}, {b_base}, 0.28)",
            "glass-card": f"rgba({r_base + 4}, {g_base + 5}, {b_base + 8}, 0.34)",
            "glass-surface": "rgba(255, 255, 255, 0.08)",
            "glass-surface-alt": "rgba(255, 255, 255, 0.13)",
            "glass-hover": "rgba(255, 255, 255, 0.20)",
            "glass-border-top": "rgba(255, 255, 255, 0.54)",
            "glass-border-left": "rgba(255, 255, 255, 0.30)",
            "glass-border-right": "rgba(255, 255, 255, 0.14)",
            "glass-border-bot": "rgba(255, 255, 255, 0.09)",
            "text-primary": "#ffffff",
            "text-secondary": "#eef3fa",
            "text-muted": "#b9c4d4",
            "text-shadow-color": "rgba(0, 0, 0, 0.45)",
        }

    lines = colors_css.read_text().splitlines()
    new_lines = []
    for line in lines:
        m = re.match(r"^(@define-color\s+)([\w-]+)(\s+)(.+)(;)$", line)
        if m and m.group(2) in updates:
            new_lines.append(f"{m.group(1)}{m.group(2)}{m.group(3)}{updates[m.group(2)]};")
        else:
            new_lines.append(line)

    colors_css.write_text("\n".join(new_lines) + "\n")
    subprocess.run(["swaync-client", "-rs"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def update_rofi_colors(avg_lum: float, tint_rgb: tuple[int, int, int]) -> None:
    rasi = Path.home() / ".config/rofi/applauncher/assets/onedark.rasi"
    if not rasi.exists():
        return

    is_bright = avg_lum > 145
    tr, tg, tb = tint_rgb
    if is_bright:
        bg_hex = f"#{min(255, tr + 14):02X}{min(255, tg + 14):02X}{min(255, tb + 10):02X}7A"
        content = (
            "* {\n"
            f"    background:         {bg_hex};\n"
            "    background-alt:     #FFFFFF42;\n"
            "    foreground:         #11141BFF;\n"
            "    foreground-muted:   #465063FF;\n"
            "    selected:           #4B82EA48;\n"
            "    selected-border:    #4B82EA99;\n"
            "    glass-border:       #FFFFFFB8;\n"
            "    glass-border-outer: #FFFFFFB8;\n"
            "    glass-border-inner: #FFFFFF66;\n"
            "    glass-divider:      #0000001E;\n"
            "    active:             #98C379FF;\n"
            "    urgent:             #E86763FF;\n"
            "}\n"
        )
    else:
        r_b = max(14, int(tr * 0.11))
        g_b = max(17, int(tg * 0.12))
        b_b = max(24, int(tb * 0.15))
        bg_hex = f"#{r_b:02X}{g_b:02X}{b_b:02X}4D"
        content = (
            "* {\n"
            f"    background:         {bg_hex};\n"
            "    background-alt:     #FFFFFF14;\n"
            "    foreground:         #FFFFFFFF;\n"
            "    foreground-muted:   #C4CEDEFF;\n"
            "    selected:           #78AAFF45;\n"
            "    selected-border:    #B4D2FF7A;\n"
            "    glass-border:       #FFFFFF6E;\n"
            "    glass-border-outer: #FFFFFF6E;\n"
            "    glass-border-inner: #FFFFFF26;\n"
            "    glass-divider:      #FFFFFF24;\n"
            "    active:             #98C379FF;\n"
            "    urgent:             #E86763FF;\n"
            "}\n"
        )
    rasi.write_text(content)


def main() -> None:
    import json
    import sys

    state_file = Path.home() / ".config/hypr-theme-manager/state.json"
    if state_file.exists():
        try:
            state = json.loads(state_file.read_text())
            if not state.get("adaptive_wallpaper_tint", False):
                return
        except Exception:
            pass

    wp = sys.argv[1] if len(sys.argv) > 1 else get_current_wallpaper()
    if not wp or not os.path.isfile(wp):
        return
    hex_color, avg_lum, tint_rgb = analyze_image(wp)
    is_bright = avg_lum > 145
    update_hypr_colors(hex_color, tint_rgb, is_bright)
    update_waybar_colors(avg_lum, tint_rgb)
    update_swaync_colors(avg_lum, tint_rgb)
    update_rofi_colors(avg_lum, tint_rgb)


if __name__ == "__main__":
    main()
