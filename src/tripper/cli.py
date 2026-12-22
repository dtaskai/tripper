"""`uv run tripper <command>`: helper CLI used by the /plan-trip skill. Prints JSON."""
from __future__ import annotations

import argparse
import json
import sys

from . import config, grid, links, misc, serp, totals


def emit(obj) -> None:
    json.dump(obj, sys.stdout, indent=1, ensure_ascii=False, default=str)
    sys.stdout.write("\n")


def cmd_profile(a):
    emit(config.profile())


def cmd_new(a):
    d = config.trip_dir(a.slug)
    emit({"trip_dir": str(d)})


def cmd_grid(a):
    wd = {int(x) for x in a.weekdays.split(",")} if a.weekdays else None
    pairs = grid.date_pairs(a.start, a.end, a.min, a.max, wd)
    emit({"count": len(pairs), "pairs": pairs})


def cmd_split(a):
    items = []
    for part in a.cities:
        city, n = part.rsplit(":", 1)
        items.append((city, int(n)))
    emit(grid.split_nights(a.depart, items))


def _serp_common(a, params, slim):
    data, hit = serp.search(params, config.trip_dir(a.trip), a.fresh)
    out = slim(data, a.top)
    out["cache_hit"] = hit
    out["serpapi_used_this_month"] = serp.quota().used()
    emit(out)


def cmd_flights(a):
    cur = a.currency or config.profile()["currency"]
    p = {"engine": "google_flights", "currency": cur, "hl": "en", "gl": "hu",
         "adults": a.adults or config.profile()["travellers"]["adults"]}
    if a.multi:
        p.update(type=3, multi_city_json=a.multi)
    else:
        p.update(departure_id=a.frm, arrival_id=a.to, outbound_date=a.date)
        if a.ret:
            p.update(type=1, return_date=a.ret)
        else:
            p.update(type=2)
    if a.stops is not None:
        p["stops"] = a.stops  # SerpApi: 0 any, 1 nonstop, 2 ≤1 stop, 3 ≤2 stops
    if a.departure_token:
        p["departure_token"] = a.departure_token
    _serp_common(a, p, serp.slim_flights)


def cmd_hotels(a):
    cur = a.currency or config.profile()["currency"]
    p = {"engine": "google_hotels", "q": a.q, "check_in_date": a.checkin, "check_out_date": a.checkout,
         "adults": a.adults or config.profile()["travellers"]["adults"], "currency": cur, "hl": "en", "gl": "hu"}
    if a.rentals:
        p["vacation_rentals"] = "true"
    if a.sort:
        p["sort_by"] = a.sort
    if a.min_rating:
        p["rating"] = a.min_rating
    _serp_common(a, p, serp.slim_hotels)


def cmd_omio(a):
    dep = a.from_id or serp.omio_id(a.frm or "")
    arr = a.to_id or serp.omio_id(a.to or "")
    if not dep or not arr:
        missing = [n for n, v in ((a.frm, dep), (a.to, arr)) if not v]
        emit({
            "error": "omio_place_id_unknown",
            "missing": missing,
            "how_to_fix": (
                "Open https://www.omio.com/trains/<from>/<to> in Claude in Chrome, read departure_fk / arrival_fk "
                "from the search form, then: uv run tripper omio-id --set '<City>' <id>"
            ),
            "fallback_links": links.ground(a.frm or "", a.to or "", a.date),
        })
        sys.exit(2)
    cur = a.currency or config.profile()["currency"]
    p = {"engine": "omio", "departure_id": dep, "arrival_id": arr, "outbound_date": a.date,
         "currency": cur, "hl": "en", "adults": a.adults or config.profile()["travellers"]["adults"]}
    if a.time:
        p["outbound_time"] = a.time
    _serp_common(a, p, serp.slim_omio)


def cmd_omio_id(a):
    if a.set:
        serp.set_omio_id(a.set[0], a.set[1])
        emit({"saved": {a.set[0]: a.set[1]}})
    else:
        emit({"name": a.name, "id": serp.omio_id(a.name)})


def cmd_quota(a):
    from .quota import ALL_APIS, for_api

    out = {}
    if a.sync:
        out["serpapi_account"] = serp.sync_quota()
    out["limits"] = [for_api(n).status() for n in ALL_APIS]
    emit(out)


def cmd_route(a):
    from . import maps
    emit(maps.route(a.origin, a.dest, a.mode, a.date, config.trip_dir(a.trip), a.fresh))


