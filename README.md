<p align="center">
  <img src="docs/assets/banner.svg" alt="tripper: real trips, real prices, planned from your terminal" width="100%">
</p>

<p align="center">
  <a href="https://docs.anthropic.com/en/docs/claude-code"><img alt="Claude Code skill" src="https://img.shields.io/badge/Claude_Code-skill-D97757?style=flat-square"></a>
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white">
  <a href="https://docs.astral.sh/uv/"><img alt="uv" src="https://img.shields.io/badge/managed_with-uv-DE5FE9?style=flat-square"></a>
  <img alt="MCP" src="https://img.shields.io/badge/MCP-kiwi_·_fli_·_airbnb-5AA9FF?style=flat-square">
  <img alt="Free tiers only" src="https://img.shields.io/badge/cost-free_tiers_only-7FD1A8?style=flat-square">
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-B8A6FF?style=flat-square"></a>
</p>

<p align="center">
  <b>Type one line, get a priced, linked, day-by-day trip plan.</b><br>
  Flights, stays, trains, buses or a rental car, weather and must-sees, packaged into<br>
  <b>Cheapest</b>, <b>Best value</b> and <b>Comfort</b> bundles. Every price links to its source.
</p>

```text
$ claude
> /plan-trip Lisbon, Porto, Seville — 9–10 days sometime in April 2027
> /plan-trip South Iceland by car — a week in late April, automatic
```

---

## Contents

