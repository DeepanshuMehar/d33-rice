#!/usr/bin/env bash
# Compact Rofi Wi-Fi manager with frosted blur theme & Edit Connections (Kool-Dots style)

THEME="$HOME/.config/rofi/applauncher/theme.rasi"
ROFI_OVERRIDE='window { width: 380px; height: 340px; location: north east; anchor: north east; x-offset: -12px; y-offset: 44px; border-radius: 12px; } listview { lines: 8; }'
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

    wifi_list=$(nmcli --fields "IN-USE,SECURITY,SIGNAL,SSID" device wifi list --rescan auto | sed 1d | awk -F'  +' '
    {
        inuse = ($1 ~ /\*/) ? "✔ " : "  "
        sec = ($2 != "" && $2 != "--") ? " " : " "
        sig = $3 "%"
        ssid = $4
        if (ssid != "") printf "%s%s%-26s %4s\n", inuse, sec, ssid, sig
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
        pass=$(rofi -dmenu -password -p "Password for $ssid" -theme "$THEME" -theme-str 'window { width: 380px; height: 120px; location: north east; anchor: north east; x-offset: -12px; y-offset: 44px; } listview { lines: 0; }')
        [ -z "$pass" ] && exit 0
        nmcli device wifi connect "$ssid" password "$pass" && notify-send "Wi-Fi" "Connected to $ssid" || notify-send "Wi-Fi" "Failed to connect to $ssid"
    else
        nmcli device wifi connect "$ssid" && notify-send "Wi-Fi" "Connected to $ssid" || notify-send "Wi-Fi" "Failed to connect to $ssid"
    fi
    exit 0
done
