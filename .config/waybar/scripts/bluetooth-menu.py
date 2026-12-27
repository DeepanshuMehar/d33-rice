#!/usr/bin/env python3
"""
Compact Rofi Bluetooth dropdown anchored directly below the live Waybar Bluetooth icon.
"""

import re
import subprocess
import sys
import time
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import popup_pos  # noqa: E402

THEME = popup_pos.DEFAULT_THEME


def btctl(*args: str, timeout: float = 6.0) -> str:
    try:
        res = subprocess.run(["bluetoothctl", *args], capture_output=True, text=True, timeout=timeout)
        return res.stdout or ""
    except Exception:
        return ""


def is_powered() -> bool:
    return "Powered: yes" in btctl("show", timeout=2.0)


def get_paired_devices() -> list[tuple[str, str, bool, str]]:
    out = btctl("devices", "Paired", timeout=2.5)
    devices: list[tuple[str, str, bool, str]] = []
    for line in out.splitlines():
        m = re.match(r"Device\s+([0-9A-F:]{17})\s+(.+)", line.strip())
        if not m:
            continue
        mac, name = m.group(1), m.group(2).strip()
        info = btctl("info", mac, timeout=2.0)
        connected = "Connected: yes" in info
        batt_m = re.search(r"Battery Percentage:.*?\((\d+)\)", info)
        batt = f" {batt_m.group(1)}%" if batt_m else ""
        devices.append((mac, name, connected, batt))
    return devices


def main() -> None:
    if not popup_pos.rofi_prepare("bluetooth"):
        return

    try:
        width = 360
        x_off, y_off = popup_pos.compute_dropdown_pos(width, module_name="bluetooth", y_gap=6)

        while True:
            powered = is_powered()
            entries: list[tuple[str, str, str]] = []
            if powered:
                entries.append(("󰂲  Disable Bluetooth", "power", "off"))
                entries.append(("󰑐  Scan Devices (5s)", "scan", ""))
                for mac, name, connected, batt in get_paired_devices():
                    mark = "✔ " if connected else "  "
                    entries.append((f"{mark}󰂱 {name}{batt}", "toggle", f"{mac}|{name}|{int(connected)}"))
            else:
                entries.append(("󰂯  Enable Bluetooth", "power", "on"))
            entries.append(("󰒓  Open Bluetooth Manager", "gui", ""))

            lines = min(10, max(3, len(entries)))
            height = min(340, 74 + lines * 33)
            override = (
                f"window {{ width: {width}px; height: {height}px; "
                f"location: north west; anchor: north west; "
                f"x-offset: {x_off}px; y-offset: {y_off}px; border-radius: 14px; }} "
                f"listview {{ lines: {lines}; }} "
                'element { padding: 6px 10px; } element-text { font: "JetBrainsMono Nerd Font 10"; }'
            )
            prompt = "󰂱 Bluetooth" if powered else "󰂲 Bluetooth (Off)"
            res = subprocess.run(
                [
                    "rofi", "-dmenu", "-i", "-no-custom",
                    "-p", prompt,
                    "-theme", THEME,
                    "-theme-str", override,
                ],
                input="\n".join(e[0] for e in entries),
                text=True,
                capture_output=True,
            )
            chosen = res.stdout.strip()
            if not chosen:
                return

            match = next((e for e in entries if e[0] == chosen), None)
            if not match:
                return
            _lbl, action, arg = match

            if action == "power":
                btctl("power", arg, timeout=3.0)
                time.sleep(0.5)
                continue
            if action == "scan":
                subprocess.run(["notify-send", "Bluetooth", "Scanning for 5 seconds...", "-t", "2000"], check=False)
                subprocess.run(["bluetoothctl", "--timeout", "5", "scan", "on"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                continue
            if action == "toggle":
                mac, name, was_conn = arg.split("|", 2)
                if was_conn == "1":
                    btctl("disconnect", mac, timeout=6.0)
                    subprocess.run(["notify-send", "Bluetooth", f"Disconnected {name}", "-t", "1600"], check=False)
                else:
                    out = btctl("connect", mac, timeout=10.0)
                    ok = "Connection successful" in out or "Connected: yes" in btctl("info", mac, timeout=2.0)
                    msg = f"Connected to {name}" if ok else f"Failed to connect to {name}"
                    subprocess.run(["notify-send", "Bluetooth", msg, "-t", "1800"], check=False)
                return
            if action == "gui":
                subprocess.Popen(["blueman-manager"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
                return
    finally:
        popup_pos.rofi_cleanup("bluetooth")


if __name__ == "__main__":
    main()
