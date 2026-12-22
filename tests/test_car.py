import pytest

from tripper import car, links


def test_rental_days_counts_24h_blocks_with_grace():
    assert car.rental_days("2027-04-10T15:00", "2027-04-17T15:00") == 7
    assert car.rental_days("2027-04-10T15:00", "2027-04-17T15:45") == 7   # within 59 min grace
    assert car.rental_days("2027-04-10T15:00", "2027-04-17T16:30") == 8
    assert car.rental_days("2027-04-10T15:00", "2027-04-10T18:00") == 1   # minimum one day
    with pytest.raises(ValueError):
        car.rental_days("2027-04-17T10:00", "2027-04-10T10:00")


def test_fuel_cost():
    assert car.fuel(600, 7.0, 2.3) == {"km": 600, "litres": 42.0, "price_per_litre": 2.3, "cost": 96.6}


def test_fuel_price_country_override_and_default():
    prof = {"car": {"fuel_price_eur_per_l": {"default": 1.8, "IS": 2.3}}}
    assert car.fuel_price(prof, "IS") == 2.3
    assert car.fuel_price(prof, "is") == 2.3
    assert car.fuel_price(prof, "PT") == 1.8
    assert car.fuel_price(prof, None) == 1.8


def test_drive_plan_sums_legs_and_prices_fuel():
    fake = {("KEF", "Selfoss"): (60, 101.0), ("Selfoss", "Vík"): (100, 129.5), ("Vík", "KEF"): (150, 230.0)}

    def route_fn(o, d):
        m, km = fake[(o, d)]
        return {"routes": [{"minutes": m, "km": km}], "cache_hit": False}

    plan = car.drive_plan(["KEF", "Selfoss", "Vík", "KEF"], route_fn, l_per_100=7.0, price=2.3, extra_km=100)
    assert [l["km"] for l in plan["legs"]] == [101.0, 129.5, 230.0]
    assert plan["total_km"] == 560.5             # 460.5 between bases + 100 sightseeing
    assert plan["total_minutes"] == 310
    assert plan["fuel"]["litres"] == 39.2
    assert plan["fuel"]["cost"] == 90.24  # 560.5 km × 7 l/100 × €2.30
    assert plan["status"] == "estimated"


def test_drive_plan_reports_unroutable_leg():
    plan = car.drive_plan(["A", "B"], lambda o, d: {"routes": []}, 7.0, 2.0)
    assert plan["legs"][0]["error"] == "no_route"
    assert plan["total_km"] == 0


def test_car_links_carry_place_and_dates():
    l = links.car("KEF", "2027-04-10", "2027-04-17")
    assert "2027-04-10" in l["kayak"] and "2027-04-17" in l["kayak"] and "KEF" in l["kayak"]
    assert "KEF" in l["google"] and "unverified" in l["note"]


def test_drive_map_link_has_waypoints():
    url = links.drive_map(["Keflavík Airport", "Selfoss", "Vík", "Keflavík Airport"])
    assert "travelmode=driving" in url and "waypoints=Selfoss%7CV%C3%ADk" in url


def test_drive_plan_flags_incomplete_totals():
    plan = car.drive_plan(["A", "B", "C"], lambda o, d: {"routes": [{"minutes": 10, "km": 5.0}]} if o == "B" else {"routes": []}, 7.0, 2.0)
    assert plan["incomplete"] is True
    assert plan["unroutable"] == ["A → B"]
    assert plan["total_km"] == 5.0


def test_with_fallback_retries_unroutable_names_as_coordinates():
    calls = []

    def route_fn(o, d):
        calls.append((o, d))
        ok = "," in o and "," in d          # only coordinates route
        return {"routes": [{"minutes": 20, "km": 15.0}] if ok else []}

    coords = {"Vík, Iceland": "63.41,-19.0", "Sólheimajökull": "63.53,-19.37"}
    fn = car.with_fallback(route_fn, lambda name: coords.get(name))
    r = fn("Vík, Iceland", "Sólheimajökull")
    assert r["routes"][0]["km"] == 15.0
    assert r["resolved"] == {"Vík, Iceland": "63.41,-19.0", "Sólheimajökull": "63.53,-19.37"}
    assert calls == [("Vík, Iceland", "Sólheimajökull"), ("63.41,-19.0", "63.53,-19.37")]
    # unresolvable name: give up without a second route call
    calls.clear()
    assert fn("Nowhere", "Sólheimajökull")["routes"] == []
    assert len(calls) == 1


def test_car_links_kayak_only_for_airport_codes():
    assert links.car("kef", "2027-04-04", "2027-04-11")["kayak"].endswith("/cars/KEF/2027-04-04/2027-04-11")
    named = links.car("Keflavík International Airport", "2027-04-04", "2027-04-11")
    assert "kayak" not in named and "IATA" in named["note"]


def test_stay_links_google_hotels_carry_dates():
    l = links.stay("Vík", "2027-04-06", "2027-04-08")
    assert "2027-04-06" in l["google_hotels"] and "2027-04-08" in l["google_hotels"]


def test_drive_map_warns_past_maps_waypoint_limit():
    assert links.drive_map_note(["A", "B", "C"]) is None
    note = links.drive_map_note([f"S{i}" for i in range(12)])
    assert "10 waypoints" in note and "9" in note
