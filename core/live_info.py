# ============================================================
# FLUTTERSHY — ЖИВЫЕ ДАННЫЕ: ПОГОДА И ПРАЗДНИКИ
# Погода: Open-Meteo (без ключа). Нужны координаты в окружении:
#   FLUTTERSHY_LAT, FLUTTERSHY_LON. Без них или без сети бот честно
#   говорит, что не может посмотреть погоду, и ничего не выдумывает.
# Праздники: пакет holidays, если установлен. Иначе — честный отказ.
# ============================================================

import json
import os
import re
import urllib.error
import urllib.request
from datetime import date, datetime

try:
    from cachetools import TTLCache
    _weather_cache = TTLCache(maxsize=4, ttl=15 * 60)
except ImportError:  # без пакета кэш просто не используется
    _weather_cache = None

try:
    import httpx
except ImportError:
    httpx = None

_WEATHER_Q = re.compile(r"какая погода|погода (сегодня|сейчас|завтра)?|что с погодой|будет ли дождь|какая температура")
_HOLIDAY_Q = re.compile(r"какой (сегодня )?праздник|какой сегодня праздник|сегодня праздник|праздник сегодня")


def _norm(text: str) -> str:
    return (text or "").lower().replace("ё", "е")


def _fetch_weather(lat: float, lon: float) -> dict | None:
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,weather_code,wind_speed_10m",
        "timezone": "auto",
    }
    try:
        if httpx is not None:
            response = httpx.get(url, params=params, timeout=6)
            response.raise_for_status()
            data = response.json()
        else:
            query = "&".join(f"{k}={v}" for k, v in params.items())
            with urllib.request.urlopen(f"{url}?{query}", timeout=6) as response:
                data = json.loads(response.read().decode("utf-8"))
    except Exception:
        return None
    return data.get("current")


def _describe(code: int) -> str:
    if code == 0:
        return "ясно"
    if code in (1, 2, 3):
        return "облачно"
    if code in (45, 48):
        return "туман"
    if 51 <= code <= 67 or 80 <= code <= 82:
        return "дождь"
    if 71 <= code <= 77 or code in (85, 86):
        return "снег"
    if code >= 95:
        return "гроза"
    return "по-разному"


def weather_reply(text: str, fetch=_fetch_weather) -> str | None:
    if not _WEATHER_Q.search(_norm(text)):
        return None

    lat = os.getenv("FLUTTERSHY_LAT", "").strip()
    lon = os.getenv("FLUTTERSHY_LON", "").strip()
    if not lat or not lon:
        return "Я не знаю, где ты, поэтому не могу посмотреть погоду. Выгляни в окно или проверь прогноз."

    key = (lat, lon)
    current = _weather_cache.get(key) if _weather_cache is not None else None
    if current is None:
        current = fetch(float(lat), float(lon))
        if current and _weather_cache is not None:
            _weather_cache[key] = current
    if not current:
        return "Сейчас не получается узнать погоду. Попробуй чуть позже или посмотри в приложении."

    temp = round(current.get("temperature_2m", 0))
    wind = round(current.get("wind_speed_10m", 0))
    sky = _describe(int(current.get("weather_code", -1)))
    return f"Сейчас около {temp}°, {sky}, ветер примерно {wind} м/с."


def holiday_reply(text: str, today: date | None = None) -> str | None:
    if not _HOLIDAY_Q.search(_norm(text)):
        return None

    try:
        import holidays
    except ImportError:
        return "Я не слежу за праздниками, посмотри календарь."

    day = today or datetime.now().date()
    country = os.getenv("FLUTTERSHY_HOLIDAY_COUNTRY", "RU").strip() or "RU"
    try:
        calendar = holidays.country_holidays(country, years=day.year)
    except Exception:
        return "Я не слежу за праздниками, посмотри календарь."

    name = calendar.get(day)
    if name:
        return f"Сегодня праздник: {name}."
    return "Сегодня обычный день, без праздников."
