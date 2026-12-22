# tripper

Personal trip planner run from Claude Code. Entry point: the `/plan-trip` skill (`.claude/skills/plan-trip/`), which uses:

- MCP servers in `.mcp.json`: `kiwi` (live flights), `fli` (Google Flights date sweep), `airbnb` (openbnb scraper, personal use only)
- `uv run tripper …`: Python helper CLI in `src/tripper/` for SerpApi (flights/hotels/Omio, cached + quota-guarded), Google Routes/Places, Open-Meteo weather, Frankfurter FX, prefilled links, date grids, and bundle totals
- subagents `.claude/agents/stay-scout.md` and `leg-scout.md`, run in parallel per city / per hop

Rules:
- Never read, print or grep `.env` or any API key value. Verify keys only indirectly (e.g. `uv run tripper quota --sync`).
- Research and link only. Never book, pay, log in, or enter personal data on any site.
- Every price in a plan links to its source and is labelled live or estimated. Totals come from `tripper total`, never mental arithmetic.
- Never exceed any free quota. `tripper` enforces limits below each free tier (`profile.yaml` → `limits`); on `QuotaExceeded`, fall back to another source or estimates, never work around it. Cached calls are free; don't pass `--fresh` without reason.
- Defaults live in `profile.yaml`; per-trip overrides come from the request.

Tests: `uv run pytest`.
