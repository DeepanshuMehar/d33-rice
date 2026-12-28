#!/usr/bin/env bash
# The session owns its bar and GTK module. Manual recovery also works if it exited.
set -eu
match=(-u "$UID" --env "HYPRLAND_INSTANCE_SIGNATURE=${HYPRLAND_INSTANCE_SIGNATURE:?}" -x waybar)
exec 9>"${XDG_RUNTIME_DIR:?}/hypr/$HYPRLAND_INSTANCE_SIGNATURE/waybar-start.lock"
flock 9
if pgrep "${match[@]}" >/dev/null; then
    case "${1:-start}" in
        reload) pkill -USR2 "${match[@]}"; exit ;;
        restart)
            pkill -TERM "${match[@]}"
            for ((i=0; i<50; i++)); do
                pgrep "${match[@]}" >/dev/null || break
                sleep .05
            done
            pgrep "${match[@]}" >/dev/null && exit 1 ;;
        *) exit ;;
    esac
fi
module="$HOME/.config/waybar/scripts/libwaybar_pacman.so"
if [[ -r $module ]]; then
    export GTK3_MODULES="$module${GTK3_MODULES:+:$GTK3_MODULES}"
fi
# Keep the startup lock until the new process is visible to a concurrent caller.
waybar 9>&- &
pid=$!
for ((i=0; i<50; i++)); do
    [[ $(<"/proc/$pid/comm") == waybar ]] && break
    kill -0 "$pid" 2>/dev/null || exit 1
    sleep .02
done
