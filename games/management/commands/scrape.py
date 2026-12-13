import json

from django.core.management.base import BaseCommand

from games.scraper import LEAGUES, ScrapeOptions, run_scrape, save_scraped_matches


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
            choices=('fixtures', 'results'),
            default='fixtures',
            help='Scrape upcoming fixtures (default) or season results.',
        )
        parser.add_argument(
            '--max-pages',
            type=int,
            default=1,
            help='Maximum result pages to paginate in --mode results (default: 1).',
        )
        parser.add_argument(
            '--markets',
            default='over_under_2_5',
            help='Comma-separated extra market keys to scrape.',
        )
        parser.add_argument('--dry-run', action='store_true', help='Print JSON without saving to DB.')
        parser.add_argument('--headed', action='store_true', help='Run browser in visible mode.')

    def handle(self, *args, **options):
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
        )
        matches = run_scrape(scrape_opts)
        matches.sort(key=lambda m: m.date)

        if options['dry_run']:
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
            return

        saved = save_scraped_matches(matches)
        self.stdout.write(self.style.SUCCESS(f'Saved or updated {saved} matches and details.'))
