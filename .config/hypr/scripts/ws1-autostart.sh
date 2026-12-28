#!/usr/bin/env bash
# Autostart Workspace 1 music/visualizer dashboard:
#   Top-left:    cava (wallpaper-matched gradient)
#   Bottom-left: tty-clock -c -s -C 7
#   Right half:  Aeri (ytm-rs)

set -u

YTM_BIN=""
if [ -x "$HOME/.local/bin/ytm-rs" ]; then
    YTM_BIN="$HOME/.local/bin/ytm-rs"
elif command -v ytm-rs >/dev/null 2>&1; then
    YTM_BIN="$(command -v ytm-rs)"
fi

# 1. Start cava on Workspace 1 (fills screen initially, becomes left side once Aeri opens)
hyprctl eval 'hl.dispatch(hl.dsp.exec("[workspace 1] kitty --title cava -e cava"))' >/dev/null 2>&1 \
    || setsid -f kitty --title cava -e cava >/dev/null 2>&1

# Wait briefly for first kitty window so dwindle splits reliably
for _ in $(seq 1 25); do
    if hyprctl clients -j 2>/dev/null | grep -q '"title": "cava"'; then
        break
    fi
    sleep 0.1
done

# 2. Start Aeri (ytm-rs) on Workspace 1 (splits right half)
if [ -n "$YTM_BIN" ]; then
    hyprctl eval "hl.dispatch(hl.dsp.exec(\"[workspace 1] $YTM_BIN\"))" >/dev/null 2>&1 \
        || setsid -f "$YTM_BIN" >/dev/null 2>&1
    for _ in $(seq 1 40); do
        if hyprctl clients -j 2>/dev/null | grep -q '"class": "ytm-rs"'; then
            break
        fi
        sleep 0.1
    done
    # Move focus back to left (cava) so tty-clock splits the left column vertically
    hyprctl eval 'hl.dispatch(hl.dsp.movefocus("l"))' >/dev/null 2>&1 || true
    sleep 0.08
fi

# 3. Start clock-rs on Workspace 1 (bottom-left, adaptive color via ~/.config/clock-rs/conf.toml)
CLOCK_BIN="$(command -v clock-rs 2>/dev/null || echo "$HOME/.cargo/bin/clock-rs")"
if [ -x "$CLOCK_BIN" ]; then
    hyprctl eval "hl.dispatch(hl.dsp.exec(\"[workspace 1] kitty --title \\\"clock-rs\\\" -e $CLOCK_BIN\"))" >/dev/null 2>&1 \
        || setsid -f kitty --title "clock-rs" -e "$CLOCK_BIN" >/dev/null 2>&1
fi
