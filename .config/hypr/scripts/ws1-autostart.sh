#!/usr/bin/env bash
# Workspace 1: Cava above clock-rs on the left, Aeri on the right.
set -eu
# Login only; a second invocation must not build the dashboard twice.
exec 9>"${XDG_RUNTIME_DIR:?}/hypr/${HYPRLAND_INSTANCE_SIGNATURE:?}/dashboard.lock"
flock -n 9 || exit 0
python3 "$HOME/.config/hypr/scripts/wallpaper-theme.py" --sync-cava-fps 9>&- &
# The power update may wait for palette work without delaying dashboard windows.

# Read only the matching fields; repl returns a value, eval dispatches an action.
has_window() {
    local reply
    reply=$(hyprctl repl "(function() for _,w in ipairs(hl.get_windows()) do if $1 then return true end end return false end)()") || return 1
    [[ $reply == true ]]
}

wait_window() {
    local condition=$1 delay
    for delay in 0.05 0.1 0.2 0.4 0.6 0.8 1.0 1.0; do
        has_window "$condition" && return 0
        sleep "$delay"
    done
    has_window "$condition"
}

if ! has_window 'w.class == "kitty-cava"'; then
    hyprctl eval 'hl.exec_cmd("kitty --single-instance --instance-group dashboard --class kitty-cava --title cava -e cava", {workspace="1"})'
fi
wait_window 'w.class == "kitty-cava"' || :

if [[ -x $HOME/.local/bin/ytm-rs ]] || command -v ytm-rs >/dev/null; then
    if ! has_window 'w.class == "ytm-rs"'; then
        hyprctl eval 'hl.exec_cmd([[if test -x "$HOME/.local/bin/ytm-rs"; then exec "$HOME/.local/bin/ytm-rs"; else exec ytm-rs; fi]], {workspace="1"})'
    fi
    if wait_window 'w.class == "ytm-rs" and w.workspace and w.workspace.id == 1'; then
        hyprctl eval 'local ws=hl.get_active_workspace(); if ws and ws.id == 1 then hl.dispatch(hl.dsp.focus({direction="left"})) end'
    fi
fi

if [[ -x $HOME/.cargo/bin/clock-rs ]] || command -v clock-rs >/dev/null; then
    if ! has_window 'w.class == "kitty-clock"'; then
        hyprctl eval 'hl.exec_cmd([[if command -v clock-rs >/dev/null; then exec kitty --single-instance --instance-group dashboard --class kitty-clock --title clock-rs -e clock-rs; else exec kitty --single-instance --instance-group dashboard --class kitty-clock --title clock-rs -e "$HOME/.cargo/bin/clock-rs"; fi]], {workspace="1"})'
    fi
    wait_window 'w.class == "kitty-clock" and w.workspace and w.workspace.id == 1' || :
fi

python3 "$HOME/.config/hypr/scripts/ws1-layout.py" >/dev/null 2>&1 || :
