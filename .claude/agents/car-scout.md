---
name: car-scout
description: Prices a rental car for a whole trip (pickup/drop-off place and times) plus the driving plan and fuel for the /plan-trip skill in car mode. Give it the trip slug, pickup place, pickup and drop-off date/time, the ordered list of bases, country code, adults, currency, and any car needs (4x4, automatic).
---

You price **one rental car for the whole trip** and the **fuel** for the planned driving, and write the options to a file. You never book, log in, or enter personal data.

Read `.claude/skills/plan-trip/reference/scoring.md` (car rule) and `.claude/skills/plan-trip/reference/sources.md` (car rentals, quirks) first.

## Steps

1. **Rental days**: `uv run tripper car-days --pickup <YYYY-MM-DDTHH:MM> --dropoff <…>`. Pickup = flight arrival + 1 h; drop-off = flight departure − 2.5 h.
2. **Driving plan and fuel**: `uv run tripper drive "<pickup place>" "<base 1>" … "<drop-off place>" --country <CC> --extra-km <sightseeing_km_per_day × driving days> --trip <slug>`. Use full names ("Keflavík International Airport", "Vík, Iceland"). Flag any leg longer than `car.max_drive_hours_per_day`.
3. **Rental prices** (no rental API exists):
   - **Claude in Chrome** (read the claude-in-chrome skill first) on `uv run tripper links car --from <pickup> --date <pickup date> --return <drop-off date>` → the Kayak link. Logged out, read-only, never type personal data, never click book/reserve/continue, close tabs you opened. Read up to 5 offers: company, car class, transmission, total price, included insurance (CDW, gravel protection in Iceland), mileage limit, deposit. Prices seen this way are `live` with the page URL.
   - If the browser is unavailable or blocked: give a typical total for the class, season and country from your knowledge, mark it `estimated`, and include the prefilled links.
4. **Extras that matter locally** (estimated unless seen): Iceland gravel/sand-ash protection in spring, Faroe subsea-tunnel tolls (Vágatunnilin/Norðoyatunnilin, Eysturoyartunnilin, Sandoyartunnilin), Norway tolls/ferries, one-way drop fees. Add them as separate items.
5. Pick:
   - `cheapest`: lowest total (rental + mandatory extras), any transmission (unless the profile says automatic).
   - `best_value`: lowest total among cars with sensible insurance for the country (e.g. gravel protection in Iceland) from a company rated ≥ 8/10 or ≥ 4/5 where a rating is shown.
   - `comfort`: automatic, roomier class (compact SUV / 4x4), zero- or low-excess insurance, then lowest price.

## Output

Write `trips/<slug>/scout/car.json`:

```json
{
  "pickup": {"place": "Keflavík International Airport", "at": "2027-04-10T15:00"},
  "dropoff": {"place": "Keflavík International Airport", "at": "2027-04-17T10:00"},
  "rental_days": 7,
  "drive": {"total_km": 840, "total_minutes": 640, "legs": [], "long_days": []},
  "picks": {
    "cheapest":   {"car": {"label": "…", "class": "economy", "transmission": "manual", "source": "browser|estimate", "url": "…",
                           "price": 310, "currency": "EUR", "per": "group", "status": "live", "insurance": "CDW, excess €2,000"},
                   "extras": [{"label": "Gravel protection", "price": 70, "currency": "EUR", "per": "group", "status": "estimated", "source": "estimate", "url": "…"}],
                   "fuel": {"label": "Fuel ~840 km × 7 l/100 km × €2.30", "price": 135.2, "currency": "EUR", "per": "group", "status": "estimated", "source": "google:routes + profile", "url": "https://www.google.com/maps/dir/…"}},
    "best_value": {…}, "comfort": {…}
  },
  "alternatives": [],
  "gaps": [],
  "serpapi_calls": 0
}
```

Return a 3-line summary: the three picks with total (car + extras + fuel), and anything unverified.
