#!/usr/bin/env bash
# Compact Rofi Wi-Fi dropdown anchored directly below the live Waybar Wi-Fi icon.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
THEME="$HOME/.config/rofi/theme-switcher/theme.rasi"
POPUP_POS="$SCRIPT_DIR/popup_pos.py"
POPUP_W=360

"$POPUP_POS" --prepare wifi || exit 0
trap '"$POPUP_POS" --cleanup wifi' EXIT

read -r X_OFF Y_OFF < <("$POPUP_POS" "$POPUP_W" "network" 6)
ROFI_OVERRIDE="window { width: ${POPUP_W}px; location: north west; anchor: north west; x-offset: ${X_OFF}px; y-offset: ${Y_OFF}px; border-radius: 14px; } mainbox { padding: 12px; spacing: 4px; } prompt { font: \"JetBrainsMono Nerd Font 11\"; } listview { lines: 8; dynamic: true; fixed-height: false; spacing: 4px; } element { padding: 6px 10px; } element-text { font: \"JetBrainsMono Nerd Font 10\"; }"
ROFI_CMD=(rofi -dmenu -i -p "󰖩 Wi-Fi" -theme "$THEME" -theme-str "$ROFI_OVERRIDE")

while true; do
    state=$(nmcli -fields WIFI g | sed -n '2p' | xargs)
    if [[ "$state" == "disabled" ]]; then
        choice=$(printf "󰖩  Enable Wi-Fi\n󰒓  Edit Connections" | "${ROFI_CMD[@]}")
        case "$choice" in
            *"Enable Wi-Fi"*) nmcli radio wifi on; sleep 1 ;;
            *"Edit Connections"*) nm-connection-editor & exit 0 ;;
            *) exit 0 ;;
        esac
        continue
    fi

    wifi_list=$(nmcli --fields "IN-USE,SECURITY,SIGNAL,SSID" device wifi list --rescan no | sed 1d | awk -F'  +' '
    {
        inuse = ($1 ~ /\*/) ? "✔ " : "  "
        sec = ($2 != "" && $2 != "--") ? " " : " "
        sig = $3 "%"
        ssid = $4
        if (ssid != "") {
            disp = (length(ssid) > 22) ? substr(ssid, 1, 21) "…" : ssid
            printf "%s%s%-22s %4s\n", inuse, sec, disp, sig
        }
    }')

    chosen=$(printf "󰑐  Rescan Networks\n󰒓  Edit Connections\n󰖪  Disable Wi-Fi\n%s" "$wifi_list" | "${ROFI_CMD[@]}")
    [ -z "$chosen" ] && exit 0

    case "$chosen" in
        *"Rescan Networks"*)
            nmcli device wifi rescan 2>/dev/null || true
            sleep 1
            continue
            ;;
        *"Edit Connections"*)
            nm-connection-editor &
            exit 0
            ;;
        *"Disable Wi-Fi"*)
            nmcli radio wifi off
            exit 0
            ;;
    esac

    ssid=$(echo "$chosen" | sed -E 's/^[✔ ]*[ ]+//; s/[[:space:]]+[0-9]+%$//')
    [ -z "$ssid" ] && exit 0

    if nmcli -g NAME connection show | grep -Fxq "$ssid"; then
        nmcli connection up id "$ssid" && notify-send "Wi-Fi" "Connected to $ssid" || notify-send "Wi-Fi" "Failed to connect to $ssid"
    elif [[ "$chosen" == *""* ]]; then
        pass=$(rofi -dmenu -password -p "Password · $ssid" -theme "$THEME" -theme-str "window { width: ${POPUP_W}px; location: north west; anchor: north west; x-offset: ${X_OFF}px; y-offset: ${Y_OFF}px; border-radius: 14px; } mainbox { padding: 12px; spacing: 4px; } prompt { font: \"JetBrainsMono Nerd Font 11\"; } listview { lines: 0; dynamic: true; fixed-height: false; }")
        [ -z "$pass" ] && exit 0
        nmcli device wifi connect "$ssid" password "$pass" && notify-send "Wi-Fi" "Connected to $ssid" || notify-send "Wi-Fi" "Failed to connect to $ssid"
    else
        nmcli device wifi connect "$ssid" && notify-send "Wi-Fi" "Connected to $ssid" || notify-send "Wi-Fi" "Failed to connect to $ssid"
    fi
    exit 0
done