- [What you get](#what-you-get)
- [How it works](#how-it-works)
- [Quick start](#quick-start)
- [Configuration](#configuration)
- [The `tripper` CLI](#the-tripper-cli)
- [Free tiers and quotas](#free-tiers-and-quotas)
- [Security and privacy](#security-and-privacy)
- [Project layout](#project-layout)
- [Development](#development)
- [Caveats](#caveats)

## What you get

`/plan-trip` writes `trips/<slug>/plan.md`:

| | |
|---|---|
| 🧾 **Three bundles** | Cheapest, best value (price plus the value of your time) and comfort, side by side |
| 🗓️ **Best dates** | Sweeps every departure and return combination in your window, then checks the top few live |
| 🔗 **A link on every price** | Each price is labelled **live** (seen on a real search for these dates) or **est.** (an estimate) |
| 🏙️ **Multi-city or road trip** | City hops by train, bus or plane, or a rural loop with a rental car, fuel and daylight-aware driving days |
| 📍 **Must-sees and day ideas** | 3 to 6 per city or region, with Maps links and practical notes |
| 🌦️ **Practical info** | Weather (forecast or 5-year average), currency, what to book first |
| 🔁 **Cheap to refine** | "Cheaper hotel in Porto" or "shift everything a day later" re-searches only what changed |

<details>
<summary><b>Example output (illustrative)</b></summary>

```markdown
# Lisbon → Porto · 12–19 Apr 2027 (7 nights)

| Bundle          | Per person | Flights | Stays | Ground |
|-----------------|-----------:|--------:|------:|-------:|
| Cheapest        |       €6xx |    €1xx |  €4xx |    €2x |
| **Best value** ⭐ |   **€7xx** |    €1xx |  €5xx |    €3x |
| Comfort         |       €9xx |    €2xx |  €6xx |    €3x |

Route: HOME ✈ LIS · Lisbon 4n · 🚆 · Porto 3n · ✈ OPO → HOME
Why these dates: cheapest of 42 combos; Tue–Tue saves ~€80 vs weekend flights.

| Date      | What                    | Details                     | Price | |
|-----------|-------------------------|-----------------------------|------:|-|
| Mon 12 Apr| ✈ HOME 07:40 → LIS 10:35 | direct, 3h55               |  €xx  | [live](…) |
| 12–16 Apr | 🏠 Lisbon, 4 nights     | Alfama flat, ★4.9 (212)     | €3xx  | [live](…) |
| Fri 16 Apr| 🚆 Lisbon → Porto       | Alfa Pendular, 2h49         |  €2x  | [live](…) |
```

</details>

## How it works

<p align="center">
  <img src="docs/assets/architecture.svg" alt="Architecture: the /plan-trip skill fans out to stay, leg and car scouts, which use MCP servers and the tripper CLI to reach external sources" width="100%">
</p>

The skill runs in your Claude Code session. It narrows the search in stages, so the expensive (metered) calls only go to the few candidates that survive the free ones.

```mermaid
sequenceDiagram
    autonumber
    actor You
    participant S as /plan-trip skill
    participant F as fli + Kiwi (free)
    participant A as Scouts (parallel subagents)
    participant T as tripper CLI (quota-guarded)

    You->>S: /plan-trip Lisbon, Porto — 7–9 days in April
    S->>T: profile · grid (all date pairs)
    S->>F: date sweep, one-way each direction
    F-->>S: price calendar
    S->>F: live fares for top 6 date combos
    S->>T: confirm top 1–2 on Google Flights (SerpApi)
    par one per city
        S->>A: stay-scout (Airbnb + hotels)
    and one per hop
        S->>A: leg-scout (train / bus / transfer)
    and car mode
        S->>A: car-scout (rental days, drive legs, fuel)
    end
    A->>T: hotels · omio · route · places · drive
    A-->>S: scout/*.json
    S->>T: weather · fx · tripper total (validates bundles.json)
    S-->>You: trips/<slug>/plan.md
```

| Stage | What happens | Sources |
|---|---|---|
| 0 Profile | Load defaults from `profile.yaml`; the request overrides them | local |
| 1 Route | Cities or region, order, entry and exit airports | Claude |
| 2 Date sweep | Every (depart, return) pair priced one way each direction, plus alternative home airports | `fli` (free) |
| 3 Live fares | Top combos priced live; the top 1–2 confirmed | Kiwi (free), SerpApi |
| 4 Fan-out | One scout per city, hop or car, all in parallel | see the diagram |
| 5 Bundles | Scored with your value-of-time and penalties; totals computed by `tripper total`, never mental arithmetic | local |
| 6 Write | `plan.md` from the template, with "Data gaps" for anything a source couldn't provide | local |

## Quick start

### 1. Prerequisites

| Tool | Why | Install |
|---|---|---|
| [Claude Code](https://docs.anthropic.com/en/docs/claude-code) | runs the skill and subagents | `npm i -g @anthropic-ai/claude-code` |
| [uv](https://docs.astral.sh/uv/) | Python 3.11+, the `tripper` CLI, the `fli` MCP | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| [Node.js](https://nodejs.org) 18+ | `npx` for the Airbnb MCP | `brew install node` |

### 2. Clone and install

```bash
git clone https://github.com/dtaskai/tripper.git
cd tripper
uv sync                      # creates .venv with tripper + pytest
uv run tripper --help        # sanity check
```

### 3. Add API keys (optional, recommended)

```bash
cp .env.example .env         # .env is gitignored; never commit it
```

| Key | Get it | Unlocks | Free tier |
|---|---|---|---|
| `SERPAPI_API_KEY` | [serpapi.com/manage-api-key](https://serpapi.com/manage-api-key) | hotel prices (Google Hotels), train and bus fares (Omio), flight confirmation | 250 searches/month |
| `GOOGLE_MAPS_API_KEY` | Google Cloud project with billing, **Places API (New)** and **Routes API** enabled; restrict the key to those two | transit and drive times, sights search | monthly free calls per API |

Without keys it still works with Kiwi, fli and Airbnb (all free, no key needed); missing parts are listed under **Data gaps** in the plan.

Check the keys without printing them:

```bash
uv run tripper quota --sync  # confirms SerpApi works and syncs usage
```

### 4. Set your defaults

```bash
cp profile.example.yaml profile.yaml   # profile.yaml is gitignored
```

Then edit `profile.yaml`. Until it exists, tripper uses the example (home: Amsterdam). At minimum set `home.airport`, `home.city`, `home.alternatives` and `currency`. See [Configuration](#configuration).

### 5. Plan a trip

```bash
claude
```

On first run, approve the three project MCP servers (`kiwi`, `fli`, `airbnb`). When Claude Code asks about tools, choose **always allow** for `mcp__kiwi`, `mcp__fli`, `mcp__airbnb` and `uv run tripper` so the parallel scouts don't stall on prompts. Then:

```text
> /plan-trip Faroe Islands by car — 5 nights in June, 2 adults
```

Follow up in the same session: *"cheaper stay in Tórshavn"*, *"what if we leave Thursday?"*.

> **Optional:** with [Claude in Chrome](https://docs.anthropic.com/en/docs/claude-code) connected, the skill can read prices from pages that have no API (rental cars, missing station ids). It stays logged out and read-only.

## Configuration

Everything lives in `profile.yaml` (your copy of [`profile.example.yaml`](profile.example.yaml)); anything you say in `/plan-trip` overrides it for that trip.

| Section | Controls |
|---|---|
| `home` | home airport and city, alternative airports with transfer cost and time, and how much cheaper an alternative must be (`min_saving_eur`) |
| `travellers`, `currency` | default party size and display currency |
| `flights` | max stops, cabin bag only, earliest departure, cabin |
| `stays` | source preference (`prefer: airbnb`: hotels only when no Airbnb fits or one is over `prefer_margin_pct` cheaper), minimum ratings, privacy, transit minutes to the centre; `rural` limits for car mode |
| `car` | fuel use, fuel price per country, daily sightseeing km, max driving hours per day, transmission |
| `ground` | when a train or bus beats a flight, airport overhead hours |
| `scoring` | value of your time (€/h), per-stop penalty, how much pricier the comfort bundle may be |
| `search` | time budget, how many date combos to check live |
| `limits` | hard quota ceilings per API ([below](#free-tiers-and-quotas)) |

## The `tripper` CLI

A small, dependency-light helper (`httpx`, `pyyaml`, `python-dotenv`) that the skill and scouts call through `uv run tripper …`.

| Command | Does | Source |
|---|---|---|
| `profile` | print `profile.yaml` (or the example) as JSON | local |
| `new` | create `trips/<slug>/` | local |
| `grid` · `split` | candidate (depart, return) pairs · check-in/out per city | local |
| `flights` · `hotels` · `omio` | Google Flights / Google Hotels / Omio trains and buses | SerpApi |
| `omio-id` | look up or save an Omio place id | SerpApi |
| `route` · `drive` | transit or drive durations · car-mode legs with fuel cost | Google Routes |
| `places` | text search for sights and areas | Google Places |
| `car-days` | billable rental days (24 h blocks, 59 min grace) | local |
| `weather` | forecast, or 5-year average further out | Open-Meteo |
| `fx` | currency conversion | Frankfurter |
| `links` | prefilled search links for flights, stays, ground, cars | local |
| `total` | validate and total `bundles.json` | local |
| `quota` | SerpApi usage this month (`--sync` checks with the server) | SerpApi account API (free) |

```bash
uv run tripper weather --city Porto --start 2027-04-13 --end 2027-04-15
uv run tripper grid --start 2027-04-01 --end 2027-04-30 --min 7 --max 9
uv run tripper fx 100 EUR ISK
```

## Free tiers and quotas

tripper is built to cost **nothing**. Every metered call goes through a local limiter with ceilings set **below** each provider's free tier (`profile.yaml → limits`). Past a limit the CLI raises `QuotaExceeded` and the skill falls back to another source or an estimate. It never works around the limit.

| API | Local limit | Free tier |
|---|---|---|
| SerpApi | 240 / month (warn at 200) | 250 / month |
| Google Routes | 500 / month (warn at 400) | ≥ 1,000 / month |
| Google Places | 500 / month (warn at 400) | ≥ 1,000 / month |
| Open-Meteo | 1,000 / day (warn at 800) | 10,000 / day (non-commercial) |

Responses are cached per trip in `trips/<slug>/cache/`. Repeating a call with the same parameters is free. Pass `--fresh` only when you really want re-checked prices.

## Security and privacy

- **Keys live only in `.env`**, which is gitignored. Nothing in the repo reads or prints them except to send them to their API.
- **Keys never touch disk elsewhere.** `api_key` / `key` parameters are stripped before responses are cached, and redacted from error messages.
- **Your trips stay local.** `profile.yaml` (your home airport and defaults), `trips/*` (plans, scout results, raw responses) and `data/*` (quota counters) are gitignored; only `.gitkeep` placeholders are committed.
- **Research only.** The skill and every scout are instructed never to book, pay, log in or type personal data on any site.
- **CI scans for secrets** with [gitleaks](https://github.com/gitleaks/gitleaks) on every push and pull request.

Found a problem? Please open a private security advisory rather than a public issue.

## Project layout

```text
tripper/
├── .claude/
│   ├── skills/plan-trip/        # the workflow (SKILL.md) + scoring, sources, plan template
│   └── agents/                  # stay-scout, leg-scout, car-scout subagents
├── .mcp.json                    # kiwi (HTTP), fli (uvx), airbnb (npx)
├── src/tripper/
│   ├── cli.py                   # argparse entry point: `tripper …`
│   ├── serp.py                  # SerpApi: flights, hotels, Omio
│   ├── maps.py                  # Google Routes + Places
│   ├── misc.py                  # Open-Meteo weather, Frankfurter FX
│   ├── car.py · grid.py         # rental days, drive legs · date grids
│   ├── links.py                 # prefilled search links
│   ├── totals.py                # bundles.json validation + totals
│   ├── quota.py · cache.py      # free-tier limiter · on-disk cache with key stripping
│   └── config.py                # profile.yaml + .env loading
├── tests/                       # pytest, no network
├── profile.example.yaml         # example defaults; copy to profile.yaml (gitignored)
├── trips/                       # generated plans (gitignored)
└── data/                        # quota counters (gitignored)
```

## Development

```bash
uv sync
uv run pytest                    # offline unit tests
```

The skill's behaviour lives in Markdown: [`SKILL.md`](.claude/skills/plan-trip/SKILL.md), [`scoring.md`](.claude/skills/plan-trip/reference/scoring.md), [`sources.md`](.claude/skills/plan-trip/reference/sources.md) and [`plan-template.md`](.claude/skills/plan-trip/reference/plan-template.md). Edit those to change how trips are chosen or written. [`CLAUDE.md`](CLAUDE.md) holds the project rules Claude follows in this repo.

## Caveats

- Skyscanner, Booking.com and Amadeus offer no APIs to individuals; Booking.com prices arrive via Google Hotels (SerpApi).
- The `airbnb` ([openbnb](https://github.com/openbnb-org/mcp-server-airbnb)) and `fli` MCP servers scrape airbnb.com and Google Flights against their terms. **Personal use only;** don't build a service on them.
- Kiwi's MCP is labelled a prototype; if it breaks, the skill falls back to SerpApi and the browser.
- Prices move. **live** means seen on a real search when the plan was written, not a quote.

## License

[MIT](LICENSE) for the code in this repository. Third-party services and MCP servers keep their own terms.
