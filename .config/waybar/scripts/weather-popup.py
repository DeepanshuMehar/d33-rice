#!/usr/bin/env python3
"""
Rofi weather dropdown popups for Waybar custom/weather:
  today — basic details for today only (left-click)
  week  — advanced 7-day forecast via Open-Meteo (right-click)
Drops directly below the live weather icon via popup_pos.py.
"""

import json
import os
import subprocess
import sys
import textwrap
from datetime import datetime
from pathlib import Path
import requests

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import popup_pos  # noqa: E402

THEME = popup_pos.DEFAULT_THEME
CACHE_PATH = popup_pos.RUNTIME_DIR / "weather-cache.json"
WEEK_CACHE_PATH = popup_pos.RUNTIME_DIR / "weather-week-cache.json"

WTTR_ICONS = {
    '113': '󰖙', '116': '󰖕', '119': '󰖐', '122': '󰖐',
    '140': '󰖗', '143': '󰖑', '149': '󰖑', '176': '󰖗',
    '200': '󰖓', '248': '󰖑', '260': '󰖑', '263': '󰖗',
    '266': '󰖗', '293': '󰖗', '296': '󰖗', '299': '󰖖',
    '302': '󰖖', '305': '󰖖', '308': '󰖖', '353': '󰖗',
    '356': '󰖖', '359': '󰖖', '386': '󰖓', '389': '󰖓',
}

WMO_DESC = {
    0: ("󰖙", "Clear"), 1: ("󰖕", "Mainly Clear"), 2: ("󰖕", "Partly Cloudy"), 3: ("󰖐", "Overcast"),
    45: ("󰖑", "Fog"), 48: ("󰖑", "Rime Fog"),
    51: ("󰖗", "Light Drizzle"), 53: ("󰖗", "Drizzle"), 55: ("󰖗", "Dense Drizzle"),
    61: ("󰖖", "Light Rain"), 63: ("󰖖", "Rain"), 65: ("󰖖", "Heavy Rain"),
    71: ("󰖘", "Light Snow"), 73: ("󰖘", "Snow"), 75: ("󰖘", "Heavy Snow"),
    80: ("󰖗", "Rain Showers"), 81: ("󰖖", "Showers"), 82: ("󰖖", "Heavy Showers"),
    95: ("󰖓", "Thunderstorm"), 96: ("󰖓", "T-Storm Hail"), 99: ("󰖓", "Severe T-Storm"),
}


def load_wttr() -> dict:
    try:
        if CACHE_PATH.exists():
            return json.loads(CACHE_PATH.read_text())
    except Exception:
        pass
    data = requests.get("https://wttr.in/?format=j1", timeout=8).json()
    CACHE_PATH.write_text(json.dumps(data))
    return data


def _wrap_lines(lines: list[str], width: int = 44) -> list[str]:
    out: list[str] = []
    for line in lines:
        if len(line) <= width:
            out.append(line)
        else:
            out.extend(textwrap.wrap(line, width=width, subsequent_indent="  "))
    return out


