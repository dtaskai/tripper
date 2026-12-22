"""Date-window helpers: candidate (depart, return) pairs and night splits."""
from __future__ import annotations

from datetime import date, timedelta


def date_pairs(start: str, end: str, min_days: int, max_days: int, weekdays: set[int] | None = None) -> list[dict]:
    """All (depart, return) pairs inside [start, end] whose length (nights) is in range.

    weekdays: allowed departure weekdays, 0=Mon..6=Sun.
    """
    s, e = date.fromisoformat(start), date.fromisoformat(end)
    out = []
    d = s
    while d <= e:
        if weekdays is None or d.weekday() in weekdays:
            for n in range(min_days, max_days + 1):
                r = d + timedelta(days=n)
                if r <= e:
                    out.append({"depart": d.isoformat(), "return": r.isoformat(), "nights": n})
        d += timedelta(days=1)
    return out


def split_nights(depart: str, nights_per_city: list[tuple[str, int]]) -> list[dict]:
    """Turn [(city, nights), ...] into check-in/check-out dates from a departure date."""
    d = date.fromisoformat(depart)
    out = []
    for city, n in nights_per_city:
        out.append({"city": city, "checkin": d.isoformat(), "checkout": (d + timedelta(days=n)).isoformat(), "nights": n})
        d += timedelta(days=n)
    return out
