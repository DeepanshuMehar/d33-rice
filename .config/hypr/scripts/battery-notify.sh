#!/usr/bin/env bash
# Event-driven battery & charger popup anchored below Waybar's battery icon (zero polling).

set -u

LOCK_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/hypr/${HYPRLAND_INSTANCE_SIGNATURE:-default}"
mkdir -p "$LOCK_DIR"
exec 9>"$LOCK_DIR/battery-notify.lock"
flock -n 9 || exit 0

OSD_POPUP="$HOME/.config/waybar/scripts/osd-popup.py"

read_battery() {
    shopt -s nullglob
    local dev status="" cap=""
    for dev in /sys/class/power_supply/*; do
        [[ -r "$dev/type" ]] || continue
        if [[ $(<"$dev/type") == "Battery" && -r "$dev/capacity" && -r "$dev/status" ]]; then
            status=$(<"$dev/status")
            cap=$(<"$dev/capacity")
            printf '%s %s\n' "$status" "$cap"
            return 0
        fi
    done
    return 1
}

init_state=$(read_battery) || exit 0
read -r prev_status prev_cap <<<"$init_state"
warn20=false
warn10=false
last_ts=0

show_battery_pill() {
    local title="$1" cap="$2" ms="${3:-2400}"
    setsid -f python3 "$OSD_POPUP" "battery" "$title" "$cap" "$ms" >/dev/null 2>&1 || true
}

while IFS= read -r _line; do
    now=$(date +%s)
    (( now == last_ts )) && continue
    state=$(read_battery) || continue
    read -r cur_status cur_cap <<<"$state"

    if [[ $cur_status != "$prev_status" ]]; then
        last_ts=$now
        if [[ $cur_status == "Charging" ]]; then
            warn20=false
            warn10=false
            show_battery_pill "󰂄  Charging ${cur_cap}%" "$cur_cap" 2400
        elif [[ $cur_status == "Full" && $prev_status == "Charging" ]]; then
            show_battery_pill "󰁹  Full 100%" 100 2200
        elif [[ $cur_status == "Discharging" ]]; then
            show_battery_pill "󰁹  On Battery ${cur_cap}%" "$cur_cap" 2400
        fi
        prev_status="$cur_status"
    fi

    if [[ $cur_status == "Discharging" ]]; then
        if (( cur_cap <= 10 )) && [[ $warn10 == false ]]; then
            warn10=true
            warn20=true
            show_battery_pill "󰂃  Critical ${cur_cap}%" "$cur_cap" 3200
            notify-send -u critical -t 4000 "󰂃  Critical Battery (${cur_cap}%)" "Plug in charger" >/dev/null 2>&1 || true
        elif (( cur_cap <= 20 )) && [[ $warn20 == false ]]; then
            warn20=true
            show_battery_pill "󰁻  Low ${cur_cap}%" "$cur_cap" 2800
        fi
    fi

    prev_cap="$cur_cap"
done < <(upower --monitor 9>&- 2>/dev/null)
