#!/usr/bin/env bash
# One combined hot-spot and utilization label keeps the Pac-Man module geometry.
shopt -s nullglob
hot=-1
for sensor in /sys/class/hwmon/hwmon*; do
    read -r name < "$sensor/name" || continue
    case "$name" in coretemp|k10temp|zenpower) ;; *) continue ;; esac
    for input in "$sensor"/temp*_input; do
        read -r value < "$input" || continue
        (( value > hot )) && hot=$value
    done
done
if (( hot < 0 )); then
    for zone in /sys/class/thermal/thermal_zone*; do
        read -r kind < "$zone/type" || continue
        case "$kind" in x86_pkg_temp|cpu-thermal|cpu_thermal)
            read -r value < "$zone/temp" && (( value > hot )) && hot=$value ;;
        esac
    done
fi
temp=—
(( hot >= 0 )) && temp="$((hot / 1000))°C"

read -r _ user nice system idle wait irq soft steal _ < /proc/stat
total=$((user + nice + system + idle + wait + irq + soft + steal))
busy=$((total - idle - wait))
sample="${XDG_RUNTIME_DIR:?}/hypr/${HYPRLAND_INSTANCE_SIGNATURE:?}/waybar-cpu.sample"
usage=—
if [[ -r $sample ]] && read -r prev_total prev_busy < "$sample" && (( total > prev_total )); then
    usage="$(( (100 * (busy - prev_busy) + (total - prev_total) / 2) / (total - prev_total) ))%"
else
    usage="$((100 * busy / total))%"
fi
printf '%d %d\n' "$total" "$busy" > "$sample"
printf '%s  <span size="11500" color="#fab387"></span> %s\n' "$temp" "$usage"
