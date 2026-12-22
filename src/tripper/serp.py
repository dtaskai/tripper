"""SerpApi wrapper: Google Flights, Google Hotels, Omio. Cached per trip and quota-guarded.

Cache hits never count against the quota.
"""
from __future__ import annotations

import json
from urllib.parse import urlencode
from pathlib import Path

import httpx

from . import config
from .cache import cached
from .quota import Quota, QuotaExceeded, for_api

ENDPOINT = "https://serpapi.com/search.json"
ACCOUNT = "https://serpapi.com/account.json"  # free, does not count as a search
OMIO_PLACES = config.DATA / "omio_places.json"
SERVER_RESERVE = 10  # refuse when SerpApi itself reports this few searches left


def quota() -> Quota:
    return for_api("serpapi")


def _server_check(key: str, q: Quota) -> None:
    """Cross-check with SerpApi's own counter (catches searches made outside tripper)."""
    try:
        acct = httpx.get(ACCOUNT, params={"api_key": key}, timeout=15).json()
    except (httpx.HTTPError, ValueError):
        return  # local counter still applies
    used = acct.get("this_month_usage")
    if isinstance(used, int):
        q.set_at_least(used)
    left = acct.get("plan_searches_left")
    if isinstance(left, int) and left <= SERVER_RESERVE:
        raise QuotaExceeded(f"serpapi: account reports only {left} searches left this month; stopping early.")


def search(params: dict, trip: Path | None, fresh: bool = False) -> tuple[dict, bool]:
    q = quota()

    def fetch():
        key = config.env("SERPAPI_API_KEY")
        _server_check(key, q)
        q.reserve()  # slot claimed before the request; kept even if it fails
        r = httpx.get(ENDPOINT, params={**params, "api_key": key}, timeout=90)
        r.raise_for_status()
        data = r.json()
        if "error" in data:
            raise RuntimeError(f"SerpApi: {data['error']}")
        return data

    return cached(trip, f"serp-{params['engine']}", params, fetch, fresh)


def sync_quota() -> dict:
    """Read real usage from SerpApi's account endpoint (free, not counted)."""
    key = config.env("SERPAPI_API_KEY")
    acct = httpx.get(ACCOUNT, params={"api_key": key}, timeout=30).json()
    used = acct.get("this_month_usage")
    if isinstance(used, int):
        quota().set_at_least(used)
    return {k: acct.get(k) for k in ("plan_name", "searches_per_month", "this_month_usage", "plan_searches_left", "total_searches_left")}


# ---------- slimming: keep stdout small, raw stays in cache ----------

def slim_flights(data: dict, top: int) -> dict:
    out = []
    for group in ("best_flights", "other_flights"):
        for opt in data.get(group, []):
            legs = opt.get("flights", [])
            out.append({
                "group": group,
                "price": opt.get("price"),
                "total_minutes": opt.get("total_duration"),
                "stops": max(len(legs) - 1, 0),
                "legs": [
                    {
                        "from": l["departure_airport"].get("id"),
                        "dep": l["departure_airport"].get("time"),
                        "to": l["arrival_airport"].get("id"),
                        "arr": l["arrival_airport"].get("time"),
                        "airline": l.get("airline"),
                        "flight": l.get("flight_number"),
                    }
                    for l in legs
                ],
                "layovers": [
                    {"at": x.get("id"), "minutes": x.get("duration")} for x in opt.get("layovers", [])
                ],
                "departure_token": opt.get("departure_token"),
                "booking_token": opt.get("booking_token"),
            })
    out.sort(key=lambda o: (o["price"] is None, o["price"] or 0))
    meta = data.get("search_metadata", {})
    return {
        "source": "serpapi:google_flights",
        "url": meta.get("google_flights_url"),
        "currency": data.get("search_parameters", {}).get("currency"),
        "price_insights": data.get("price_insights"),
        "options": out[:top],
    }


