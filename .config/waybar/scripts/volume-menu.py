#!/usr/bin/env python3
"""
Compact Rofi audio dropdown for Waybar pulseaudio (sink) and pulseaudio#mic (source).
Drops directly beneath the clicked icon using popup_pos.py.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import popup_pos  # noqa: E402

THEME = popup_pos.DEFAULT_THEME


def clean_desc(desc: str) -> str:
    desc = re.sub(r"^.*?HD Audio\s+", "", desc or "Unknown")
    desc = desc.replace(" (Stereo)", "").replace(" Output", "")
    return desc.strip()[:34]


def get_default(kind: str) -> str:
    cmd = ["pactl", "get-default-sink" if kind == "sink" else "get-default-source"]
    return subprocess.check_output(cmd, text=True).strip()


def list_devices(kind: str) -> list[dict]:
    cmd = ["pactl", "-f", "json", "list", "sinks" if kind == "sink" else "sources"]
    data = json.loads(subprocess.check_output(cmd, text=True))
    if kind == "source":
        data = [d for d in data if not d.get("name", "").endswith(".monitor")]
    return data


def avg_vol_pct(dev: dict) -> int:
    vols = [v.get("value_percent", "0%").rstrip("%") for v in dev.get("volume", {}).values()]
    nums = [int(v) for v in vols if v.isdigit()]
    return round(sum(nums) / len(nums)) if nums else 0


def set_default(kind: str, name: str) -> None:
    if kind == "sink":
        subprocess.run(["pactl", "set-default-sink", name], check=False)
        out = subprocess.run(["pactl", "list", "short", "sink-inputs"], capture_output=True, text=True).stdout
        for line in out.splitlines():
            idx = line.split()[0] if line.split() else ""
            if idx.isdigit():
                subprocess.run(["pactl", "move-sink-input", idx, name], check=False)
    else:
        subprocess.run(["pactl", "set-default-source", name], check=False)
        out = subprocess.run(["pactl", "list", "short", "source-outputs"], capture_output=True, text=True).stdout
        for line in out.splitlines():
            idx = line.split()[0] if line.split() else ""
            if idx.isdigit():
                subprocess.run(["pactl", "move-source-output", idx, name], check=False)


def main() -> None:
    kind = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] == "mic" else "sink"
    if kind == "mic":
        kind = "source"
        popup_id = "mic"
        module_name = "pulseaudio#mic"
        icon_on, icon_mute, label = "󰍬", "󰍭", "Mic"
    else:
        popup_id = "volume"
        module_name = "pulseaudio"
        icon_on, icon_mute, label = "󰕾", "󰝟", "Volume"

    if not popup_pos.rofi_prepare(popup_id):
        return

    try:
        target = "@DEFAULT_SINK@" if kind == "sink" else "@DEFAULT_SOURCE@"
        width = 360
        x_off, y_off = popup_pos.compute_dropdown_pos(width, module_name=module_name, y_gap=6)

        while True:
            default_name = get_default(kind)
            devices = list_devices(kind)
            cur_dev = next((d for d in devices if d["name"] == default_name), devices[0] if devices else None)
            pct = avg_vol_pct(cur_dev) if cur_dev else 0
            muted = cur_dev.get("mute", False) if cur_dev else False

            status_icon = icon_mute if muted else icon_on
            status_txt = "Muted" if muted else f"{pct}%"

            entries: list[tuple[str, str, str]] = [
                (f"{icon_on if muted else icon_mute}  {'Unmute' if muted else 'Mute'} {label} ({status_txt})", "mute", ""),
                (f"󰕾  {label} +5%", "vol", "+5%"),
                (f"󰖀  {label} -5%", "vol", "-5%"),
                (f"󰓅  Set 100%", "abs", "100%"),
                (f"󰕾  Set 75%", "abs", "75%"),
                (f"󰖀  Set 50%", "abs", "50%"),
                (f"󰕿  Set 25%", "abs", "25%"),
            ]
            for d in devices:
                mark = "✔ " if d["name"] == default_name else "  "
                entries.append((f"{mark}{clean_desc(d.get('description', d['name']))}", "dev", d["name"]))
            entries.append(("󰒓  Open pavucontrol", "mixer", ""))

            lines = min(11, len(entries))
            height = min(380, 74 + lines * 33)
            override = (
                f"window {{ width: {width}px; height: {height}px; "
                f"location: north west; anchor: north west; "
                f"x-offset: {x_off}px; y-offset: {y_off}px; border-radius: 14px; }} "
                f"listview {{ lines: {lines}; }} "
                'element { padding: 6px 10px; } element-text { font: "JetBrainsMono Nerd Font 10"; }'
            )
            res = subprocess.run(
                [
                    "rofi", "-dmenu", "-i", "-no-custom",
                    "-p", f"{status_icon} {label} · {status_txt}",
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

            if action == "mute":
                subprocess.run(["pactl", f"set-{kind}-mute", target, "toggle"], check=False)
                continue
            if action == "vol":
                wp_target = "@DEFAULT_AUDIO_SINK@" if kind == "sink" else "@DEFAULT_AUDIO_SOURCE@"
                if arg == "+5%":
                    subprocess.run(["wpctl", "set-volume", "-l", "1.0", wp_target, "5%+"], check=False)
                else:
                    subprocess.run(["wpctl", "set-volume", wp_target, "5%-"], check=False)
                continue
            if action == "abs":
                subprocess.run(["pactl", f"set-{kind}-volume", target, arg], check=False)
                if muted:
                    subprocess.run(["pactl", f"set-{kind}-mute", target, "0"], check=False)
                continue
            if action == "dev":
                set_default(kind, arg)
                subprocess.run(["notify-send", f"{label} Output" if kind == "sink" else f"{label} Input", f"Switched to {chosen.strip('✔ ')}", "-t", "1400"], check=False)
                return
            if action == "mixer":
                cmd = ["pavucontrol"] if kind == "sink" else ["pavucontrol", "-t", "4"]
                subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
                return
    finally:
        popup_pos.rofi_cleanup(popup_id)


if __name__ == "__main__":
    main()
