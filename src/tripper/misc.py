"""Free, keyless helpers: geocoding + weather (Open-Meteo), currency (Frankfurter)."""
from __future__ import annotations

import statistics
from datetime import date, timedelta
from functools import lru_cache

import httpx

from .quota import for_api

GEOCODE = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST = "https://api.open-meteo.com/v1/forecast"
ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
FX = "https://api.frankfurter.dev/v1/latest"
FORECAST_DAYS = 15
DAILY = "temperature_2m_max,temperature_2m_min,precipitation_sum,daylight_duration"


def geocode(city: str, country: str | None = None) -> dict:
    """Best match for a place name; pass an ISO country code to disambiguate (Vík IS vs Vik NO)."""
    params = {"name": city, "count": 1, "language": "en"}
    if country:
        params["countryCode"] = country.upper()
    for_api("open_meteo").reserve()
    r = httpx.get(GEOCODE, params=params, timeout=20)
    r.raise_for_status()
    res = r.json().get("results") or []
    if not res:
        raise ValueError(f"Could not geocode {city!r}" + (f" in {country}" if country else ""))
    g = res[0]
    return {"name": g["name"], "country": g.get("country"), "lat": g["latitude"], "lon": g["longitude"]}


def weather(city: str, start: str, end: str, today: date | None = None, country: str | None = None) -> dict:
    """Forecast if within range, otherwise a 5-year average for the same calendar days."""
    g = geocode(city, country)
    s, e = date.fromisoformat(start), date.fromisoformat(end)
    today = today or date.today()
    base = {"latitude": g["lat"], "longitude": g["lon"], "daily": DAILY, "timezone": "auto"}
    if (e - today).days <= FORECAST_DAYS:
        for_api("open_meteo").reserve()
        r = httpx.get(FORECAST, params={**base, "start_date": start, "end_date": end}, timeout=20)
        r.raise_for_status()
        d = r.json()["daily"]
        return {"city": g, "kind": "forecast", "days": [
            {"date": t, "max": mx, "min": mn, "rain_mm": p, "daylight_h": round(dl / 3600, 1) if dl else None}
            for t, mx, mn, p, dl in zip(d["time"], d["temperature_2m_max"], d["temperature_2m_min"], d["precipitation_sum"],
                                        d.get("daylight_duration") or [None] * len(d["time"]))
        ]}
    highs, lows, rain, daylight, wet_days, n_days = [], [], [], [], 0, 0
    for back in range(1, 6):
        try:
            ps, pe = s.replace(year=s.year - back), e.replace(year=e.year - back)
        except ValueError:  # Feb 29
            ps, pe = (s - timedelta(days=1)).replace(year=s.year - back), e.replace(year=e.year - back)
        for_api("open_meteo").reserve()
        r = httpx.get(ARCHIVE, params={**base, "start_date": ps.isoformat(), "end_date": pe.isoformat()}, timeout=30)
        r.raise_for_status()
        d = r.json()["daily"]
        highs += [x for x in d["temperature_2m_max"] if x is not None]
        lows += [x for x in d["temperature_2m_min"] if x is not None]
        precip = [x for x in d["precipitation_sum"] if x is not None]
        rain += precip
        daylight += [x for x in d.get("daylight_duration") or [] if x is not None]
        wet_days += sum(1 for x in precip if x >= 1.0)
        n_days += len(precip)
    return {
        "city": g,
        "kind": "5-year average for these dates",
        "avg_max_c": round(statistics.mean(highs), 1),
        "avg_min_c": round(statistics.mean(lows), 1),
        "avg_rain_mm_per_day": round(statistics.mean(rain), 1),
        "share_of_rainy_days": round(wet_days / n_days, 2) if n_days else None,
        "avg_daylight_hours": round(statistics.mean(daylight) / 3600, 1) if daylight else None,
    }


@lru_cache(maxsize=32)
def rate(src: str, dst: str) -> float:
    src, dst = src.upper(), dst.upper()
    if src == dst:
        return 1.0
    r = httpx.get(FX, params={"base": src, "symbols": dst}, timeout=20)
    r.raise_for_status()
    return float(r.json()["rates"][dst])


def convert(amount: float, src: str, dst: str) -> float:
    return round(amount * rate(src, dst), 2)
