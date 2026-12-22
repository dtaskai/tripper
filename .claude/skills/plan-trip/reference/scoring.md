# Scoring and bundle rules

All numbers come from `profile.yaml` (overridable per trip). VoT = `scoring.value_of_time_eur_per_hour`.

## Hard filters (drop, don't score)

- Flights: more stops than `flights.max_stops`; departure before `flights.earliest_departure` (any leg that starts the journey); self-transfer with < 2 h connection.
- Stays: rating below `min_rating_10` (Booking-style /10) or `min_rating_5` (Airbnb/Google /5); privacy below `min_privacy` (no shared rooms/dorms when `private_room`); more than `max_transit_minutes_to_centre` from the centre by transit/walk (use Google nearby_places, Airbnb location text, or `tripper route`). Airbnb listings with < 5 reviews count as unrated: keep only if nothing else fits, and say so.
- Stays in **rural mode** (car trips): replace the transit rule with "more than `stays.rural.max_drive_minutes_to_base` drive from the base town (or the stretch's main sights)". Rating and privacy rules are unchanged.
- Car: no rental without basic CDW; in Iceland, nothing that bans gravel roads outright on routes the plan uses. Respect `car.transmission`.
- If filters leave nothing, relax the least important one (location → rating → stops), and record what you relaxed.

## Value cost (lower is better)

- **Flight**: `price + VoT × total_hours + penalty_per_stop_eur × stops`. For an alternative airport (`home.alternatives`) add `transfer_eur_estimate` and `transfer_hours` (both directions).
- **Stay**: `total_price × (1 − min(0.25, (rating10 − min_rating_10) × 0.1)) + VoT × extra_commute_hours`, where rating10 = rating /5 × 2 for 5-point scales, and extra_commute_hours = max(0, minutes_to_centre − 10) × 2 trips/day × nights / 60.
- **Rural stay**: same formula, with extra_commute_hours = max(0, drive_minutes_to_base − 15) × 2 trips/day × nights / 60.
- **Car**: `rental + mandatory extras + fuel`; add `VoT × hours` only when comparing car against bus/tour alternatives (the driving itself is part of the trip in scenic regions, so don't penalise base-to-base drives within `car.max_drive_hours_per_day`).
- **Ground leg**: door-to-door hours = in-vehicle time + overhead (flights: `ground.airport_overhead_hours`; train/bus: 0.5 h). Prefer train/bus whenever its door-to-door hours ≤ flight door-to-door + `ground.prefer_ground_within_hours`. Among allowed options: `price + VoT × door_to_door_hours`.

## Bundles

All three use the same travel dates; they differ in which option is picked per component.

| Component | cheapest | best_value | comfort |
|---|---|---|---|
| Flights | lowest price passing filters | lowest flight value cost | direct if one exists, departure 08:00–20:00, then lowest value cost |
| Stays (see source preference below) | lowest total price | lowest stay value cost | rating ≥ 9.0/10 or ≥ 4.8/5, ≤ 10 min to centre, entire home or 4★+, then lowest price |
| Ground | lowest price | lowest leg value cost | fastest door-to-door, then fewest changes |
| Transfers | public transport | public transport unless taxi saves > 30 min for < €25 | taxi/rideshare (estimated) |
| Car (car mode) | lowest total, any transmission | lowest total with sensible local insurance (e.g. gravel protection in Iceland), company rated ≥ 8/10 or 4/5 | automatic, compact SUV/4x4, low-excess insurance, then lowest price |

**Stay source preference** (`stays.prefer`, default airbnb): for each pick (cheapest, best value, comfort), choose the best Airbnb that passes the filters. Use a hotel, guesthouse or other source only if no Airbnb passes, or if its metric (price for cheapest, value cost for best value) is more than `stays.prefer_margin_pct` lower than the Airbnb's. Say which applied in the pick's notes.

In car mode, transfers are usually just the rental pickup at the airport: no transfer items. Stays' comfort rule uses ≤ `stays.rural.comfort_max_drive_minutes` drive to the base instead of ≤ 10 min to the centre.

The comfort bundle's total may be at most `comfort_max_premium_pct` above the cheapest; if it is more, downgrade the most expensive comfort component until it fits, and say what you downgraded.

## Status labels

- `live`: you saw this price in a search for exactly these dates and travellers (Kiwi, SerpApi, Airbnb MCP, or a browser page).
- `estimated`: anything else (typical metro fare, taxi estimate, prefilled link with no price seen, fli calendar price not rechecked).
