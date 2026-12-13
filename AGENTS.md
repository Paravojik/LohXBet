# AGENTS.md

Guidance for AI coding agents working in this repository (`LOHxBET`).

## Project Overview & Stack
- **Framework**: Django 6.1+ (`django_project`)
- **Python / Package Manager**: Python 3.13+ managed with `uv` (`.venv`)
- **Database**: SQLite (`db.sqlite3`)
- **Styling**: `django-tailwind-cli` (Tailwind CSS v4) + `static/css/style.css`
- **Scraping**: `camoufox` (Playwright-based browser) + `parsel` (CSS/XPath/JSON-LD parsing)

## Common Commands
Always run Python/Django commands with `uv run python` (or `.\.venv\Scripts\python.exe`):

```powershell
# Start development server
uv run python manage.py runserver

# Run system checks, migration drift check, and test suite
uv run python manage.py check
uv run python manage.py makemigrations --check --dry-run
uv run python manage.py test

# Database migrations (after editing models.py)
uv run python manage.py makemigrations
uv run python manage.py migrate

# Run OddsPortal scraper (this week's Premier League matches)
uv run python manage.py scrape --league premier-league --days 7
uv run python manage.py scrape --league premier-league --days 7 --dry-run
uv run python manage.py scrape --league premier-league --headed

# Build Tailwind CSS
uv run python manage.py tailwind build
```

## Codebase Map
- `django_project/`: Project settings, root `urls.py` (`/`, `/admin/`, `/accounts/`, `/users/`, `/games/`), `home` and `register` views.
- `games/`:
  - `models.py`: `Match` (keyed by unique `match_id`) and `Match_details` (linked via `OneToOneField` `match`, plus `extra_odds` `JSONField`).
  - `views.py` / `urls.py`: Match list (`/games/`) and match detail (`/games/match/<str:match_id>/`).
  - `templates/games/_match_list.html`: Reusable match-card list; expects `matches`, uses `Match.effective_status` and `Match.has_score` for display, and links through the `games:list` and `games:match_detail` routes. Keep status and score derivation in the model rather than duplicating it in the template.
  - `scraper/`: Modular scraping package (`config.py`, `fetcher.py`, `dates.py`, `markets.py`, `pipeline.py`, `repository.py`, `README.md`).
  - `management/commands/scrape.py`: Thin CLI wrapper around `games.scraper`.
  - `data/`: Saved OddsPortal HTML snapshots used as offline test fixtures by `games/test_scraper.py`.
- `users/`: `UserProfile` (`userBalance` `DecimalField`) and `/users/balance/` top-up view.
- `books/`: Unused placeholder app.
- `templates/` & `static/`: Shared `templates/layout.html` (renders `messages`), `templates/index.html`, registration templates, and `static/css/tailwind.css`.

## Conventions & Gotchas
- **URL routing**: Keep `<str:match_id>` (not `<slug:match_id>`) in `games/urls.py` so `match_id` values with non-slug characters (e.g. legacy `#OUYQUF9b`) do not trigger `NoReverseMatch`.
- **Money & Odds (`Decimal`)**: Always use `Decimal('0.00')`—never `float`—for `UserProfile.userBalance` defaults, balance arithmetic, and odds. Validate `amount.is_finite() and amount > 0` on user input.
- **UserProfile access**: Use `UserProfile.objects.get_or_create(user=request.user)` in views rather than assuming `request.user.userprofile` already exists (e.g. for superusers created via CLI).
- **Offline tests**: Do not hit live external sites in tests. Keep the HTML snapshots in `games/data/` intact for `games/test_scraper.py`.
- **Extending the scraper**:
  - Add new leagues to `LEAGUES` in `games/scraper/config.py`.
  - Add new betting markets by implementing `MarketExtractor` and registering it in `MARKET_EXTRACTORS` in `games/scraper/markets.py`.

## Verification Checklist
After making code changes, verify with:
1. `uv run python manage.py check`
2. `uv run python manage.py makemigrations --check --dry-run`
3. `uv run python manage.py test`