def cmd_drive(a):
    from . import car, maps
    prof = config.profile()
    c = prof.get("car") or {}
    trip = config.trip_dir(a.trip)
    plan = car.drive_plan(
        a.stops,
        car.with_fallback(lambda o, d: maps.route(o, d, "drive", None, trip, a.fresh),
                          lambda name: maps.resolve(name, trip)),
        float(a.l_per_100 or c.get("fuel_l_per_100km", 7.0)),
        float(a.fuel_price or car.fuel_price(prof, a.country)),
        extra_km=a.extra_km,
    )
    plan["country"] = a.country
    plan["url"] = links.drive_map(a.stops)
    note = links.drive_map_note(a.stops)
    if note:
        plan["url_note"] = note
    emit(plan)


def cmd_car_days(a):
    from . import car
    emit({"pickup": a.pickup, "dropoff": a.dropoff, "rental_days": car.rental_days(a.pickup, a.dropoff),
          "grace_minutes": car.GRACE_MINUTES})


def cmd_places(a):
    from . import maps
    emit(maps.places(a.query, config.trip_dir(a.trip), a.fresh))


def cmd_weather(a):
    emit(misc.weather(a.city, a.start, a.end, country=a.country))


def cmd_fx(a):
    emit({"amount": a.amount, "from": a.src, "to": a.dst, "result": misc.convert(a.amount, a.src, a.dst),
          "rate": misc.rate(a.src, a.dst), "source": "frankfurter (ECB)"})


def cmd_links(a):
    if a.kind == "ground":
        emit(links.ground(a.frm, a.to, a.date))
    elif a.kind == "car":
        emit(links.car(a.frm, a.date, a.ret))
    elif a.kind == "flight":
        emit(links.flight(a.frm, a.to, a.date, a.ret))
    else:
        emit(links.stay(a.city, a.checkin, a.checkout, a.adults or config.profile()["travellers"]["adults"], a.name))


def cmd_total(a):
    path = config.TRIPS / a.slug / "bundles.json"
    doc = json.loads(path.read_text())
    errs = totals.validate(doc)
    if errs:
        emit({"errors": errs})
        sys.exit(2)
    emit(totals.compute(doc, a.currency or config.profile()["currency"], misc.convert))


