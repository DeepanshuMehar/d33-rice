#!/usr/bin/env python3

import json
import requests
from datetime import datetime

WEATHER_CODES = {
    '113': '󰖙',  # Sunny / Clear
    '116': '󰖕',  # Partly cloudy
    '119': '󰖐',  # Cloudy
    '122': '󰖐',  # Overcast
    '140': '󰖗',  # Showers
    '143': '󰖑',  # Mist
    '149': '󰖑',  # Smoky haze
    '176': '󰖗',  # Patchy rain
    '179': '󰖘',  # Patchy snow
    '182': '󰖗',  # Patchy sleet
    '185': '󰖗',  # Patchy freezing drizzle
    '200': '󰖓',  # Thundery outbreaks
    '227': '󰖘',  # Blowing snow
    '230': '󰖘',  # Blizzard
    '248': '󰖑',  # Fog
    '260': '󰖑',  # Freezing fog
    '263': '󰖗',  # Patchy light drizzle
    '266': '󰖗',  # Light drizzle
    '281': '󰖗',  # Freezing drizzle
    '284': '󰖗',  # Heavy freezing drizzle
    '293': '󰖗',  # Patchy light rain
    '296': '󰖗',  # Light rain
    '299': '󰖖',  # Moderate rain at times
    '302': '󰖖',  # Moderate rain
    '305': '󰖖',  # Heavy rain at times
    '308': '󰖖',  # Heavy rain
    '311': '󰖖',  # Light freezing rain
    '314': '󰖖',  # Moderate/heavy freezing rain
    '317': '󰖖',  # Light sleet
    '320': '󰖘',  # Moderate/heavy sleet
    '323': '󰖘',  # Patchy light snow
    '326': '󰖘',  # Light snow
    '329': '󰖘',  # Patchy moderate snow
    '332': '󰖘',  # Moderate snow
    '335': '󰖘',  # Patchy heavy snow
    '338': '󰖘',  # Heavy snow
    '350': '󰖖',  # Ice pellets
    '353': '󰖗',  # Light rain shower
    '356': '󰖖',  # Moderate/heavy rain shower
    '359': '󰖖',  # Torrential rain shower
    '362': '󰖗',  # Light sleet showers
    '365': '󰖖',  # Moderate/heavy sleet showers
    '368': '󰖘',  # Light snow showers
    '371': '󰖘',  # Moderate/heavy snow showers
    '374': '󰖖',  # Light ice pellets
    '377': '󰖖',  # Moderate/heavy ice pellets
    '386': '󰖓',  # Patchy light rain with thunder
    '389': '󰖓',  # Moderate/heavy rain with thunder
    '392': '󰖓',  # Patchy light snow with thunder
    '395': '󰖓',  # Moderate/heavy snow with thunder
}

data = {}

city = "Noida"

weather = requests.get(f"https://wttr.in/{city}?format=j1").json()


def format_time(time):
    return time.replace("00", "").zfill(2)


def format_temp(temp):
    return (temp + "°").ljust(3)


def format_chances(hour):
    chances = {
        "chanceoffog": "Fog",
        "chanceoffrost": "Frost",
        "chanceofovercast": "Overcast",
        "chanceofrain": "Rain",
        "chanceofsnow": "Snow",
        "chanceofsunshine": "Sunshine",
        "chanceofthunder": "Thunder",
        "chanceofwindy": "Wind"
    }

    conditions = []
    for event in chances.keys():
        if int(hour[event]) > 0:
            conditions.append(chances[event]+" "+hour[event]+"%")
    return ", ".join(conditions)

tempint = int(weather['current_condition'][0]['FeelsLikeC'])
extrachar = ''
if tempint > 0 and tempint < 10:
    extrachar = '+'


data['text'] = WEATHER_CODES.get(weather['current_condition'][0]['weatherCode'], '󰖐') + \
    " " + extrachar + weather['current_condition'][0]['FeelsLikeC'] + "°C"

data['tooltip'] = f"<b>{weather['current_condition'][0]['weatherDesc'][0]['value']} {weather['current_condition'][0]['temp_C']}°</b>\n"
data['tooltip'] += f"Feels like: {weather['current_condition'][0]['FeelsLikeC']}°\n"
data['tooltip'] += f"Wind: {weather['current_condition'][0]['windspeedKmph']}Km/h\n"
data['tooltip'] += f"Humidity: {weather['current_condition'][0]['humidity']}%\n"
for i, day in enumerate(weather['weather']):
    data['tooltip'] += f"\n<b>"
    if i == 0:
        data['tooltip'] += "Today, "
    if i == 1:
        data['tooltip'] += "Tomorrow, "
    data['tooltip'] += f"{day['date']}</b>\n"
    data['tooltip'] += f"⬆️ {day['maxtempC']}° ⬇️ {day['mintempC']}° "
    data['tooltip'] += f"🌅 {day['astronomy'][0]['sunrise']} 🌇 {day['astronomy'][0]['sunset']}\n"
    for hour in day['hourly']:
        if i == 0 and int(format_time(hour['time'])) < datetime.now().hour-2:
            continue
        data['tooltip'] += f"{format_time(hour['time'])} {WEATHER_CODES.get(hour['weatherCode'], '󰖐')} {format_temp(hour['FeelsLikeC'])} {hour['weatherDesc'][0]['value']}, {format_chances(hour)}\n"

print(json.dumps(data))
