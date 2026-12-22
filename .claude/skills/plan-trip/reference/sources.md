# Sources: what to use for what

| Need | First choice | Then | Last resort |
|---|---|---|---|
| Flight date sweep | `mcp__fli__search_dates` (free; Google Flights calendar) | `mcp__fli__search_flights` per date | Kiwi with `departureDate`…`departureDateTo` range (returns only the 15 cheapest; coarser, say so in Data gaps) |
| Live flight prices | `mcp__kiwi__search-flight` (free, booking links) | `tripper flights` (SerpApi Google Flights) | Claude in Chrome on Google Flights / Skyscanner |
| Airbnb | `mcp__airbnb__airbnb_search` + `airbnb_listing_details` | Claude in Chrome on airbnb.com | `tripper links stay` (estimated) |
| Hotels (Booking.com, Expedia, …) | `tripper hotels` (SerpApi Google Hotels) | Claude in Chrome on booking.com | `tripper links stay` |
| Rental car (car mode) | Claude in Chrome on the `tripper links car` Kayak page (read-only) | your knowledge of typical rates (estimated) + `tripper links car` | n/a |
| Driving time, km, fuel | `tripper drive` (Google Routes drive legs + profile fuel) | `tripper route --mode drive` | your knowledge (estimated) |
| Must-see sights | `tripper places "<waterfalls/viewpoints/top sights> near <Base>, <Country>"` | your knowledge | n/a |
| Trains / buses | `tripper omio` (SerpApi Omio) | Claude in Chrome on omio.com / trainline | `tripper links ground` (unverified) |
| Durations, transfers | `tripper route` (Google Routes) | your knowledge (estimated) | n/a |
| Things to do | `tripper places` (Google Places) | your knowledge | n/a |
| Weather | `tripper weather` (Open-Meteo, free) | n/a | n/a |
| Currency | `tripper fx` (Frankfurter, free) | n/a | n/a |

## Quirks

- **fli needs the `[mcp]` extra** (`uvx --from 'flights[mcp]' fli-mcp`); without it the server exits at once ("MCP dependencies are not installed").
- **fli defaults to USD**: always pass `currency` (profile currency) to `search_dates` / `search_flights`.
- **Free-tier limits (hard rule)**: never exceed any free quota. Every metered call goes through a local limiter set below the free tier (`profile.yaml` → `limits`): SerpApi 240/month (free 250, also cross-checked against SerpApi's own counter before each search), Google Routes 500/month, Google Places 500/month, Open-Meteo 1000/day. Cached calls are free. On `QuotaExceeded`, do not retry or work around it with another key or tool that hits the same API: move to the next source in the table, or use estimated values and list it under Data gaps. Check usage with `uv run tripper quota` (`--sync` reads SerpApi's real count).
- **SerpApi Google Flights `stops`**: 0 any, 1 nonstop, 2 ≤1 stop, 3 ≤2 stops.
- **SerpApi Google Hotels has no distance filter**: a vague `--q` (an obscure hamlet or area name) silently searches the whole country and wastes a search. In rural mode use a well-known town or landmark ("hotels near Skaftafell, Iceland").
- **SerpApi Google Hotels**: `--rentals` switches to vacation rentals. `--sort 3` lowest price, `--sort 8` highest rating. `--min-rating 8` = 4.0+. Use a neighbourhood in `--q` ("hotels in Baixa, Lisbon") to keep results central. `prices[]` shows which site (Booking.com, Expedia, hotel direct) has which rate; link to Booking.com via `tripper links stay --name "<hotel>"` when Booking.com is the cheapest source. Each property's `url` is a dated Google Hotels search for it: that is the price link. `homepage` is the hotel's own site, which never shows the rate, so never use it as a price source. An undated or generic search link is not a source either.
- **Omio place ids**: `tripper omio` needs Omio's numeric place ids. Known ones live in `data/omio_places.json` (every station in past results is saved automatically). If one is missing the command exits with `omio_place_id_unknown`. Fix: open `https://www.omio.com/trains/<from>/<to>` in Claude in Chrome, read the `departure_fk` / `arrival_fk` values from the search form or page source, save with `uv run tripper omio-id --set "<City>" <id>`, and retry. If that fails, use `tripper links ground` and mark the price estimated.
- **No rental-car API**: SerpApi has no car-rental engine. Rental prices are `live` only when read on a real search page in the browser; otherwise `estimated` with prefilled links.
- **SerpApi `google_flights_calendar`** prices a whole date range in one search (round trip with `round_trip_days`, or one-way). Not wired into `tripper` yet; Kiwi range searches are the free alternative.
- **Geocoding small places**: always pass `--country` to `tripper weather` (and full "<Place>, <Country>" names to `tripper route` / `drive`): many Nordic place names repeat across countries.
- **Google Routes waypoints**: `tripper route` accepts an address/place name or raw `lat,lng`.
- **Google Routes transit**: schedules only exist ~100 days ahead; for later dates the CLI uses the same weekday within range and says "typical schedule". Durations are still good; mark fares from it `estimated`.
- **Airbnb MCP**: prices are for the given dates; it scrapes airbnb.com (personal use only). Check `airbnb_listing_details` for the top 2–3 before choosing (location, reviews, room type). Totals usually include cleaning and service fees; if unclear, say so. Prices come back in the currency of the country you're browsing from (by IP), not the requested one: convert with `tripper fx` and note it. Its `propertyType` filter is unreliable (it filters building type, not room type: `private_room` can return whole flats, `entire_home` shared ones). Judge room type from `airbnb_listing_details`, not the filter.
- **Kiwi MCP**: may return virtual-interlining (self-transfer) itineraries; label them "self-transfer" and apply the 2 h connection rule. Pass `adults_hand_bags` per the profile (`cabin_bag_only` → `[1]`): low-cost fares rise ~€30–60 per leg with a cabin bag.
- **No keys yet** (`MissingKey` errors): skip that source, use the next one in the table, and note it in the plan's "Data gaps" section.
