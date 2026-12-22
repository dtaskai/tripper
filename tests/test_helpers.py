from datetime import date

import pytest

from tripper import grid, links, totals
from tripper.cache import cache_key, cached
from tripper.maps import _departure, _fare, _waypoint
from tripper.quota import Quota, QuotaExceeded


def test_quota_warns_and_refuses_before_exceeding(tmp_path, capsys):
    q = Quota(tmp_path / "u.json", "x", limit=3, warn_at=2, today=date(2027, 1, 5))
    q.reserve()
    assert capsys.readouterr().err == ""
    q.reserve()
    assert "WARNING" in capsys.readouterr().err
    q.reserve()
    with pytest.raises(QuotaExceeded):
        q.reserve()
    assert q.used() == 3  # refused call did not count, limit never exceeded


def test_quota_resets_per_period_and_apis_are_separate(tmp_path):
    p = tmp_path / "u.json"
    Quota(p, "a", 5, today=date(2027, 1, 31)).reserve(5)
    assert Quota(p, "a", 5, today=date(2027, 2, 1)).used() == 0
    assert Quota(p, "b", 5, today=date(2027, 1, 31)).used() == 0
    day = Quota(p, "d", 2, period="day", today=date(2027, 1, 1))
    day.reserve(2)
    assert Quota(p, "d", 2, period="day", today=date(2027, 1, 2)).used() == 0


def test_quota_set_at_least_never_lowers(tmp_path):
    q = Quota(tmp_path / "u.json", "s", 240, today=date(2027, 1, 1))
    q.reserve(10)
    q.set_at_least(4)
    assert q.used() == 10
    q.set_at_least(239)
    with pytest.raises(QuotaExceeded):
        q.reserve(2)


def test_quota_parallel_processes_never_overshoot(tmp_path):
    import subprocess, sys, textwrap
    script = textwrap.dedent(f"""
        import sys; sys.path.insert(0, {str(tmp_path.parent.parent)!r})
        from datetime import date
        from tripper.quota import Quota, QuotaExceeded
        q = Quota(__import__('pathlib').Path({str(tmp_path / 'u.json')!r}), 'p', 20, today=date(2027,1,1))
        ok = 0
        for _ in range(10):
            try: q.reserve(); ok += 1
            except QuotaExceeded: pass
        print(ok)
    """)
    import tripper, os
    env = {**os.environ, "PYTHONPATH": os.path.dirname(os.path.dirname(tripper.__file__))}
    procs = [subprocess.Popen([sys.executable, "-c", script], stdout=subprocess.PIPE, text=True, env=env) for _ in range(6)]
    granted = sum(int(p.communicate()[0]) for p in procs)
    assert granted == 20
    assert Quota(tmp_path / "u.json", "p", 20, today=date(2027, 1, 1)).used() == 20


def test_profile_limits_are_below_free_tiers():
    from tripper import config
    lim = config.profile()["limits"]
    assert lim["serpapi"]["limit"] < 250
    assert lim["google_routes"]["limit"] < 1000 and lim["google_places"]["limit"] < 1000
    assert lim["open_meteo"]["per"] == "day" and lim["open_meteo"]["limit"] < 10000


def test_cache_hit_skips_fetch_and_hides_key(tmp_path):
    calls = []
    fetch = lambda: calls.append(1) or {"x": 1}
    params = {"engine": "e", "api_key": "SECRET"}
    assert cached(tmp_path, "k", params, fetch) == ({"x": 1}, False)
    assert cached(tmp_path, "k", params, fetch) == ({"x": 1}, True)
    assert len(calls) == 1
    assert "SECRET" not in next((tmp_path / "cache").iterdir()).read_text()
    assert cache_key("k", {"a": 1, "api_key": "x"}) == cache_key("k", {"a": 1, "api_key": "y"})


def test_cache_fresh_refetches(tmp_path):
    calls = []
    fetch = lambda: calls.append(1) or {}
    cached(tmp_path, "k", {"a": 1}, fetch)
    cached(tmp_path, "k", {"a": 1}, fetch, fresh=True)
    assert len(calls) == 2


def test_date_pairs_respects_window_and_weekdays():
    pairs = grid.date_pairs("2027-04-01", "2027-04-12", 9, 10)
    assert {"depart": "2027-04-01", "return": "2027-04-10", "nights": 9} in pairs
    assert all(p["return"] <= "2027-04-12" for p in pairs)
    assert len(pairs) == 5  # 1st:9,10  2nd:9,10  3rd:9
    thu = grid.date_pairs("2027-04-01", "2027-04-30", 9, 9, weekdays={3})
    assert all(date.fromisoformat(p["depart"]).weekday() == 3 for p in thu)


def test_split_nights_chains_dates():
    s = grid.split_nights("2027-04-10", [("Lisbon", 3), ("Porto", 2), ("Seville", 4)])
    assert s[0] == {"city": "Lisbon", "checkin": "2027-04-10", "checkout": "2027-04-13", "nights": 3}
    assert s[2]["checkout"] == "2027-04-19"