def build() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="tripper")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def s(name, fn, help_):
        p = sub.add_parser(name, help=help_)
        p.set_defaults(fn=fn)
        return p

    def cacheable(p, top=8):
        p.add_argument("--trip", help="trip slug: caches raw results under trips/<slug>/cache")
        p.add_argument("--fresh", action="store_true", help="ignore cache")
        p.add_argument("--top", type=int, default=top)

    s("profile", cmd_profile, "print profile.yaml as JSON")
    p = s("new", cmd_new, "create trips/<slug>/"); p.add_argument("slug")

    p = s("grid", cmd_grid, "candidate (depart, return) date pairs")
    p.add_argument("--start", required=True); p.add_argument("--end", required=True)
    p.add_argument("--min", type=int, required=True); p.add_argument("--max", type=int, required=True)
    p.add_argument("--weekdays", help="allowed departure weekdays, 0=Mon e.g. 3,4,5")

    p = s("split", cmd_split, "check-in/out dates per city")
    p.add_argument("--depart", required=True); p.add_argument("cities", nargs="+", help="City:nights ...")

    p = s("flights", cmd_flights, "SerpApi Google Flights (quota-guarded)")
    p.add_argument("--from", dest="frm"); p.add_argument("--to"); p.add_argument("--date")
    p.add_argument("--return", dest="ret"); p.add_argument("--multi", help="multi_city_json string")
    p.add_argument("--stops", type=int); p.add_argument("--adults", type=int); p.add_argument("--currency")
    p.add_argument("--departure-token"); cacheable(p)

    p = s("hotels", cmd_hotels, "SerpApi Google Hotels (quota-guarded)")
    p.add_argument("--q", required=True, help='e.g. "hotels in Alfama, Lisbon"')
    p.add_argument("--checkin", required=True); p.add_argument("--checkout", required=True)
    p.add_argument("--rentals", action="store_true", help="vacation rentals instead of hotels")
    p.add_argument("--sort", type=int, help="3=lowest price, 8=highest rating, 13=most reviewed")
    p.add_argument("--min-rating", type=int, help="7=3.5+, 8=4.0+, 9=4.5+")
    p.add_argument("--adults", type=int); p.add_argument("--currency"); cacheable(p)

    p = s("omio", cmd_omio, "SerpApi Omio trains/buses (quota-guarded)")
    p.add_argument("--from", dest="frm"); p.add_argument("--to")
    p.add_argument("--from-id"); p.add_argument("--to-id")
    p.add_argument("--date", required=True); p.add_argument("--time")
    p.add_argument("--adults", type=int); p.add_argument("--currency"); cacheable(p, top=10)

    p = s("omio-id", cmd_omio_id, "look up / save an Omio place id")
    p.add_argument("name", nargs="?"); p.add_argument("--set", nargs=2, metavar=("NAME", "ID"))

    p = s("quota", cmd_quota, "SerpApi usage this month"); p.add_argument("--sync", action="store_true")

    p = s("route", cmd_route, "Google Routes: transit/drive duration")
    p.add_argument("--origin", required=True); p.add_argument("--dest", required=True)
    p.add_argument("--mode", default="transit", choices=["transit", "drive", "walk"])
    p.add_argument("--date"); cacheable(p)

    p = s("drive", cmd_drive, "car mode: drive legs between stops (Google Routes) + estimated fuel cost")
    p.add_argument("stops", nargs="+", help='e.g. "Keflavik Airport" Selfoss "Vík" "Keflavik Airport"')
    p.add_argument("--country", help="ISO code for profile fuel price, e.g. IS")
    p.add_argument("--extra-km", type=float, default=0, help="sightseeing detours on top of base-to-base legs")
    p.add_argument("--l-per-100", type=float); p.add_argument("--fuel-price", type=float, help="EUR/l override")
    p.add_argument("--trip"); p.add_argument("--fresh", action="store_true")

    p = s("car-days", cmd_car_days, "billable rental days (24 h blocks, 59 min grace)")
    p.add_argument("--pickup", required=True, help="YYYY-MM-DDTHH:MM"); p.add_argument("--dropoff", required=True)

    p = s("places", cmd_places, "Google Places text search"); p.add_argument("query"); cacheable(p)

    p = s("weather", cmd_weather, "forecast or 5-year average")
    p.add_argument("--city", required=True); p.add_argument("--start", required=True); p.add_argument("--end", required=True)
    p.add_argument("--country", help="ISO code to disambiguate small places, e.g. IS")

    p = s("fx", cmd_fx, "currency conversion")
    p.add_argument("amount", type=float); p.add_argument("src"); p.add_argument("dst")

    p = s("links", cmd_links, "prefilled search links (unverified)")
    p.add_argument("kind", choices=["ground", "flight", "stay", "car"], help="car: --from <pickup> --date <pickup date> --return <dropoff date>")
    p.add_argument("--from", dest="frm"); p.add_argument("--to"); p.add_argument("--date"); p.add_argument("--return", dest="ret")
    p.add_argument("--city"); p.add_argument("--checkin"); p.add_argument("--checkout"); p.add_argument("--name")
    p.add_argument("--adults", type=int)

    p = s("total", cmd_total, "validate + total trips/<slug>/bundles.json")
    p.add_argument("slug"); p.add_argument("--currency")
    return ap


def main(argv=None):
    import httpx

    from .quota import QuotaExceeded

    a = build().parse_args(argv)
    try:
        a.fn(a)
    except (config.MissingKey, QuotaExceeded) as e:
        emit({"error": type(e).__name__, "message": str(e)})
        sys.exit(2)
    except httpx.HTTPStatusError as e:
        emit({"error": "http", "status": e.response.status_code, "message": redact(e.response.text[:500])})
        sys.exit(2)
    except httpx.HTTPError as e:  # timeouts, connection errors: messages may contain the URL
        emit({"error": type(e).__name__, "message": redact(str(e))})
        sys.exit(2)
    except Exception as e:  # never let a traceback print request URLs
        emit({"error": type(e).__name__, "message": redact(str(e))})
        sys.exit(1)
    return 0


def redact(text: str) -> str:
    """Strip any API key values from text before it is printed."""
    import os
    import re

    for name in ("SERPAPI_API_KEY", "GOOGLE_MAPS_API_KEY"):
        val = os.environ.get(name, "").strip()
        if val:
            text = text.replace(val, "[REDACTED]")
    return re.sub(r"(api_key|key)=[^&\s\"']+", r"\1=[REDACTED]", text)


if __name__ == "__main__":
    main()