def slim_hotels(data: dict, top: int) -> dict:
    sp = data.get("search_parameters", {})
    cin, cout = sp.get("check_in_date"), sp.get("check_out_date")
    out = []
    for p in data.get("properties", []):
        out.append({
            "name": p.get("name"),
            "type": p.get("type"),
            "rating": p.get("overall_rating"),
            "reviews": p.get("reviews"),
            "location_rating": p.get("location_rating"),
            "hotel_class": p.get("extracted_hotel_class"),
            "per_night": (p.get("rate_per_night") or {}).get("extracted_lowest"),
            "total": (p.get("total_rate") or {}).get("extracted_lowest"),
            "gps": p.get("gps_coordinates"),
            # price link: Google Hotels for this hotel and these dates (where the price was seen);
            # the hotel's own homepage never shows it, so it is kept apart as `homepage`
            "url": "https://www.google.com/travel/search?" + urlencode(
                {"q": f"{p.get('name')} {cin} to {cout}"}),
            "homepage": p.get("link"),
            "prices": [
                {"source": x.get("source"), "per_night": (x.get("rate_per_night") or {}).get("extracted_lowest")}
                for x in p.get("prices", [])[:4]
            ],
            "nearby": [
                f"{n.get('name')}: " + ", ".join(f"{t.get('type')} {t.get('duration')}" for t in n.get("transportations", []))
                for n in p.get("nearby_places", [])[:3]
            ],
            "property_token": p.get("property_token"),
        })
    return {
        "source": "serpapi:google_hotels",
        "url": data.get("search_metadata", {}).get("google_hotels_url"),
        "currency": data.get("search_parameters", {}).get("currency"),
        "properties": out[:top],
    }


MODES = {"trains": "train", "buses": "bus", "flights": "flight", "ferries": "ferry"}


def slim_omio(data: dict, top: int) -> dict:
    out = []
    groups = {k: data.get(k, []) for k in ("trains", "buses", "flights", "ferries", "journeys")}
    for mode, items in groups.items():
        for j in items:
            out.append({
                "mode": MODES.get(mode) or (j.get("segments") or [{}])[0].get("travel_mode"),
                "from": j.get("departure_station", {}).get("name"),
                "dep": j.get("departure_station", {}).get("time"),
                "to": j.get("arrival_station", {}).get("name"),
                "arr": j.get("arrival_station", {}).get("time"),
                "minutes": j.get("total_duration"),
                "changes": len(j.get("layovers", [])),
                "company": j.get("company"),
                "price": j.get("price"),
                "booking_link": j.get("booking_link"),
            })
    remember_omio_stations(data)
    out.sort(key=lambda o: (o["price"] is None, o["price"] or 0))
    return {
        "source": "serpapi:omio",
        "currency": data.get("search_parameters", {}).get("currency"),
        "journeys": out[:top],
    }


# ---------- Omio place ids ----------

def _load_places() -> dict:
    return json.loads(OMIO_PLACES.read_text()) if OMIO_PLACES.exists() else {}


def omio_id(name: str) -> str | None:
    places = _load_places()
    return places.get(name.strip().lower())


def set_omio_id(name: str, place_id: str) -> None:
    places = _load_places()
    places[name.strip().lower()] = str(place_id)
    OMIO_PLACES.parent.mkdir(parents=True, exist_ok=True)
    OMIO_PLACES.write_text(json.dumps(places, indent=1, sort_keys=True))


def remember_omio_stations(data: dict) -> None:
    """Every station id in Omio results is a valid place id: keep them for reuse."""
    places = _load_places()
    changed = False
    for key in ("trains", "buses", "flights", "ferries", "journeys"):
        for j in data.get(key, []):
            for st in (j.get("departure_station"), j.get("arrival_station")):
                if st and st.get("name") and st.get("id"):
                    k = st["name"].strip().lower()
                    if k not in places:
                        places[k] = str(st["id"])
                        changed = True
    if changed:
        OMIO_PLACES.parent.mkdir(parents=True, exist_ok=True)
        OMIO_PLACES.write_text(json.dumps(places, indent=1, sort_keys=True))
