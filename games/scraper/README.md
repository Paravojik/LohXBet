# OddsPortal Scraper (`games/scraper`)

Modular scraper for fetching this week's football fixtures and odds from OddsPortal and saving them to Django (`Match` and `Match_details`).

## Usage
``` powershell
# The common way of using 
uv run python manage.py scrape --league premier-league --days 7 --mode both --loop --interval 1
```
```powershell
# Scrape and save this week's Premier League matches (next 7 days)
uv run python manage.py scrape --league premier-league --days 7

# Preview JSON in the console without saving to db.sqlite3
uv run python manage.py scrape --league premier-league --days 7 --dry-run

# Scrape all finished Premier League results from this season up to today
uv run python manage.py scrape --league premier-league --mode results

# Run continuously in a loop scraping both upcoming fixtures (7 days) and results, waiting 1s after each run
uv run python manage.py scrape --league premier-league --days 7 --mode both --loop --interval 1

# Filter by current Monday–Sunday calendar week instead of rolling 7 days
uv run python manage.py scrape --league premier-league --week-mode calendar_week

# Run with a visible browser window for debugging
uv run python manage.py scrape --league premier-league --headed
```

### CLI Options

| Flag | Default | Description |
| --- | --- | --- |
| `--league` | `premier-league` | League key from `LEAGUES` in `config.py` (or custom name with `--url`) |
| `--url` | `None` | Override the OddsPortal league URL |
| `--days` | `7` | Number of days ahead to include when `--week-mode=rolling` |
| `--week-mode` | `rolling` | `rolling` (next N days) or `calendar_week` (current Mon–Sun) |
| `--mode` | `fixtures` | `fixtures` (upcoming matches + detail odds), `results` (season results + scores), or `both` |
| `--max-pages` | `1` | Maximum result pages to paginate in `--mode results`/`both` |
| `--markets` | `over_under_2_5` | Comma-separated extra market keys from `MARKET_EXTRACTORS` |
| `--dry-run` | `False` | Print scraped JSON to stdout without writing to the database |
| `--headed` | `False` | Launch Camoufox in visible (non-headless) mode |
| `--loop` | `False` | Run continuously in a loop until stopped (`Ctrl+C`) |
| `--interval` | `1.0` | Seconds to wait after a completed run before starting the next cycle |
| `--refresh-details` | `False` | Re-fetch detail pages even for matches already stored with venue and Over/Under odds |

## Architecture

- **`config.py`**: `LeagueConfig`, `LEAGUES` registry, and `ScrapeOptions`.
- **`fetcher.py`**: `Fetcher` protocol and `CamoufoxFetcher` (handles JS-rendered pages and cleanup).
- **`dates.py`**: `parse_iso_datetime`, `parse_match_date` (`"Today"`, `"Tomorrow"`, `"DD Mon YYYY"`), and `is_within_week`.
- **`markets.py`**: `MarketExtractor` protocol, `OverUnder25Extractor`, and `MARKET_EXTRACTORS` registry.
- **`pipeline.py`**:
  - `parse_list_html`: Reads `<script type="application/ld+json">` `SportsEvent` blocks for exact ISO `startDate`s, pairs them with `a[href*="/football/h2h/"]` rows for teams, scores, and 1X2 odds, uses the URL `#fragment` as the unique `match_id`, and filters to this week before opening detail pages.
  - `parse_results_html`: Parses finished matches (teams, final scores, 1X2 odds, `status='finished'`) from `/results/` pages up to today without opening detail pages.
  - `parse_detail_ld_json`: Extracts stadium `location.name` from the detail page's JSON-LD.
  - `run_scrape`: Orchestrates fetching, pagination (in `results` mode), filtering, and market extraction.
- **`repository.py`**: `save_scraped_matches` upserts `Match` and `Match_details` inside `@transaction.atomic`.

## Extending the Scraper

### Add a new league
Add an entry to `LEAGUES` in `games/scraper/config.py`:
```python
'la-liga': LeagueConfig(
    slug='la-liga',
    name='La Liga',
    url='https://www.oddsportal.com/football/spain/laliga/',
),
```

### Add a new betting market
1. Create a class in `games/scraper/markets.py` implementing `name: str` and `extract(self, page) -> dict`.
2. Register an instance in `MARKET_EXTRACTORS`.
3. Pass its key via `--markets` (e.g. `--markets over_under_2_5,btts`); any extra keys are stored in `Match_details.extra_odds`.

## Tests

```powershell
uv run python manage.py test games.test_scraper
```
