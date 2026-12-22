---
name: plan-trip
description: Plan a single- or multi-city trip, or a scenic road trip through a region (e.g. South Iceland, Faroe Islands), from your home airport (profile.yaml) with live flight, stay, ground-transport or rental-car prices, must-see sights, and write trips/<slug>/plan.md with cheapest / best-value / comfort bundles. Use when the user types /plan-trip or asks to plan a trip to one or more places.
argument-hint: "<cities or region> — <length> <date window> [overrides]"
---

# /plan-trip

You research and price a trip, then write a plan file. **You never book, pay, log in, or enter personal data anywhere.** Every price in the output links to where it came from and is labelled `live` (seen on a real search for these dates) or `estimated`.

Request: `$ARGUMENTS`

Read before starting: `reference/scoring.md` (how to choose), `reference/plan-template.md` (output format), `reference/sources.md` (which tool for what, fallbacks, quirks).

Time budget: `search.time_budget_minutes` from the profile (default 15). Narrow in stages; if you're running long, stop widening and finish with what you have, saying so in the plan.

## 0. Set up

1. `uv run tripper profile` → defaults (home airport `home.airport`, written `HOME` below; travellers, currency, filters). Anything stated in the request overrides the profile for this trip.
2. Parse the request into: cities (or a region), fixed order or not, trip length range, date window, overrides. If no window is given, ask once. If the length is missing, propose one from the cities. Vague lengths map to ranges: "a week" = 6–8 nights, "a long weekend" = 3–4, "two weeks" = 12–15; "in April" = the whole month as the window.
3. **Trip mode**:
   - `city` (default): cities linked by trains, buses or flights.
   - `car`: the region is about scenery with thin public transport (Iceland, Faroe Islands, Scottish Highlands, Lofoten, Dolomites, rural Ireland…) or the user asks for a road trip. Car mode means: stays in **rural mode**, a **`car-scout`** instead of leg-scouts, and usually a **loop** (fly in and out of the same airport, rental picked up and returned there). Say which mode you chose and why in one line.
4. Slug: `YYYY-MM-city1-city2-…` (month of the window). `uv run tripper new <slug>`. Pass `--trip <slug>` to every cacheable `tripper` command.
5. Check budgets: `uv run tripper quota`. **Never exceed a free tier**: the CLI enforces limits below each one (see sources.md). Plan to spend **≤ 35 SerpApi searches per trip**; if fewer than 35 remain, cut SerpApi to final confirmations only; if none remain, skip it entirely.

## 1. Route

- **Region given** ("Portugal + Andalusia, 10 days"): propose 2–4 cities, an order and nights per city, with a one-line reason each. **Ask the user to confirm (AskUserQuestion) before any price search.**
- **City list given**: unless the user said "fixed order", choose the order that avoids backtracking and makes good entry/exit airports (open-jaw: fly into the first city, home from the last). Propose nights per city from size and what there is to do (big capital 3–4, mid city 2–3, small town 1–2). State the order and split in one line and continue; the user can override later.
- **Car mode / region** ("South Iceland, a week"): propose 2–4 **bases** (towns or areas to sleep in) in driving order, nights per base, and for each the must-see sights reachable from it (from your knowledge, then `tripper places` in step 4). Keep base-to-base drives under `car.max_drive_hours_per_day` with sights on the way; prefer 2+ nights per base so days are spent sightseeing, not packing. For a loop, the first and last nights may sit near the airport. **Ask the user to confirm (AskUserQuestion) before any price search.**
- Single city: trivial; skip.

## 2. Flights, stage 1: rough date sweep (fli, free)

Goal: find the cheapest few date combinations without spending quota. Whenever the dates aren't fixed, sweep the **whole window** and every allowed trip length; never just take the first weekend.

**Loop trips** (same airport in and out, e.g. KEF): do one Kiwi **return** search over the window: `departureDate` = window start, `departureDateTo` = window end − min nights, `nights_in_dst_from/to` = the length range, `max_sector_stopovers` and `dtime_from` from the profile, cabin bag per profile. It returns the 15 cheapest date pairs in one free call. Add one for each VIE/BTS alternative. If fli works, cross-check with `search_dates` (round trip). Then go to stage 2 with the best combos.

**Open-jaw / one-way legs:**

1. Identify entry airport(s) for the first city and exit airport(s) for the last (e.g. Lisbon LIS; Seville SVQ, or Málaga AGP/Faro FAO if a short ground hop away).
2. With `mcp__fli__search_dates` (one-way, `max_stops` from profile, `currency`, `departure_window` from `earliest_departure` e.g. `7-23`), get prices across the window for:
   - outbound `HOME → entry`
   - inbound `exit → HOME`
   - if the order is not fixed: also the reverse (`HOME → last city`, `first city → HOME`) to see which direction is cheaper.
   - alternatives from `profile.home.alternatives` (e.g. VIE, BTS) for both directions.
3. `uv run tripper grid --start … --end … --min <nights> --max <nights>` gives every (depart, return) pair. Score each pair as `outbound(depart) + inbound(return)` per airport combo, adding the transfer estimate for alternative airports. Drop alternative-airport combos that don't beat the best HOME combo by `min_saving_eur`.
4. Keep the best `search.max_date_combinations_live` combos (default 6).

