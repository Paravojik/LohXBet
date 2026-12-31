# AGENTS.md

Guidance for AI coding agents working in this repository (`LOHxBET`).

## Course Requirements & Assessment Context
This repository serves as a combined final assessment project for **two university courses** (full documents live in `requirements/`):

### 1. Computer Programming 3 (`requirements/computerprogramming.md`) — Backend
- **Assessment date**: From **January 15, 2027** (live demo + technical discussion; no slides/written docs required).
- **Scope**: Independently built Python/Django web app with higher complexity than a standard blog and custom application logic. When combined with UI Development, **only the backend layer** is graded here:
  - Django project architecture and structure.
  - Business logic and programming mechanisms.
  - Data models and database operations.
  - Data processing, request handling, validation, security, and error handling.
  - Integration with additional technologies/services (e.g., OddsPortal scraper).
  - Code quality, modularity, readability, and **ability to explain every section live** (and make minor live edits).
- **Keep backend code clean and explainable**: avoid over-engineering or obscure abstractions the student would struggle to justify live.

### 2. User Interface Development (`requirements/useinterface.md`) — Frontend & UX
- **Assessment date**: Early exam session from **January 13, 2027** (50% practical project presentation + 50% oral exam drawing 3 lecture questions).
- **Required design artifacts**: Present the full design & development process:
  - **Wireframes** (initial sketches and layout structure)
  - **Mockups** (visual representations)
  - **Prototypes** (interactive representations)
  - **MVP** (functional product — this Django app)
- **Grading focus**: Completeness of the design process, effective tool usage, conscious application of UI/UX principles, technology/component selection, usability & functionality, **digital accessibility** (semantic HTML, ARIA, keyboard navigation, contrast, focus states, live regions), and justifying design/technical decisions (personal color taste is not graded).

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
  - `models.py`: `Match` (keyed by unique `match_id`), `Match_details` (linked via `OneToOneField` `match`, plus `extra_odds` `JSONField`), and `Bet` (linked to `user` and `match`, tracks `stake`, `odds`, `potential_payout`, `payout`, `status`).
  - `services.py`: Transactional betting logic (`place_match_winner_bet`, `settle_match_bets`, `settle_pending_bets_for_user`) using `select_for_update()` and `Decimal`.
  - `views.py` / `urls.py`: Match list (`/games/`), match detail & bet placement (`/games/match/<str:match_id>/`), and user bet history (`/games/my-bets/`).
  - `templates/games/_match_list.html`: Reusable match-card list; expects `matches`, uses `Match.effective_status` and `Match.has_score` for display, and links through the `games:list` and `games:match_detail` routes. Keep status and score derivation in the model rather than duplicating it in the template.
  - `scraper/`: Modular scraping package (`config.py`, `fetcher.py`, `dates.py`, `markets.py`, `pipeline.py`, `repository.py`, `README.md`).
  - `management/commands/scrape.py`: Thin CLI wrapper around `games.scraper`.
  - `data/`: Saved OddsPortal HTML snapshots used as offline test fixtures by `games/test_scraper.py`.
- `requirements/`: Course assessment specifications (`computerprogramming.md`, `useinterface.md`).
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
