#!/usr/bin/env python3
"""Update Hyprland border/acrylic tint and Liquid Glass contrast (Waybar, SwayNC, Rofi) from current wallpaper."""

import argparse
import colorsys
import fcntl
import hashlib
import json
import tempfile
import sys
import shutil
import os
import re
import subprocess
import time
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    Image = None


def get_current_wallpaper() -> str | None:
    try:
        out = subprocess.check_output(["awww", "query"], text=True, stderr=subprocess.DEVNULL, timeout=2)
        m = re.search(r"currently displaying:\s*image:\s*(.+)", out)
        if m:
            path = m.group(1).strip()
            if os.path.isfile(path):
                return path
    except Exception:
        pass
    return None


def write_changed(path, content):
    # Resolve symlinks so atomically replacing a managed dotfile keeps its link.
    path = path.resolve()
    if path.exists() and path.read_bytes() == content.encode():
        return False
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as out:
        tmp = Path(out.name)
        try:
            out.write(content)
            out.flush()
            if path.exists():
                os.chmod(tmp, path.stat().st_mode)
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)
    return True


def analyze_image(path):
    if Image is not None:
        with Image.open(path) as source:
            img = source.convert("RGB")
        w, h = img.size
        top = img.crop((0, 0, w, max(1, h // 8))).resize((64, 16))
        small = img.resize((48, 48))
        pixels_top = list(top.get_flattened_data() if hasattr(top, "get_flattened_data") else top.getdata())
        small_pixels = list(small.get_flattened_data() if hasattr(small, "get_flattened_data") else small.getdata())
        quant = img.resize((64, 64)).quantize(colors=12, method=Image.Quantize.MEDIANCUT)
        palette = quant.getpalette()
        raw_colors = [tuple(palette[i*3:i*3+3]) for _, i in sorted(quant.getcolors(), reverse=True)]
    else:
        cmd = ["magick", str(path) + "[0]", "-alpha", "off", "-colorspace", "sRGB", "-depth", "8"]
        for args in (["-gravity", "North", "-crop", "100%x12%+0+0", "+repage", "-resize", "32x8!"],
                     ["-resize", "32x32!"], ["-resize", "48x48!", "-colors", "12", "-unique-colors"]):
            cmd.extend(["(", "+clone", *args, "-write", "txt:-", "+delete", ")"])
        raw = subprocess.check_output([*cmd, "null:"], text=True, timeout=45)
        groups = raw.split("# ImageMagick pixel enumeration:")[1:]
        pixels_top, small_pixels, raw_colors = [
            [tuple(map(int, rgb)) for rgb in re.findall(r"\((\d+),(\d+),(\d+)\)", group)]
            for group in groups
        ]
        if not all((pixels_top, small_pixels, raw_colors)):
            raise ValueError("Could not read wallpaper pixels")

    avg_lum = sum(0.299 * r + 0.587 * g + 0.114 * b for r, g, b in pixels_top) / max(1, len(pixels_top))

    best_score = -1.0
    best_rgb = (104, 142, 233)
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
    return [hex_color, avg_lum, [tint_r, tint_g, tint_b], extract_cava_gradient(raw_colors, hex_color)]


def hypr_colors(hex_color, tint_rgb, is_bright):
    tint_alpha = "1c" if is_bright else "14"
    acrylic_tint = f"{tint_rgb[0]:02x}{tint_rgb[1]:02x}{tint_rgb[2]:02x}{tint_alpha}"
    colors_lua = Path.home() / ".config/hypr/colors.lua"
    if colors_lua.exists():
        text = colors_lua.read_text()
        neutral = 118 if is_bright else 55
        muted = "".join(f"{round(neutral * .78 + int(hex_color[i:i+2], 16) * .22):02x}" for i in (0, 2, 4))
        for key, value in (("active_border", hex_color + "ff"), ("inactive_border", muted + "99"), ("acrylic_tint", acrylic_tint)):
            text = re.sub(rf'(?m)^([ \t]*{key}[ \t]*=[ \t]*)"[^"]*"', rf'\g<1>"rgba({value})"', text)
        config = 'hl.config({general={col={active_border="rgba(%sff)",inactive_border="rgba(%s99)"}},decoration={blur={acrylic={tint="rgba(%s)"}}}})'
        return colors_lua, text, ["hyprctl", "eval", config % (hex_color, muted, acrylic_tint)]


def waybar_colors(avg_lum: float, tint_rgb: tuple[int, int, int]):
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

    return colors_css, "\n".join(new_lines) + "\n", None


def swaync_colors(avg_lum: float, tint_rgb: tuple[int, int, int]):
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
            "glass-border-side": "rgba(0, 0, 0, 0.14)",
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
            "glass-border-side": f"rgba({r_base + 110}, {g_base + 95}, {b_base + 180}, 0.30)",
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

    return colors_css, "\n".join(new_lines) + "\n", ["swaync-client", "-rs"]


def rofi_colors(avg_lum: float, tint_rgb: tuple[int, int, int]):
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
    return rasi, content, None


def extract_cava_gradient(raw_colors, hex_acc, count=5):
    candidates: list[tuple[float, float, str]] = []
    for r, g, b in raw_colors:
        h_val, s_val, v_val = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
        # Skip near-black / dull muddy pixels so bars stay legible on dark glass
        if v_val < 0.22:
            continue
        # Boost slightly muted colors so cava bars look crisp
        if s_val > 0.12 and v_val < 0.45:
            r2, g2, b2 = colorsys.hsv_to_rgb(h_val, min(1.0, s_val * 1.15), 0.55)
            r, g, b = int(r2 * 255), int(g2 * 255), int(b2 * 255)
            v_val = 0.55
        candidates.append((v_val, s_val, f"#{r:02x}{g:02x}{b:02x}"))

    # Deduplicate while preserving variety
    seen: set[str] = set()
    unique: list[tuple[float, float, str]] = []
    for item in candidates:
        if item[2] not in seen:
            seen.add(item[2])
            unique.append(item)

    if len(unique) >= count:
        picked = sorted(unique[:count], key=lambda x: (x[0], x[1]))
        return [c[2] for c in picked]

    # Fallback: build a smooth ramp from the primary accent color
    ar = int(hex_acc[0:2], 16) / 255.0
    ag = int(hex_acc[2:4], 16) / 255.0
    ab = int(hex_acc[4:6], 16) / 255.0
    h, s, _ = colorsys.rgb_to_hsv(ar, ag, ab)
    ramp: list[str] = []
    for i in range(count):
        v = 0.45 + 0.50 * (i / max(1, count - 1))
        rr, gg, bb = colorsys.hsv_to_rgb(h, max(0.35, s), v)
        ramp.append(f"#{int(rr * 255):02x}{int(gg * 255):02x}{int(bb * 255):02x}")
    return ramp


def cava_signal(signal):
    args = ["pkill", signal, "-u", str(os.getuid())]
    if os.getenv("HYPRLAND_INSTANCE_SIGNATURE"):
        args.extend(["--env", "HYPRLAND_INSTANCE_SIGNATURE=" + os.environ["HYPRLAND_INSTANCE_SIGNATURE"]])
    return [*args, "-x", "cava"]


def cava_colors(grad):
    cfg = Path.home() / ".config/cava/config"
    if not cfg.exists():
        return

    text = cfg.read_text()

    # Set gradient = 1 and gradient_color_1..5; disable gradient_color_6..8
    text = re.sub(r"^[;\s]*gradient\s*=.*$", "gradient = 1", text, flags=re.MULTILINE)
    for i, col in enumerate(grad, start=1):
        pat = rf"^[;\s]*gradient_color_{i}\s*=.*$"
        rep = f"gradient_color_{i} = '{col}'"
        if re.search(pat, text, flags=re.MULTILINE):
            text = re.sub(pat, rep, text, flags=re.MULTILINE)
        else:
            text = re.sub(r"(^gradient\s*=\s*1.*$)", rf"\1\n{rep}", text, count=1, flags=re.MULTILINE)
    for i in range(len(grad) + 1, 9):
        text = re.sub(rf"^gradient_color_{i}\s*=", rf"; gradient_color_{i} =", text, flags=re.MULTILINE)

    return cfg, text, cava_signal("-USR2")


def clock_rs_color(hex_color: str):
    """Update ~/.config/clock-rs/conf.toml color to a legible wallpaper-matched hex."""
    conf_dir = Path.home() / ".config/clock-rs"
    conf_dir.mkdir(parents=True, exist_ok=True)
    conf_file = conf_dir / "conf.toml"

    r = int(hex_color[0:2], 16) / 255.0
    g = int(hex_color[2:4], 16) / 255.0
    b = int(hex_color[4:6], 16) / 255.0
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    # Keep clock digits bright and crisp on translucent dark Kitty
    rr, gg, bb = colorsys.hsv_to_rgb(h, min(0.85, max(0.35, s)), max(0.72, v))
    adaptive_hex = f"#{int(rr * 255):02x}{int(gg * 255):02x}{int(bb * 255):02x}"

    if conf_file.exists():
        text = conf_file.read_text()
        if re.search(r'^color\s*=\s*"[^"]*"', text, flags=re.MULTILINE):
            text = re.sub(r'^color\s*=\s*"[^"]*"', f'color = "{adaptive_hex}"', text, flags=re.MULTILINE)
        else:
            text = f'[general]\ncolor = "{adaptive_hex}"\n' + text
    else:
        text = f'[general]\ncolor = "{adaptive_hex}"\ninterval = 1000\nbold = true\n'
    return conf_file, text, ["pkill", "-USR1", "-u", str(os.getuid()), "-x", "clock-rs"]


def apply_updates(updates):
    originals = {}
    reloads = []
    try:
        for update in filter(None, updates):
            path, content, command = update
            old = path.read_text() if path.exists() else None
            if old == content:
                continue
            write_changed(path, content)
            originals[path] = old
            if command:
                reloads.append(command)
    except OSError:
        for path, old in reversed(originals.items()):
            if old is None:
                path.unlink(missing_ok=True)
            else:
                write_changed(path, old)
        raise
    for command in reloads:
        if shutil.which(command[0]):
            subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)


def cava_fps(supplies=Path("/sys/class/power_supply")):
    runtime = os.getenv("XDG_RUNTIME_DIR")
    session = os.getenv("HYPRLAND_INSTANCE_SIGNATURE")
    if runtime and session and (Path(runtime) / "hypr" / session / "rice-effects-off").exists():
        return 30
    discharging = False
    for device in supplies.glob("*"):
        try:
            if (device / "scope").exists() and (device / "scope").read_text().strip() == "Device":
                continue
            if (device / "type").read_text().strip() == "Battery":
                discharging |= (device / "status").read_text().strip() == "Discharging"
            elif (device / "online").read_text().strip() == "1":
                return 60
        except OSError:
            continue
    return 30 if discharging else 60


def sync_cava_fps():
    cfg = Path.home() / ".config/cava/config"
    if cfg.exists():
        content, count = re.subn(r"(?m)^([ \t]*framerate[ \t]*=[ \t]*)\d+",
                                 lambda m: m[1] + str(cava_fps()), cfg.read_text(), count=1)
        if count and write_changed(cfg, content):
            subprocess.run(cava_signal("-USR1"), check=False)


def valid_palette(p):
    return (isinstance(p, list) and len(p) == 4 and isinstance(p[0], str)
            and re.fullmatch("[a-fA-F0-9]{6}", p[0]) and isinstance(p[1], (float, int))
            and 0 <= p[1] <= 255 and isinstance(p[2], list) and len(p[2]) == 3
            and all(type(x) is int and 0 <= x <= 255 for x in p[2])
            and isinstance(p[3], list) and len(p[3]) == 5
            and all(isinstance(x, str) and re.fullmatch("#[a-fA-F0-9]{6}", x) for x in p[3]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("wallpaper", nargs="?")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--wait", action="store_true", help="wait briefly for the login wallpaper")
    parser.add_argument("--sync-cava-fps", action="store_true", help="apply the current power budget")
    args = parser.parse_args()
    started = time.monotonic_ns()
    cache = Path(os.getenv("XDG_CACHE_HOME") or Path.home() / ".cache") / "d33-rice/palettes"
    cache.mkdir(parents=True, exist_ok=True)
    with (cache / "apply.lock").open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if args.sync_cava_fps:
            sync_cava_fps()
            return
        lock.seek(0)
        # Ignore an older waiter that acquired the lock after a newer request.
        session = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        previous = lock.read().split()
        if len(previous) == 2 and previous[0] == session and previous[1].isdigit() and int(previous[1]) > started:
            return
        lock.seek(0)
        lock.truncate()
        lock.write(f"{session} {started}")
        lock.flush()
        state_file = Path.home() / ".config/hypr-theme-manager/state.json"
        state = state_file.read_bytes() if state_file.exists() else b"{}"
        settings = json.loads(state)
        if not isinstance(settings, dict):
            raise ValueError("Invalid theme manager settings")
        if state_file.exists() and not settings.get("adaptive_wallpaper_tint", False):
            return
        wp = args.wallpaper or get_current_wallpaper()
        if args.wait and not wp:
            for _ in range(12):
                time.sleep(.15)
                wp = get_current_wallpaper()
                if wp:
                    break
        if not wp:
            return
        path = Path(wp).resolve(strict=True)
        stat = path.stat()
        if Image:
            backend = Image.__version__
        else:
            magick = shutil.which("magick")
            if not magick:
                raise ValueError("Install Pillow or ImageMagick for wallpaper colors")
            backend = f"magick-{Path(magick).stat().st_mtime_ns}"
        signature = [str(path), stat.st_size, stat.st_mtime_ns, stat.st_ino, stat.st_ctime_ns,
                     hashlib.sha256(state).hexdigest(), hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                     backend]
        entry = cache / (hashlib.sha256(json.dumps(signature).encode()).hexdigest() + ".json")
        try:
            data = json.loads(entry.read_bytes()) if not args.refresh else None
        except (FileNotFoundError, ValueError):
            data = None
        if not valid_palette(data):
            data = analyze_image(path)
            if not valid_palette(data):
                raise ValueError("Invalid wallpaper palette")
            write_changed(entry, json.dumps(data))
        if stat.st_ctime_ns != path.stat().st_ctime_ns or (not args.wallpaper and get_current_wallpaper() != wp):
            return
        if state_file.exists() and state_file.read_bytes() != state:
            return
        accent, lum, tint, gradient = data
        updates = [hypr_colors(accent, tint, lum > 145), waybar_colors(lum, tint),
                   swaync_colors(lum, tint), rofi_colors(lum, tint),
                   cava_colors(gradient), clock_rs_color(accent)]
        apply_updates(updates)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"wallpaper-theme: {error}")