def test_departure_shifts_far_dates_by_whole_weeks():
    ts, note = _departure("2027-04-15", today=date(2026, 12, 22))
    shifted = date.fromisoformat(ts[:10])
    assert shifted.weekday() == date(2027, 4, 15).weekday()
    assert (shifted - date(2026, 12, 22)).days <= 90
    assert "typical schedule" in note
    ts, note = _departure("2027-01-10", today=date(2026, 12, 22))
    assert ts.startswith("2027-01-10") and note == "2027-01-10"


def test_totals_per_person_and_group():
    doc = {"travellers": 2, "bundles": {"cheapest": {"items": [
        {"kind": "flight", "label": "f", "price": 100, "currency": "EUR", "per": "person", "status": "live", "source": "kiwi", "url": "u"},
        {"kind": "stay", "label": "s", "price": 300, "currency": "EUR", "per": "group", "status": "estimated", "source": "x"},
    ]}}}
    assert totals.validate(doc) == []
    r = totals.compute(doc, "EUR", lambda a, s, d: a)["cheapest"]
    assert r["group_total"] == 500 and r["per_person"] == 250
    assert r["estimated_share"] == 0.6


def test_totals_rejects_live_without_url():
    doc = {"bundles": {"b": {"items": [
        {"kind": "flight", "label": "f", "price": 1, "currency": "EUR", "per": "person", "status": "live", "source": "k"},
    ]}}}
    assert any("without url" in e for e in totals.validate(doc))


def test_redact_hides_keys(monkeypatch):
    from tripper.cli import redact
    monkeypatch.setenv("SERPAPI_API_KEY", "abc123secret")
    msg = "ReadTimeout for https://serpapi.com/search.json?engine=x&api_key=abc123secret&q=1"
    out = redact(msg)
    assert "abc123secret" not in out and "api_key=[REDACTED]" in out
    assert "zzz" not in redact("https://x?key=zzz")


def test_links_slug_and_shapes():
    assert links.slug("Sevilla, España") == "sevilla-espana"
    g = links.ground("Lisbon", "Porto", "2027-04-13")
    assert g["omio"] == "https://www.omio.com/trains/lisbon/porto"
    st = links.stay("Lisbon", "2027-04-10", "2027-04-13", 1)
    assert "checkin=2027-04-10" in st["booking"]


def test_waypoint_latlng_and_address():
    assert _waypoint("38.7223,-9.1393") == {"location": {"latLng": {"latitude": 38.7223, "longitude": -9.1393}}}
    assert _waypoint(" 41.14 , -8.61 ") == {"location": {"latLng": {"latitude": 41.14, "longitude": -8.61}}}
    assert _waypoint("Rossio, Lisbon") == {"address": "Rossio, Lisbon"}
    assert _waypoint("Rua 5, 1100 Lisboa") == {"address": "Rua 5, 1100 Lisboa"}


def test_fare_pads_nanos():
    assert _fare({"units": "2", "nanos": 50000000, "currencyCode": "EUR"}) == "2.05 EUR"
    assert _fare({"units": "1", "nanos": 900000000, "currencyCode": "EUR"}) == "1.90 EUR"
    assert _fare({"units": "3", "currencyCode": "EUR"}) == "3.00 EUR"
    assert _fare(None) is None


def test_slim_hotels_links_dated_price_page_not_homepage():
    from urllib.parse import parse_qs, urlparse
    from tripper.serp import slim_hotels

    data = {
        "search_parameters": {"check_in_date": "2027-04-04", "check_out_date": "2027-04-06", "currency": "EUR"},
        "properties": [{"name": "Fisherinn Guesthouse", "link": "https://fisherinn.is/",
                        "total_rate": {"extracted_lowest": 179}, "prices": []}],
    }
    p = slim_hotels(data, 5)["properties"][0]
    assert p["homepage"] == "https://fisherinn.is/"
    assert "link" not in p  # a homepage never shows the price: don't offer it as the price link
    q = parse_qs(urlparse(p["url"]).query)["q"][0]
    assert p["url"].startswith("https://www.google.com/travel/search?")
    assert "Fisherinn Guesthouse" in q and "2027-04-04" in q and "2027-04-06" in q


def test_profile_falls_back_to_example(tmp_path, monkeypatch):
    from tripper import config

    (tmp_path / "profile.example.yaml").write_text("home: {airport: AMS}\n")
    monkeypatch.setattr(config, "ROOT", tmp_path)
    assert config.profile()["home"]["airport"] == "AMS"  # fresh clone: example is used
    (tmp_path / "profile.yaml").write_text("home: {airport: BUD}\n")
    assert config.profile()["home"]["airport"] == "BUD"  # your own profile wins


def test_example_profile_has_every_section_of_the_real_one():
    import yaml
    from tripper.config import ROOT

    example = yaml.safe_load((ROOT / "profile.example.yaml").read_text())
    real = ROOT / "profile.yaml"
    if real.exists():
        assert set(yaml.safe_load(real.read_text())) <= set(example)
    assert {"home", "limits", "stays", "car", "scoring"} <= set(example)
