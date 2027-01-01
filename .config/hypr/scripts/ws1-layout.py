#!/usr/bin/env python3
"""
Apply a random clean 3-pane dwindle layout to Workspace 1's dashboard windows
(kitty-cava, kitty-clock, ytm-rs) without restarting any running app.
"""

import json
import os
import random
import subprocess
import time
from pathlib import Path

LAYOUTS = [
    ("right", "cava-first"),
    ("right", "clock-first"),
    ("left", "cava-first"),
    ("left", "clock-first"),
]

STATE_FILE = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")) / "ws1-layout.state"


def hypr_json(cmd: str):
    return json.loads(subprocess.check_output(["hyprctl", cmd, "-j"], text=True))


def hypr_eval(expr: str) -> None:
    subprocess.run(["hyprctl", "eval", expr], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)


def get_ws1_windows() -> dict[str, dict]:
    found = {}
    for c in hypr_json("clients"):
        if c.get("workspace", {}).get("id") == 1 and c.get("class") in ("kitty-cava", "kitty-clock", "ytm-rs"):
            found[c["class"]] = c
    return found


def focus_addr(addr: str) -> None:
    hypr_eval(f'hl.dispatch(hl.dsp.focus({{ window = "address:{addr}" }}))')


def move_to_ws(addr: str, ws: str) -> None:
    hypr_eval(f'hl.dispatch(hl.dsp.window.move({{ workspace = "{ws}", silent = true, window = "address:{addr}" }}))')


def swap_dir(direction: str) -> None:
    hypr_eval(f'hl.dispatch(hl.dsp.window.swap({{ direction = "{direction}" }}))')


def toggle_split(addr: str) -> None:
    focus_addr(addr)
    hypr_eval('hl.dispatch(hl.dsp.layout("togglesplit"))')


def current_orientation(wins: dict[str, dict]) -> tuple[str, str]:
    ytm = wins["ytm-rs"]
    cava = wins["kitty-cava"]
    clock = wins["kitty-clock"]
    yw, yh = ytm["size"]
    yx, yy = ytm["at"]
    cx, cy = cava["at"]
    kx, ky = clock["at"]

    if yh > yw:
        side = "left" if yx < cx else "right"
        order = "cava-first" if cy <= ky else "clock-first"
    else:
        side = "top" if yy < cy else "bottom"
        order = "cava-first" if cx <= kx else "clock-first"
    return side, order


def apply_layout(target_side: str, target_order: str) -> None:
    wins = get_ws1_windows()
    if len(wins) < 3:
        return

    if hypr_json("activeworkspace").get("id", 1) != 1:
        hypr_eval("hl.dispatch(hl.dsp.focus({ workspace = 1 }))")

    ytm_addr = wins["ytm-rs"]["address"]
    cava_addr = wins["kitty-cava"]["address"]
    clock_addr = wins["kitty-clock"]["address"]

    first_addr, second_addr = (cava_addr, clock_addr) if target_order == "cava-first" else (clock_addr, cava_addr)
    first_cls = "kitty-cava" if target_order == "cava-first" else "kitty-clock"
    second_cls = "kitty-clock" if target_order == "cava-first" else "kitty-cava"
    tgt_is_lr = target_side in ("left", "right")

    # 1. Temporarily park both small panes so ytm-rs is the sole 100% root
    move_to_ws(first_addr, "special:ws1_tmp")
    move_to_ws(second_addr, "special:ws1_tmp")
    time.sleep(0.03)

    # 2. Bring first small pane back -> 50/50 split with ytm-rs
    focus_addr(ytm_addr)
    move_to_ws(first_addr, "1")
    time.sleep(0.03)

    # 3. Orient the root split (Left/Right vs Top/Bottom)
    w2 = get_ws1_windows()
    if "ytm-rs" in w2 and first_cls in w2:
        yw, yh = w2["ytm-rs"]["size"]
        cur_is_lr = yh > yw
        if cur_is_lr != tgt_is_lr:
            toggle_split(ytm_addr)
            time.sleep(0.02)
            w2 = get_ws1_windows()

        # 4. Place ytm-rs on target_side (only 2 leaves exist, so swap is exact)
        yx, yy = w2["ytm-rs"]["at"]
        fx, fy = w2[first_cls]["at"]
        if tgt_is_lr:
            cur_side = "left" if yx < fx else "right"
        else:
            cur_side = "top" if yy < fy else "bottom"
        if cur_side != target_side:
            focus_addr(ytm_addr)
            swap_dir({"left": "l", "right": "r", "top": "u", "bottom": "d"}[target_side])
            time.sleep(0.02)

    # 5. Focus first small pane (and park cursor inside it so follow_mouse=1 agrees)
    w2 = get_ws1_windows()
    if first_cls in w2:
        fx, fy = w2[first_cls]["at"]
        fw, fh = w2[first_cls]["size"]
        hypr_eval(f"hl.dispatch(hl.dsp.cursor.move({{ x = {fx + fw // 2}, y = {fy + fh // 2} }}))")
    focus_addr(first_addr)
    time.sleep(0.05)
    move_to_ws(second_addr, "1")
    time.sleep(0.06)

    # 6. Ensure sub-split orientation (stacked when ytm is L/R, side-by-side when ytm is T/B)
    w3 = get_ws1_windows()
    if first_cls in w3 and second_cls in w3:
        sub_is_stacked = abs(w3[first_cls]["at"][0] - w3[second_cls]["at"][0]) < 40
        if sub_is_stacked != tgt_is_lr:
            toggle_split(first_addr)
            time.sleep(0.02)
            w3 = get_ws1_windows()

        # 7. Ensure first is top/left of second
        if tgt_is_lr and w3[first_cls]["at"][1] > w3[second_cls]["at"][1]:
            focus_addr(first_addr)
            swap_dir("u")
        elif (not tgt_is_lr) and w3[first_cls]["at"][0] > w3[second_cls]["at"][0]:
            focus_addr(first_addr)
            swap_dir("l")

    focus_addr(ytm_addr)


def main() -> None:
    wins = get_ws1_windows()
    if len(wins) < 3:
        return

    cur = current_orientation(wins)
    prev = None
    if STATE_FILE.exists():
        try:
            parts = STATE_FILE.read_text().strip().split("|")
            if len(parts) == 2:
                prev = (parts[0], parts[1])
        except Exception:
            pass

    choices = [l for l in LAYOUTS if l != cur and l != prev] or [l for l in LAYOUTS if l != cur]
    target_side, target_order = random.choice(choices)
    apply_layout(target_side, target_order)
    try:
        STATE_FILE.write_text(f"{target_side}|{target_order}\n")
    except Exception:
        pass


if __name__ == "__main__":
    main()
