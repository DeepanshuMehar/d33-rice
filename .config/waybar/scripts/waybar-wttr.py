#!/usr/bin/env python3
"""Live IP-location weather indicator for Waybar with minimal hover tooltip & cache."""

import json
import os
from pathlib import Path
import requests

WEATHER_CODES = {
    '113': '󰖙', '116': '󰖕', '119': '󰖐', '122': '󰖐',
    '140': '󰖗', '143': '󰖑', '149': '󰖑',
    '176': '󰖗', '179': '󰖘', '182': '󰖗', '185': '󰖗',
    '200': '󰖓', '227': '󰖘', '230': '󰖘',
    '248': '󰖑', '260': '󰖑',
    '263': '󰖗', '266': '󰖗', '281': '󰖗', '284': '󰖗',
    '293': '󰖗', '296': '󰖗', '299': '󰖖', '302': '󰖖',
    '305': '󰖖', '308': '󰖖', '311': '󰖖', '314': '󰖖',
    '317': '󰖖', '320': '󰖘', '323': '󰖘', '326': '󰖘',
    '329': '󰖘', '332': '󰖘', '335': '󰖘', '338': '󰖘',
    '350': '󰖖', '353': '󰖗', '356': '󰖖', '359': '󰖖',
    '362': '󰖗', '365': '󰖖', '368': '󰖘', '371': '󰖘',
    '374': '󰖖', '377': '󰖖', '386': '󰖓', '389': '󰖓',
    '392': '󰖓', '395': '󰖓',
}

CACHE_PATH = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")) / "weather-cache.json"


def main() -> None:
    try:
        # Empty city auto-detects the current live area via IP
        weather = requests.get("https://wttr.in/?format=j1", timeout=8).json()
        CACHE_PATH.write_text(json.dumps(weather))
    except Exception:
        if CACHE_PATH.exists():
            weather = json.loads(CACHE_PATH.read_text())
        else:
            print(json.dumps({"text": "󰖐 --°C", "tooltip": "Weather unavailable"}))
            return

    cur = weather["current_condition"][0]
    area_info = (weather.get("nearest_area") or [{}])[0]
    city = (area_info.get("areaName") or [{"value": "Local"}])[0]["value"]
    region = (area_info.get("region") or [{"value": ""}])[0]["value"]
    location = f"{city}, {region}" if region and region != city else city

    code = cur["weatherCode"]
    icon = WEATHER_CODES.get(code, "󰖐")
    temp = cur["temp_C"]
    feels = cur["FeelsLikeC"]
    desc = cur["weatherDesc"][0]["value"].strip()
    wind = cur["windspeedKmph"]
    humidity = cur["humidity"]

    tooltip = (
        f"<b>{location}</b>\n"
        f"{icon}  {temp}°C (feels {feels}°C) · {desc}\n"
        f"Wind: {wind} km/h  ·  Humidity: {humidity}%\n"
        f"<small>Left-click: Today  ·  Right-click: 7-Day</small>"
    )

    print(json.dumps({"text": f"{icon} {temp}°C", "tooltip": tooltip}))


if __name__ == "__main__":
    main()
