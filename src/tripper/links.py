"""Prefilled search links for when no API gave a price (always marked unverified)."""
from __future__ import annotations

import re
import unicodedata
from urllib.parse import quote, urlencode


def slug(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def ground(frm: str, to: str, day: str | None = None) -> dict:
    f, t = slug(frm), slug(to)
    return {
        "omio": f"https://www.omio.com/trains/{f}/{t}",
        "trainline": f"https://www.thetrainline.com/en/train-times/{f}-to-{t}",
        "flixbus": "https://global.flixbus.com/",
        "rome2rio": f"https://www.rome2rio.com/map/{quote(frm)}/{quote(to)}",
        "google_maps": "https://www.google.com/maps/dir/?" + urlencode({"api": 1, "origin": frm, "destination": to, "travelmode": "transit"}),
        "note": f"unverified: open and search{(' for ' + day) if day else ''}",
    }


def flight(frm: str, to: str, day: str, ret: str | None = None) -> dict:
    q = f"Flights from {frm} to {to} on {day}" + (f" returning {ret}" if ret else " one way")
    return {
        "google_flights": "https://www.google.com/travel/flights?q=" + quote(q),
        "skyscanner": f"https://www.skyscanner.net/transport/flights/{frm.lower()}/{to.lower()}/{day[2:].replace('-', '')}/"
        + (f"{ret[2:].replace('-', '')}/" if ret else ""),
    }


def stay(city: str, checkin: str, checkout: str, adults: int = 1, name: str | None = None) -> dict:
    q = f"{name}, {city}" if name else city
    return {
        "booking": "https://www.booking.com/searchresults.html?" + urlencode({
            "ss": q, "checkin": checkin, "checkout": checkout, "group_adults": adults, "no_rooms": 1, "group_children": 0,
        }),
        "airbnb": f"https://www.airbnb.com/s/{quote(city)}/homes?" + urlencode({"checkin": checkin, "checkout": checkout, "adults": adults}),
        "google_hotels": "https://www.google.com/travel/search?" + urlencode({"q": f"{q} hotels {checkin} to {checkout}"}),
    }


def car(at: str, pickup: str, dropoff: str) -> dict:
    """Car rental search links (no rental API: always unverified)."""
    iata = bool(re.fullmatch(r"[A-Za-z]{3}", at.strip()))
    out = {}
    if iata:  # Kayak's path format only resolves airport codes
        out["kayak"] = f"https://www.kayak.com/cars/{at.strip().upper()}/{pickup}/{dropoff}"
    return out | {
        "discovercars": "https://www.discovercars.com/",
        "rentalcars": "https://www.rentalcars.com/",
        "google": "https://www.google.com/search?" + urlencode({"q": f"car rental {at} {pickup} to {dropoff}"}),
        "note": f"unverified: open and search pickup {at} {pickup} → {dropoff}"
        + ("" if iata else " (pass an IATA code like KEF for a prefilled Kayak link)"),
    }


def drive_map(stops: list[str]) -> str:
    """Google Maps driving directions through all stops (source link for fuel estimates)."""
    p = {"api": 1, "origin": stops[0], "destination": stops[-1], "travelmode": "driving"}
    if len(stops) > 2:
        p["waypoints"] = "|".join(stops[1:-1])
    return "https://www.google.com/maps/dir/?" + urlencode(p)


MAPS_MAX_WAYPOINTS = 9  # Google Maps URLs (api=1) drop waypoints past this


def drive_map_note(stops: list[str]) -> str | None:
    n = max(0, len(stops) - 2)
    if n <= MAPS_MAX_WAYPOINTS:
        return None
    return (f"{n} waypoints: Google Maps links show at most {MAPS_MAX_WAYPOINTS}; "
            "link per day (or bases only) instead of this url")
