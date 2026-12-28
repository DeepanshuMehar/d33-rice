#!/usr/bin/env python3
"""Live IP-location weather string for hyprlock, sharing cache with waybar-wttr.py."""

import json
import os
import time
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


def load_weather() -> dict | None:
    try:
        if CACHE_PATH.exists() and (time.time() - CACHE_PATH.stat().st_mtime) < 900:
            return json.loads(CACHE_PATH.read_text())
    except Exception:
        pass
    try:
        data = requests.get("https://wttr.in/?format=j1", timeout=6).json()
        CACHE_PATH.write_text(json.dumps(data))
        return data
    except Exception:
        try:
            if CACHE_PATH.exists():
                return json.loads(CACHE_PATH.read_text())
        except Exception:
            pass
    return None


def main() -> None:
    weather = load_weather()
    if not weather:
        print("󰖐 --°C")
        return

    cur = weather["current_condition"][0]
    area = (weather.get("nearest_area") or [{}])[0]
    city = (area.get("areaName") or [{"value": "Local"}])[0]["value"]
    icon = WEATHER_CODES.get(cur["weatherCode"], "󰖐")
    temp = cur["temp_C"]
    print(f"{city} {icon} {temp}°C")


if __name__ == "__main__":
    main()
