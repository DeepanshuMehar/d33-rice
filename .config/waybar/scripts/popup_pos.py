#!/usr/bin/env python3
"""
Shared dropdown positioning and toggle helper for Waybar Rofi popups.

Computes exact logical (x, y) offsets so a Rofi popup drops directly beneath
the clicked Waybar icon using live GTK3 module geometry (waybar-pacman.sock)
and Hyprland cursor coordinates, clamped cleanly inside the monitor width.
"""

import json
import os
import signal
import socket
import subprocess
import sys
from pathlib import Path

RUNTIME_DIR = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
SOCK_PATH = RUNTIME_DIR / "waybar-pacman.sock"
POPUP_STATE = RUNTIME_DIR / "waybar-popup.state"
CONFIG_PATH = Path.home() / ".config/waybar/config.jsonc"
DEFAULT_THEME = str(Path.home() / ".config/rofi/theme-switcher/theme.rasi")


def _get_cursor_pos() -> tuple[int, int] | None:
    try:
        out = subprocess.check_output(["hyprctl", "cursorpos"], text=True, timeout=0.6).strip()
        x_str, y_str = out.split(",")
        return int(float(x_str.strip())), int(float(y_str.strip()))
    except Exception:
        return None


def _get_monitor_width() -> int:
    try:
        out = subprocess.check_output(["hyprctl", "monitors", "-j"], text=True, timeout=0.6)
        mons = json.loads(out)
        for m in mons:
            if m.get("focused"):
                scale = float(m.get("scale") or 1.0)
                return round(float(m["width"]) / scale)
        if mons:
            scale = float(mons[0].get("scale") or 1.0)
            return round(float(mons[0]["width"]) / scale)
    except Exception:
        pass
    return 1600


def _query_waybar_modules() -> tuple[int, int, list[tuple[int, int, int, int]]]:
    """Returns (bar_w, bar_h, [(x, y, w, h), ...]) or (0, 0, []) if unavailable."""
    if not SOCK_PATH.exists():
        return 0, 0, []
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(0.35)
    try:
        s.connect(str(SOCK_PATH))
        s.sendall(b"QUERY\n")
        chunks = []
        while True:
            data = s.recv(65536)
            if not data:
                break
            chunks.append(data)
            if b"END\n" in data:
                break
    except Exception:
        return 0, 0, []
    finally:
        s.close()

    bar_w, bar_h = 0, 0
    mods: list[tuple[int, int, int, int]] = []
    for line in b"".join(chunks).decode(errors="replace").splitlines():
        parts = line.split()
        if not parts:
            continue
        if parts[0] == "WIN" and len(parts) >= 3:
            bar_w, bar_h = int(parts[1]), int(parts[2])
        elif parts[0] == "MOD" and len(parts) >= 6:
            mods.append((int(parts[2]), int(parts[3]), int(parts[4]), int(parts[5])))
    return bar_w, bar_h, mods


def _find_module_center_by_name(module_name: str, mods: list[tuple[int, int, int, int]]) -> int | None:
    if not module_name or not mods or not CONFIG_PATH.exists():
        return None
    try:
        import re
        raw = "\n".join(
            ln for ln in CONFIG_PATH.read_text().splitlines()
            if not ln.lstrip().startswith("//")
        )
        raw = re.sub(r",\s*([}\]])", r"\1", raw)
        cfg = json.loads(raw)
        ordered = (
            list(cfg.get("modules-left", []))
            + list(cfg.get("modules-center", []))
            + list(cfg.get("modules-right", []))
        )
        if len(ordered) == len(mods) and module_name in ordered:
            x, _y, w, _h = mods[ordered.index(module_name)]
            return x + w // 2
        # If mpris or another center module is hidden, try matching right-side tail
        right = list(cfg.get("modules-right", []))
        if module_name in right and len(mods) >= len(right):
            tail_idx = len(mods) - len(right) + right.index(module_name)
            x, _y, w, _h = mods[tail_idx]
            return x + w // 2
    except Exception:
        pass
    return None


