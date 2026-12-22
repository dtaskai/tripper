"""Google Routes API (transit/drive durations) and Places API (New) text search."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from pathlib import Path

import httpx

from . import config
from .cache import cached
from .quota import for_api

ROUTES = "https://routes.googleapis.com/directions/v2:computeRoutes"
PLACES = "https://places.googleapis.com/v1/places:searchText"
TRANSIT_HORIZON_DAYS = 100  # Routes API only has transit schedules ~100 days ahead


def _departure(when: str | None, today: date | None = None) -> tuple[str | None, str]:
    """Pick a departure timestamp the API accepts; same weekday if the date is too far out."""
    if not when:
        return None, "now"
    d = date.fromisoformat(when)
    today = today or date.today()
    note = when
    ahead = (d - today).days
    safe = TRANSIT_HORIZON_DAYS - 10
    if ahead > safe:
        d = d - timedelta(weeks=-(-(ahead - safe) // 7))  # ceil to whole weeks
        note = f"{when} is beyond the transit schedule horizon; used same weekday {d.isoformat()} (typical schedule)"
    return datetime(d.year, d.month, d.day, 9, 0).isoformat() + "Z", note


_LATLNG = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$")


def _waypoint(place: str) -> dict:
    """Routes API waypoint: raw "lat,lng" must be a location, anything else an address."""
    m = _LATLNG.match(place)
    if m:
        lat, lng = float(m.group(1)), float(m.group(2))
        if -90 <= lat <= 90 and -180 <= lng <= 180:
            return {"location": {"latLng": {"latitude": lat, "longitude": lng}}}
    return {"address": place}


def _fare(fare: dict | None) -> str | None:
    """Money {units, nanos, currencyCode} -> "2.05 EUR" (nanos are billionths, zero-padded)."""
    if not fare:
        return None
    cents = round(int(fare.get("nanos", 0)) / 10_000_000)
    return f"{int(fare.get('units', 0))}.{cents:02d} {fare.get('currencyCode')}"


def route(origin: str, destination: str, mode: str, when: str | None, trip: Path | None, fresh: bool) -> dict:
    dep, note = _departure(when) if mode == "transit" else (None, "n/a")
    body = {
        "origin": _waypoint(origin),
        "destination": _waypoint(destination),
        "travelMode": mode.upper(),
        "computeAlternativeRoutes": mode == "transit",
    }
    if dep:
        body["departureTime"] = dep
    mask = ",".join([
        "routes.duration",
        "routes.distanceMeters",
        "routes.travelAdvisory.transitFare",
        "routes.legs.steps.travelMode",
        "routes.legs.steps.staticDuration",
        "routes.legs.steps.transitDetails.transitLine.nameShort",
        "routes.legs.steps.transitDetails.transitLine.name",
        "routes.legs.steps.transitDetails.transitLine.vehicle.type",
        "routes.legs.steps.transitDetails.stopDetails.departureStop.name",
        "routes.legs.steps.transitDetails.stopDetails.arrivalStop.name",
    ])

    def fetch():
        key = config.env("GOOGLE_MAPS_API_KEY")
        for_api("google_routes").reserve()
        r = httpx.post(
            ROUTES,
            json=body,
            headers={"X-Goog-Api-Key": key, "X-Goog-FieldMask": mask},
            timeout=30,
        )
        r.raise_for_status()
        return r.json()

    data, hit = cached(trip, f"route-{mode}", body, fetch, fresh)
    routes = []
    for rt in data.get("routes", []):
        steps = []
        for leg in rt.get("legs", []):
            for s in leg.get("steps", []):
                td = s.get("transitDetails")
                if td:
                    line = td.get("transitLine", {})
                    steps.append(
                        f"{line.get('vehicle', {}).get('type', 'TRANSIT')} {line.get('nameShort') or line.get('name', '')}: "
                        f"{td.get('stopDetails', {}).get('departureStop', {}).get('name')} → "
                        f"{td.get('stopDetails', {}).get('arrivalStop', {}).get('name')}"
                    )
        fare = (rt.get("travelAdvisory") or {}).get("transitFare")
        routes.append({
            "minutes": round(int(rt.get("duration", "0s").rstrip("s")) / 60),
            "km": round(rt.get("distanceMeters", 0) / 1000, 1),
            "fare": _fare(fare),
            "transit_steps": steps,
        })
    return {"source": "google:routes", "mode": mode, "schedule": note, "cache_hit": hit, "routes": routes}


def places(query: str, trip: Path | None, fresh: bool) -> dict:
    body = {"textQuery": query}
    mask = "places.displayName,places.formattedAddress,places.rating,places.userRatingCount,places.location,places.googleMapsUri,places.primaryType,places.editorialSummary"

    def fetch():
        key = config.env("GOOGLE_MAPS_API_KEY")
        for_api("google_places").reserve()
        r = httpx.post(
            PLACES,
            json=body,
            headers={"X-Goog-Api-Key": key, "X-Goog-FieldMask": mask},
            timeout=30,
        )
        r.raise_for_status()
        return r.json()

    data, hit = cached(trip, "places", body, fetch, fresh)
    return {
        "source": "google:places",
        "cache_hit": hit,
        "places": [
            {
                "name": (p.get("displayName") or {}).get("text"),
                "type": p.get("primaryType"),
                "rating": p.get("rating"),
                "ratings": p.get("userRatingCount"),
                "address": p.get("formattedAddress"),
                "summary": (p.get("editorialSummary") or {}).get("text"),
                "maps": p.get("googleMapsUri"),
                "location": p.get("location"),
            }
            for p in data.get("places", [])
        ],
    }


def resolve(name: str, trip: Path | None) -> str | None:
    """Place name -> drivable "lat,lng" via Places (cached). Tries "<name> parking" first: natural sights
    (glaciers, canyons) geocode to their middle, which no road reaches; their car park is where you drive."""
    if _LATLNG.match(name):
        return name
    for q in (f"{name} parking", name):
        hits = places(q, trip, False).get("places") or []
        loc = (hits[0].get("location") or {}) if hits else {}
        if "latitude" in loc and "longitude" in loc:
            return f"{loc['latitude']},{loc['longitude']}"
    return None