If fli is down, use Kiwi one-way searches with a `departureDate`…`departureDateTo` range per direction (15 cheapest each) and note the coarser sweep in Data gaps.

## 3. Flights, stage 2: live prices

1. For each kept combo, search live with Kiwi (`mcp__kiwi__search-flight`; read its schema for parameters). Apply hard filters: stops, earliest departure. Record price, times, airline, duration, and the Kiwi booking link.
2. Pick the winning dates by **total flight value cost** (see scoring.md) but remember that stays get pricier on Fri/Sat nights: when two combos are within ~€30, prefer the one with fewer weekend nights.
   **Flexible dates, stays check:** if the top 2–3 date combos are within €50 on flights, price the main stay (the city or base with the most nights) for each with one `mcp__airbnb__airbnb_search` (free), and choose by flights + that stay. In car mode, also compare a typical rental rate for each set of dates (rates climb towards Easter and summer). Record the comparison in "Why these dates".
3. Confirm the top 1–2 itineraries with SerpApi: `uv run tripper flights --from HOME --to LIS --date … --trip <slug>` (one-way each direction) or `--multi '<multi_city_json>'`. Use `--stops 2` for ≤1 stop. Compare like with like: Google Flights (SerpApi) shows the base fare (personal item only) on low-cost carriers, while Kiwi with `adults_hand_bags=[1]` includes the cabin bag. Rerun Kiwi with `adults_hand_bags=[0]` to get the bag-free price; use SerpApi only if it beats Kiwi on the same baggage, and mention the base fare + direct-booking option in the plan (link: its `url`, the Google Flights page). If SerpApi is unavailable (no key, quota), skip; Kiwi prices are still `live`.

## 4. Fix the dates and fan out (parallel subagents)

1. `uv run tripper split --depart <date> City1:N City2:N …` → check-in/out per city.
2. In **one message**, launch in parallel:
   - one **`stay-scout`** agent per city: give it slug, city, check-in, check-out, adults, currency, and the stay filters from the profile;
   - **city mode:** one **`leg-scout`** agent per hop: each city→city hop on its date, plus the **arrival transfer** (entry airport → first city centre) and **departure transfer** (last city centre → exit airport).
   - **car mode:** give each `stay-scout` `mode: rural` and the sights for its stretch, and launch one **`car-scout`** instead of leg-scouts: pickup place and time (arrival + 1 h), drop-off (departure − 2.5 h), ordered bases, country code, car needs. Use a leg-scout only for a non-car hop (e.g. a ferry or domestic flight).
   - If an alternative-airport combo won, add leg-scouts for the home city → that airport and back legs.
   Each agent writes `trips/<slug>/scout/<name>.json` and returns a short summary.
3. While they run, do the extras yourself:
   - `uv run tripper weather --city <City> --country <CC> --start … --end …` per city or base (always pass `--country` for small places: "Vík" alone finds Norway). Note `avg_daylight_hours`; in car mode, day plans must fit in daylight.
   - **must-sees** (every trip): the 3–6 things a first-time visitor would regret missing in each city or region, and what makes each special. Use `uv run tripper places "<top sights | waterfalls | viewpoints | beaches> near <Base>, <Country>" --trip <slug>` (1–3 queries per city/base; it returns ratings and Maps links) plus your knowledge. Include seasonal notes (closed in winter, puffins from May, F-roads closed until June, timed tickets).
   - **day ideas**: city mode, 2–4 anchors per day grouped by neighbourhood. Car mode, one **driving day** per day: route with stops in order, drive time between stops (`tripper drive` or `tripper route --mode drive`), and a short walk or hike at the highlights. Nothing timed to the minute.
   - entry rules: one line (e.g. Schengen, no visa for an EU citizen), based on where `home.city` is.

## 5. Bundles

1. Read the scout files. Build `trips/<slug>/bundles.json` with three bundles: `cheapest`, `best_value`, `comfort` per `reference/scoring.md`. All bundles use the same travel dates. Each item: `kind, label, price, currency, per (person|group), status (live|estimated), source, url`. Kinds: `flight, transfer, stay, ground`, and in car mode `car, car_extra, fuel` (one rental for the whole trip; fuel from `tripper drive`, labelled estimated, linked to its Google Maps route).
2. `uv run tripper total <slug>` validates and totals it. **Use these numbers; never add prices up yourself.** Fix any validation errors and rerun.

## 6. Write the plan

Write `trips/<slug>/plan.md` from `reference/plan-template.md`. Then reply to the user with: the three totals per person, the best-value pick in one line, the file path, anything unverified, and SerpApi used this trip / this month.

## Refining (same session)

When the user asks for a change ("cheaper hotel in Porto", "everything a day later", "swap Seville for Granada"):
- Redo **only** the affected parts. Cached results are reused automatically when parameters are identical; pass `--fresh` only when the user wants re-checked prices.
- Date shift → redo flights stage 2 for the new dates, then all scouts. One city changed → that city's stay-scout plus the legs touching it.
- Rebuild bundles.json, rerun `tripper total`, rewrite plan.md, and add a line to its changelog section.

## Browser fallback (Claude in Chrome)

Use only to fill a gap (an Omio place id, a source with no API result, or confirming a final price that matters). Read the claude-in-chrome skill first. Always: logged out, read-only, never type personal data, never click "book"/"reserve"/"continue to payment", close tabs you opened. Prices read this way are `live` with the page URL as the link.
