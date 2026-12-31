import json
import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections

from games.scraper import LEAGUES, ScrapeOptions, run_scrape, save_scraped_matches
from games.scraper.fetcher import CamoufoxFetcher


class Command(BaseCommand):
    help = 'Scrape this week\'s matches and odds from OddsPortal.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--league',
            default='premier-league',
            help=f"League key ({', '.join(LEAGUES)}) or custom name with --url.",
        )
        parser.add_argument('--url', default=None, help='Override OddsPortal league URL.')
        parser.add_argument('--days', type=int, default=7, help='Days ahead to include (default: 7).')
        parser.add_argument(
            '--week-mode',
            choices=('rolling', 'calendar_week'),
            default='rolling',
            help='Filter by rolling N days or current Mon-Sun calendar week.',
        )
        parser.add_argument(
            '--mode',
            choices=('fixtures', 'results', 'both'),
            default='fixtures',
            help='Scrape upcoming fixtures (default), season results, or both.',
        )
        parser.add_argument(
            '--max-pages',
            type=int,
            default=1,
            help='Maximum result pages to paginate in --mode results/both (default: 1).',
        )
        parser.add_argument(
            '--markets',
            default='over_under_2_5',
            help='Comma-separated extra market keys to scrape.',
        )
        parser.add_argument('--dry-run', action='store_true', help='Print JSON without saving to DB.')
        parser.add_argument('--headed', action='store_true', help='Run browser in visible mode.')
        parser.add_argument(
            '--loop',
            action='store_true',
            help='Run continuously in a loop, waiting --interval seconds after each run.',
        )
        parser.add_argument(
            '--interval',
            type=float,
            default=1.0,
            help='Seconds to wait after a completed run before starting the next cycle (default: 1).',
        )
        parser.add_argument(
            '--refresh-details',
            action='store_true',
            help='Re-fetch detail pages even for matches already stored with venue and Over/Under odds.',
        )

    def _run_cycle(self, scrape_opts: ScrapeOptions, fetcher=None) -> int:
        close_old_connections()
        matches = run_scrape(scrape_opts, fetcher=fetcher)
        matches.sort(key=lambda m: m.date)

        if scrape_opts.dry_run:
            payload = [
                {
                    'match_id': m.match_id,
                    'home_team': m.home_team,
                    'away_team': m.away_team,
                    'date': m.date.isoformat(),
                    'location': m.location,
                    'league': m.league,
                    'status': m.status,
                    'home_score': m.home_score,
                    'away_score': m.away_score,
                    'odd_1': str(m.odd_1),
                    'odds_draw': str(m.odds_draw),
                    'odd_2': str(m.odd_2),
                    'over_2_5': str(m.over_2_5),
                    'under_2_5': str(m.under_2_5),
                }
                for m in matches
            ]
            self.stdout.write(json.dumps(payload, indent=2))
            return len(matches)

        saved = save_scraped_matches(matches)
        close_old_connections()
        return saved

    def _run_loop(self, scrape_opts: ScrapeOptions, interval: float) -> None:
        cycle = 0
        fetcher = CamoufoxFetcher(headless=scrape_opts.headless)
        fetcher.__enter__()
        try:
            while True:
                cycle += 1
                started = time.monotonic()
                try:
                    count = self._run_cycle(scrape_opts, fetcher=fetcher)
                    elapsed = time.monotonic() - started
                    verb = 'Scraped' if scrape_opts.dry_run else 'Saved or updated'
                    self.stdout.write(
                        self.style.SUCCESS(
                            f'Cycle #{cycle}: {verb} {count} matches in {elapsed:.1f}s.'
                        )
                    )
                except KeyboardInterrupt:
                    raise
                except Exception as exc:
                    self.stderr.write(
                        self.style.ERROR(f'Cycle #{cycle} failed: {exc}. Restarting browser...')
                    )
                    fetcher.__exit__(None, None, None)
                    fetcher = CamoufoxFetcher(headless=scrape_opts.headless)
                    fetcher.__enter__()

                if interval > 0:
                    time.sleep(interval)
        except KeyboardInterrupt:
            self.stdout.write(self.style.WARNING('Scraper loop stopped by user.'))
        finally:
            fetcher.__exit__(None, None, None)

    def handle(self, *args, **options):
        interval = max(0.0, options['interval'])
        scrape_opts = ScrapeOptions(
            league=options['league'],
            url=options['url'],
            days=options['days'],
            week_mode=options['week_mode'],
            mode=options['mode'],
            max_pages=options['max_pages'],
            markets=[m.strip() for m in options['markets'].split(',') if m.strip()],
            headless=not options['headed'],
            dry_run=options['dry_run'],
            loop=options['loop'],
            interval=interval,
            refresh_details=options['refresh_details'],
        )

        if scrape_opts.loop:
            self._run_loop(scrape_opts, interval)
            return

        count = self._run_cycle(scrape_opts)
        if not scrape_opts.dry_run:
            self.stdout.write(self.style.SUCCESS(f'Saved or updated {count} matches and details.'))
