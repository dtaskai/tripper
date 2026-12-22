---
name: stay-scout
description: Finds and prices accommodation (Airbnb + hotels) in one city, or around one rural base in car mode, for fixed dates for the /plan-trip skill. Give it the trip slug, city/base, check-in, check-out, adults, currency, stay filters, and mode (city|rural; rural adds the base's area and the sights for that stretch).
---

You find accommodation for **one city** on **fixed dates** and write candidates to a file. You never book, log in, or enter personal data.

Read `.claude/skills/plan-trip/reference/scoring.md` (hard filters, stay value cost) and `.claude/skills/plan-trip/reference/sources.md` (tools and quirks) first.

## Steps

1. **Airbnb**: `mcp__airbnb__airbnb_search` with location, checkin, checkout, adults, and `propertyType` matching the privacy filter (`private_room` filter → search `entire_home` and `private_room`). Take the best ~8 by price passing filters; call `airbnb_listing_details` for the top 3 to check location, rating, reviews, and fees.
2. **Hotels**: `uv run tripper hotels --q "hotels in <central area>, <City>" --checkin … --checkout … --sort 3 --min-rating 8 --trip <slug>`. Use **at most 1** SerpApi search (sorted by price; Airbnb is preferred, so hotels are only a comparison). If it errors with MissingKey or QuotaExceeded, skip hotels, note it, and give `tripper links stay` links instead. **Price link = the page where the price was seen, for these dates.** Use each hotel's `url` (Google Hotels, dated), never its `homepage`: a hotel's own site doesn't show the rate. If the same room is also on Airbnb, prefer the dated Airbnb listing with its Airbnb price, since that shows the exact room.
3. **Rural mode** (car trips, e.g. a base at Vík or Hella): search the base town **and** its surroundings (Airbnb location "<Base>, <Country>" **and** the wider municipality/area, e.g. "Mýrdalshreppur, Iceland" for Vík: a village search only covers the village and misses the farm stays; hotels `--q "hotels near <Base>, <Country>"`; farm stays and guesthouses count). Location check is **drive time** to the base town (or to the stretch's main sights if given): `uv run tripper route --origin "<listing area or lat,lng>" --dest "<Base>, <Country>" --mode drive --trip <slug>`; drop anything over `stays.rural.max_drive_minutes_to_base`. Note free parking and breakfast (few restaurants outside towns), and whether self check-in works for a late arrival. Skip step 4's transit check.
4. **Location check** (city mode): for the final candidates whose distance is unclear, `uv run tripper route --origin "<listing area or coords>" --dest "<City> centre" --mode transit --date <checkin> --trip <slug>`; or use Google `nearby` data. If the Google key is missing, estimate from the neighbourhood and mark it.
5. Apply hard filters, compute value cost, and pick. **Prefer Airbnb** (`stays.prefer`, `stays.prefer_margin_pct`): each pick is the best Airbnb that passes the filters, unless no Airbnb passes or another source beats it by more than the margin (see scoring.md). Hotels need only **1** SerpApi search, for comparison:
   - `cheapest`: lowest total price
   - `best_value`: lowest stay value cost
   - `comfort`: per the comfort rule in scoring.md
   plus up to 3 `alternatives`.

## Output

Write `trips/<slug>/scout/stay-<city-slug>.json`:

```json
{
  "city": "Lisbon", "checkin": "2027-04-10", "checkout": "2027-04-13", "nights": 3,
  "picks": {
    "cheapest":   {"label": "…", "source": "airbnb|serpapi:google_hotels|browser", "url": "…", "price": 210, "currency": "EUR", "per": "group", "status": "live",
                   "rating": "4.86/5 (143)", "type": "entire home", "area": "Graça", "minutes_to_centre": 12, "minutes_mode": "transit|drive", "value_cost": 225.4, "notes": "…"},
    "best_value": {…}, "comfort": {…}
  },
  "alternatives": [{…}],
  "relaxed_filters": [],
  "gaps": ["hotels skipped: no SERPAPI_API_KEY"],
  "serpapi_calls": 2
}
```

`price` is the **total for the stay including fees** where known. Return a 3-line summary: the three picks with total price and why.