def compute_dropdown_pos(popup_w: int, module_name: str = "", y_gap: int = 6, margin: int = 8, prefer_module: bool = False) -> tuple[int, int]:
    """Compute logical (x_offset, y_offset) relative to Rofi's layer below Waybar."""
    bar_w, bar_h, mods = _query_waybar_modules()
    win_w = bar_w if bar_w > 0 else _get_monitor_width()
    bar_h_eff = bar_h if bar_h > 0 else 40

    anchor_cx = _find_module_center_by_name(module_name, mods) if prefer_module else None
    cur = _get_cursor_pos()

    # 1. Best match: live Waybar module under the cursor
    if anchor_cx is None and cur and mods and cur[1] <= bar_h_eff + 24:
        cx = cur[0]
        for x, _y, w, _h in mods:
            if x <= cx <= x + w:
                anchor_cx = x + w // 2
                break

    # 2. Match by configured module name if cursor isn't over the bar
    if anchor_cx is None and module_name and mods:
        anchor_cx = _find_module_center_by_name(module_name, mods)

    # 3. Fallback to cursor x when on the bar without socket
    if anchor_cx is None and cur and cur[1] <= bar_h_eff + 24:
        anchor_cx = cur[0]

    # 4. Final fallback: flush near right edge
    if anchor_cx is None:
        return max(margin, win_w - popup_w - margin), y_gap

    x_off = round(anchor_cx - popup_w / 2)
    x_off = max(margin, min(x_off, win_w - popup_w - margin))
    return x_off, y_gap


def rofi_prepare(kind: str) -> bool:
    """
    Toggle off if the exact same popup kind is currently open (returns False).
    Otherwise close any other open Rofi popup and mark this kind active (returns True).
    """
    rofi_running = subprocess.run(["pgrep", "-x", "rofi"], capture_output=True).returncode == 0
    prev_kind = ""
    if POPUP_STATE.exists():
        try:
            prev_kind = POPUP_STATE.read_text().strip()
        except Exception:
            prev_kind = ""

    if rofi_running:
        subprocess.run(["pkill", "-x", "rofi"], stderr=subprocess.DEVNULL)
        if prev_kind == kind:
            POPUP_STATE.unlink(missing_ok=True)
            return False
        # Give Hyprland a moment to destroy the previous layer surface
        import time
        for _ in range(10):
            if subprocess.run(["pgrep", "-x", "rofi"], capture_output=True).returncode != 0:
                break
            time.sleep(0.02)

    try:
        POPUP_STATE.write_text(kind)
    except Exception:
        pass
    return True


def rofi_cleanup(kind: str) -> None:
    try:
        if POPUP_STATE.exists() and POPUP_STATE.read_text().strip() == kind:
            POPUP_STATE.unlink(missing_ok=True)
    except Exception:
        pass


def build_theme_str(popup_w: int, popup_h: int, lines: int, module_name: str = "", y_gap: int = 6, font: str = "JetBrainsMono Nerd Font 10") -> str:
    x_off, y_off = compute_dropdown_pos(popup_w, module_name=module_name, y_gap=y_gap)
    height_part = f"height: {popup_h}px; " if popup_h > 0 else ""
    return (
        f"window {{ width: {popup_w}px; {height_part}"
        f"location: north west; anchor: north west; "
        f"x-offset: {x_off}px; y-offset: {y_off}px; border-radius: 14px; }} "
        f"mainbox {{ padding: 12px; spacing: 4px; }} "
        f'prompt {{ font: "JetBrainsMono Nerd Font 11"; }} '
        f"listview {{ lines: {lines}; dynamic: true; fixed-height: false; spacing: 4px; }} "
        f'element {{ padding: 6px 10px; }} element-text {{ font: "{font}"; }}'
    )


def main() -> None:
    args = sys.argv[1:]
    if not args:
        print("1200 6")
        return
    if args[0] == "--prepare" and len(args) >= 2:
        sys.exit(0 if rofi_prepare(args[1]) else 1)
    if args[0] == "--cleanup" and len(args) >= 2:
        rofi_cleanup(args[1])
        return

    popup_w = int(args[0])
    module_name = args[1] if len(args) >= 2 else ""
    y_gap = int(args[2]) if len(args) >= 3 else 6
    x_off, y_off = compute_dropdown_pos(popup_w, module_name=module_name, y_gap=y_gap)
    print(f"{x_off} {y_off}")


if __name__ == "__main__":
    main()
