from datetime import datetime, timezone as dt_timezone
from decimal import Decimal
from pathlib import Path

from django.test import TestCase

from games.models import Match, Match_details
from games.scraper.config import LEAGUES, ScrapeOptions
from games.scraper.dates import is_within_week, parse_iso_datetime, parse_match_date
from games.scraper.pipeline import (
    ScrapedMatch,
    parse_detail_ld_json,
    parse_list_html,
    parse_results_html,
    parse_score,
    run_scrape,
)
from games.scraper.repository import save_scraped_matches

DATA_DIR = Path(__file__).resolve().parent / 'data'


class ScraperDatesTests(TestCase):
    def test_parse_relative_today_and_tomorrow(self):
        ref = datetime(2026, 11, 26, 12, 0, tzinfo=dt_timezone.utc)
        tomorrow_dt = parse_match_date('Tomorrow, 27 Nov 21:00', reference_now=ref)
        self.assertIsNotNone(tomorrow_dt)
        self.assertEqual((tomorrow_dt.year, tomorrow_dt.month, tomorrow_dt.day), (2026, 11, 27))
        self.assertEqual((tomorrow_dt.hour, tomorrow_dt.minute), (21, 0))

    def test_is_within_week_rolling_and_calendar(self):
        ref = datetime(2026, 11, 26, 12, 0, tzinfo=dt_timezone.utc)
        in_3_days = datetime(2026, 11, 29, 15, 0, tzinfo=dt_timezone.utc)
        in_10_days = datetime(2026, 12, 6, 15, 0, tzinfo=dt_timezone.utc)

        self.assertTrue(is_within_week(in_3_days, now=ref, days=7, mode='rolling'))
        self.assertFalse(is_within_week(in_10_days, now=ref, days=7, mode='rolling'))
        self.assertTrue(is_within_week(in_3_days, now=ref, mode='calendar_week'))


class ScraperHtmlFixtureTests(TestCase):
    def test_parse_list_html_extracts_this_week_matches(self):
        html_path = DATA_DIR / 'Premier League Odds and Fixtures 2026_2027 _ OddsPortal.html'
        html = html_path.read_text(encoding='utf-8', errors='ignore')
        ref = datetime(2026, 11, 26, 12, 0, tzinfo=dt_timezone.utc)

        matches = parse_list_html(html, league=LEAGUES['premier-league'], now=ref, days=7)

        self.assertGreater(len(matches), 0)
        first = matches[0]
        self.assertEqual(first.match_id, 'lnwD2iRb')
        self.assertEqual(first.home_team, 'Nottingham')
        self.assertEqual(first.away_team, 'Chelsea')
        self.assertEqual(first.odd_1, Decimal('2.50'))
        self.assertEqual(first.odds_draw, Decimal('3.45'))
        self.assertEqual(first.odd_2, Decimal('2.95'))

    def test_parse_detail_ld_json_extracts_venue(self):
        html_path = DATA_DIR / 'Nottingham - Chelsea Odds, Predictions & H2H _ OddsPortal.html'
        html = html_path.read_text(encoding='utf-8', errors='ignore')

        self.assertEqual(parse_detail_ld_json(html), 'City Ground')


class ScraperRepositoryTests(TestCase):
    def test_save_scraped_matches_links_match_and_details(self):
        dt = parse_iso_datetime('2026-11-27T20:00:00.000Z')
        item = ScrapedMatch(
            match_id='lnwD2iRb',
            home_team='Nottingham',
            away_team='Chelsea',
            date=dt,
            league='Premier League',
            url='https://www.oddsportal.com/football/h2h/chelsea-4fGZN2oK/nottingham-UsushcZr/#lnwD2iRb',
            odd_1=Decimal('2.50'),
            odds_draw=Decimal('3.45'),
            odd_2=Decimal('2.95'),
            location='City Ground',
            over_2_5=Decimal('1.85'),
            under_2_5=Decimal('1.95'),
        )

        saved = save_scraped_matches([item])

        self.assertEqual(saved, 1)
        match = Match.objects.get(match_id='lnwD2iRb')
        details = Match_details.objects.get(match=match)
        self.assertEqual(details.odd_1, Decimal('2.50'))
        self.assertEqual(details.over_2_5, Decimal('1.85'))

    def test_save_scraped_matches_persists_status_and_scores(self):
        dt = parse_iso_datetime('2026-11-25T20:00:00.000Z')
        item = ScrapedMatch(
            match_id='res001',
            home_team='Arsenal',
            away_team='Chelsea',
            date=dt,
            league='Premier League',
            url='https://www.oddsportal.com/football/h2h/chelsea/arsenal/#res001',
            odd_1=Decimal('2.10'),
            odds_draw=Decimal('3.40'),
            odd_2=Decimal('3.20'),
            status='finished',
            home_score=2,
            away_score=1,
        )

        save_scraped_matches([item])

        match = Match.objects.get(match_id='res001')
        self.assertEqual(match.status, 'finished')
        self.assertEqual(match.home_score, 2)
        self.assertEqual(match.away_score, 1)


class ScraperResultsTests(TestCase):
    def test_parse_score_handles_colon_and_separate_digits(self):
        self.assertEqual(parse_score(['2:1']), (2, 1))
        self.assertEqual(parse_score(['Arsenal', '2', '1', 'Chelsea']), (2, 1))
        self.assertEqual(parse_score(['Arsenal', 'Chelsea']), (None, None))

    def test_parse_results_html_and_pagination(self):
        page1 = '''
        <html><head>
        <script type="application/ld+json">
        {"@type": ["Event", "SportsEvent"], "startDate": "2026-11-20T20:00:00Z", "url": "https://www.oddsportal.com/football/h2h/a/b/#m1"}
        </script>
        </head><body>
        <div><div>
            <a href="https://www.oddsportal.com/football/h2h/a/b/#m1">
                <p>Arsenal</p><div class="shrink-0 text-right font-semibold text-black-main">2</div>
                <p>Chelsea</p><div class="shrink-0 text-right font-semibold text-black-main">1</div>
            </a>
            <ul><li><p>1.90</p></li><li><p>3.50</p></li><li><p>4.00</p></li></ul>
        </div></div>
        </body></html>
        '''

        class FakeFetcher:
            def __init__(self):
                self.urls = []

            def fetch_list_html(self, url):
                self.urls.append(url)
                return page1 if '#/page/2/' not in url else '<html></html>'

            def fetch_detail(self, url, extractors):
                raise AssertionError('Results mode should not fetch detail pages')

        fetcher = FakeFetcher()
        matches = run_scrape(ScrapeOptions(mode='results', max_pages=5), fetcher=fetcher)

        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0].status, 'finished')
        self.assertEqual((matches[0].home_score, matches[0].away_score), (2, 1))
        self.assertEqual(matches[0].over_2_5, Decimal('0.00'))
        self.assertEqual(len(fetcher.urls), 2)

    def test_parse_results_html_from_saved_snapshot(self):
        html_path = DATA_DIR / 'Premier League results & scores, Football England _ OddsPortal.html'
        html = html_path.read_text(encoding='utf-8', errors='ignore')
        ref = datetime(2026, 12, 2, 12, 0, tzinfo=dt_timezone.utc)

        matches = parse_results_html(html, league=LEAGUES['premier-league'], now=ref)

        self.assertGreater(len(matches), 10)
        self.assertTrue(all(m.status == 'finished' for m in matches))
        self.assertTrue(any(m.home_score is not None and m.away_score is not None for m in matches))
