"""Car mode: rental days, fuel cost and multi-stop driving plans (no rental API exists; rates come from scouts)."""
from __future__ import annotations

import math
from datetime import datetime
from typing import Callable

GRACE_MINUTES = 59  # most rental companies allow ~1 h before charging another day


def rental_days(pickup: str, dropoff: str, grace_minutes: int = GRACE_MINUTES) -> int:
    """Billable 24 h blocks between pickup and dropoff ("YYYY-MM-DDTHH:MM")."""
    a, b = datetime.fromisoformat(pickup), datetime.fromisoformat(dropoff)
    if b <= a:
        raise ValueError("dropoff must be after pickup")
    minutes = (b - a).total_seconds() / 60
    return max(1, math.ceil((minutes - grace_minutes) / 1440))


def fuel(km: float, l_per_100: float, price: float) -> dict:
    litres = km * l_per_100 / 100
    return {"km": km, "litres": round(litres, 1), "price_per_litre": price, "cost": round(litres * price, 2)}


def fuel_price(profile: dict, country: str | None) -> float:
    table = (profile.get("car") or {}).get("fuel_price_eur_per_l") or {}
    if country and country.upper() in table:
        return float(table[country.upper()])
    return float(table.get("default", 1.8))


def drive_plan(stops: list[str], route_fn: Callable[[str, str], dict], l_per_100: float, price: float,
               extra_km: float = 0) -> dict:
    """Drive each consecutive pair of stops; add extra_km for sightseeing detours; price the fuel."""
    legs, km, minutes = [], 0.0, 0
    for o, d in zip(stops, stops[1:]):
        r = route_fn(o, d)
        rts = r.get("routes") or []
        if not rts:
            legs.append({"from": o, "to": d, "error": "no_route"})
            continue
        best = rts[0]
        leg = {"from": o, "to": d, "minutes": best["minutes"], "km": best["km"]}
        if r.get("resolved"):
            leg["resolved"] = r["resolved"]
        legs.append(leg)
        km += best["km"]
        minutes += best["minutes"]
    total_km = round(km + extra_km, 1)
    unroutable = [f"{l['from']} → {l['to']}" for l in legs if "error" in l]
    return {
        "source": "google:routes (drive) + profile fuel assumptions",
        "legs": legs,
        "incomplete": bool(unroutable),
        "unroutable": unroutable,
        "extra_km": extra_km,
        "total_km": total_km,
        "total_minutes": minutes,
        "fuel": fuel(total_km, l_per_100, price),
        "status": "estimated",
    }


def with_fallback(route_fn: Callable[[str, str], dict], resolve: Callable[[str], str | None]) -> Callable[[str, str], dict]:
    """Wrap route_fn: if a leg has no route (e.g. a bare glacier name), resolve both ends to "lat,lng" and retry once."""
    def fn(o: str, d: str) -> dict:
        r = route_fn(o, d)
        if r.get("routes"):
            return r
        ro, rd = resolve(o), resolve(d)
        if not ro or not rd:
            return r
        r2 = route_fn(ro, rd)
        if r2.get("routes"):
            r2 = {**r2, "resolved": {o: ro, d: rd}}
        return r2
    return fn