def show_rofi(kind: str, title: str, lines: list[str], width: int = 420, height: int = 0) -> None:
    if not popup_pos.rofi_prepare(kind):
        return
    try:
        wrapped = _wrap_lines(lines, width=44)
        override = popup_pos.build_theme_str(
            width,
            height,
            min(14, max(4, len(wrapped))),
            module_name="custom/weather",
            y_gap=6,
            font="JetBrainsMono Nerd Font 10",
        )
        subprocess.run(
            ["rofi", "-dmenu", "-i", "-no-custom", "-p", title, "-theme", THEME, "-theme-str", override],
            input="\n".join(wrapped),
            text=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    finally:
        popup_pos.rofi_cleanup(kind)


def show_today() -> None:
    w = load_wttr()
    cur = w["current_condition"][0]
    today = w["weather"][0]
    area = (w.get("nearest_area") or [{}])[0]
    city = (area.get("areaName") or [{"value": "Local"}])[0]["value"]
    region = (area.get("region") or [{"value": ""}])[0]["value"]
    loc = f"{city}, {region}" if region and region != city else city
    astro = today["astronomy"][0]
    icon = WTTR_ICONS.get(cur["weatherCode"], "󰖐")

    lines = [
        f"{icon}  {loc} — {cur['temp_C']}°C (feels {cur['FeelsLikeC']}°C)",
        f"Condition   : {cur['weatherDesc'][0]['value'].strip()}",
        f"High / Low  : {today['maxtempC']}°C / {today['mintempC']}°C",
        f"Humidity    : {cur['humidity']}%  ·  Wind: {cur['windspeedKmph']} km/h ({cur['winddir16Point']})",
        f"UV Index    : {cur.get('uvIndex', '--')}  ·  Visibility: {cur.get('visibility', '--')} km",
        f"Sun         : ↑ {astro['sunrise']}  ↓ {astro['sunset']}",
        "── TODAY HOURLY ────────────────────────────",
    ]
    now_h = datetime.now().hour
    for h in today["hourly"]:
        hh = int(h["time"].replace("00", "") or "0")
        if hh + 2 < now_h:
            continue
        hi = WTTR_ICONS.get(h["weatherCode"], "󰖐")
        rain = h.get("chanceofrain", "0")
        lines.append(
            f"{hh:02d}:00  {hi}  {h['tempC']:>3}°C · {h['weatherDesc'][0]['value'].strip():<16} rain {rain}%"
        )
    show_rofi("weather-today", f"󰖕 Today · {city}", lines, width=420, height=0)


def show_week() -> None:
    w = load_wttr()
    area = (w.get("nearest_area") or [{}])[0]
    city = (area.get("areaName") or [{"value": "Local"}])[0]["value"]
    lat = area.get("latitude", "")
    lon = area.get("longitude", "")

    if not lat or not lon:
        show_rofi("weather-week", "󰖕 7-Day Forecast", ["Location coordinates unavailable."], width=420, height=0)
        return

    import time
    data = None
    try:
        if WEEK_CACHE_PATH.exists() and (time.time() - WEEK_CACHE_PATH.stat().st_mtime) < 1800:
            data = json.loads(WEEK_CACHE_PATH.read_text())
    except Exception:
        data = None
    if data is None:
        url = (
            f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
            "&daily=weather_code,temperature_2m_max,temperature_2m_min,"
            "precipitation_probability_max,uv_index_max,wind_speed_10m_max,sunrise,sunset"
            "&timezone=auto&forecast_days=7"
        )
        data = requests.get(url, timeout=8).json()
        try:
            WEEK_CACHE_PATH.write_text(json.dumps(data))
        except Exception:
            pass
    d = data["daily"]
    lines = [
        f"󰖕  {city} — 7-Day Forecast",
        "Day    Icon Condition    Min/Max Rain Wind",
        "───────────────────────────────────────────",
    ]
    for i, day_str in enumerate(d["time"]):
        dt = datetime.strptime(day_str, "%Y-%m-%d")
        label = "Today" if i == 0 else dt.strftime("%a %d")
        ico, desc = WMO_DESC.get(d["weather_code"][i], ("󰖐", "Cloudy"))
        desc_short = desc if len(desc) <= 12 else desc[:11] + "…"
        tmin = round(d["temperature_2m_min"][i])
        tmax = round(d["temperature_2m_max"][i])
        rain = d["precipitation_probability_max"][i]
        wind = round(d["wind_speed_10m_max"][i])
        lines.append(
            f"{label:<6} {ico}   {desc_short:<12} {tmin:>2}/{tmax:<2}° {rain:>3}% {wind:>2}km"
        )
    lines.append("───────────────────────────────────────────")
    sr0 = d["sunrise"][0].split("T")[-1]
    ss0 = d["sunset"][0].split("T")[-1]
    lines.append(f"Sun: ↑ {sr0}  ↓ {ss0}  (Esc/Enter to close)")
    show_rofi("weather-week", f"󰖕 7-Day · {city}", lines, width=420, height=0)


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "today"
    try:
        if mode == "week":
            show_week()
        else:
            show_today()
    except Exception as exc:
        show_rofi("weather-err", "Weather Error", [str(exc)], width=420, height=0)


if __name__ == "__main__":
    main()
