from datetime import datetime, timedelta, timezone as dt_timezone
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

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

    def test_parse_relative_yesterday_and_polish_labels(self):
        ref = datetime(2026, 12, 13, 14, 5, tzinfo=dt_timezone.utc)
        cases = [
            ('Yesterday, 12 Dec 00:00', (2026, 12, 12, 0, 0)),
            ('Wczoraj, 12 Gru 00:00', (2026, 12, 12, 0, 0)),
            ('Dziś, 13 Gru 00:00', (2026, 12, 13, 0, 0)),
            ('Dzisiaj, 13 Gru 20:30', (2026, 12, 13, 20, 30)),
            ('Jutro, 14 Gru 15:00', (2026, 12, 14, 15, 0)),
        ]
        for raw, expected in cases:
            parsed = parse_match_date(raw, reference_now=ref)
            self.assertIsNotNone(parsed, f'Failed to parse {raw!r}')
            self.assertEqual(
                (parsed.year, parsed.month, parsed.day, parsed.hour, parsed.minute),
                expected,
                f'Unexpected result for {raw!r}',
            )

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


class ScraperLoopAndIncrementalTests(TestCase):
    def test_save_scraped_matches_preserves_details_when_details_not_fetched(self):
        dt = parse_iso_datetime('2026-11-27T20:00:00.000Z')
        save_scraped_matches([
            ScrapedMatch(
                match_id='m_keep',
                home_team='Arsenal',
                away_team='Chelsea',
                date=dt,
                league='Premier League',
                url='https://www.oddsportal.com/football/h2h/a/b/#m_keep',
                odd_1=Decimal('2.00'),
                odds_draw=Decimal('3.40'),
                odd_2=Decimal('3.60'),
                location='Emirates Stadium',
                over_2_5=Decimal('1.85'),
                under_2_5=Decimal('1.95'),
                extra_odds={'btts_yes': Decimal('1.75')},
            )
        ])

        save_scraped_matches([
            ScrapedMatch(
                match_id='m_keep',
                home_team='Arsenal',
                away_team='Chelsea',
                date=dt,
                league='Premier League',
                url='https://www.oddsportal.com/football/h2h/a/b/#m_keep',
                odd_1=Decimal('2.05'),
                odds_draw=Decimal('3.35'),
                odd_2=Decimal('3.55'),
                status='finished',
                home_score=2,
                away_score=0,
                details_fetched=False,
            )
        ])

        match = Match.objects.get(match_id='m_keep')
        details = Match_details.objects.get(match=match)
        self.assertEqual(match.location, 'Emirates Stadium')
        self.assertEqual(match.status, 'finished')
        self.assertEqual((match.home_score, match.away_score), (2, 0))
        self.assertEqual(details.odd_1, Decimal('2.05'))
        self.assertEqual(details.over_2_5, Decimal('1.85'))
        self.assertEqual(details.under_2_5, Decimal('1.95'))
        self.assertEqual(details.extra_odds, {'btts_yes': '1.75'})

    def test_fixtures_skips_detail_fetch_for_populated_match_unless_refreshed(self):
        future_dt = (timezone.now() + timedelta(days=1)).replace(microsecond=0)
        future_iso = future_dt.astimezone(dt_timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        list_html = f'''
        <html><head>
        <script type="application/ld+json">
        {{"@type": ["Event", "SportsEvent"], "startDate": "{future_iso}", "url": "https://www.oddsportal.com/football/h2h/a/b/#m_skip"}}
        </script>
        </head><body>
        <div><div>
            <a href="https://www.oddsportal.com/football/h2h/a/b/#m_skip">
                <p>Arsenal</p><p>Chelsea</p>
            </a>
            <ul><li><p>1.95</p></li><li><p>3.50</p></li><li><p>3.80</p></li></ul>
        </div></div>
        </body></html>
        '''
        save_scraped_matches([
            ScrapedMatch(
                match_id='m_skip',
                home_team='Arsenal',
                away_team='Chelsea',
                date=future_dt,
                league='Premier League',
                url='https://www.oddsportal.com/football/h2h/a/b/#m_skip',
                odd_1=Decimal('1.90'),
                odds_draw=Decimal('3.50'),
                odd_2=Decimal('4.00'),
                location='Emirates Stadium',
                over_2_5=Decimal('1.80'),
                under_2_5=Decimal('2.00'),
            )
        ])

        class RecordingFetcher:
            def __init__(self):
                self.detail_calls = 0

            def fetch_list_html(self, url):
                return list_html

            def fetch_detail(self, url, extractors):
                self.detail_calls += 1
                return '<html></html>', {'over_2_5': Decimal('1.82'), 'under_2_5': Decimal('1.98')}

        fetcher = RecordingFetcher()
        matches = run_scrape(ScrapeOptions(mode='fixtures', days=7), fetcher=fetcher)
        self.assertEqual(len(matches), 1)
        self.assertFalse(matches[0].details_fetched)
        self.assertEqual(fetcher.detail_calls, 0)

        refreshed = run_scrape(
            ScrapeOptions(mode='fixtures', days=7, refresh_details=True),
            fetcher=fetcher,
        )
        self.assertTrue(refreshed[0].details_fetched)
        self.assertEqual(fetcher.detail_calls, 1)

    def test_both_mode_scrapes_fixtures_and_results(self):
        future_dt = (timezone.now() + timedelta(days=1)).replace(microsecond=0)
        future_iso = future_dt.astimezone(dt_timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        fixtures_html = f'''
        <html><head>
        <script type="application/ld+json">
        {{"@type": ["Event", "SportsEvent"], "startDate": "{future_iso}", "url": "https://www.oddsportal.com/football/h2h/a/b/#m_fix"}}
        </script>
        </head><body>
        <div><div>
            <a href="https://www.oddsportal.com/football/h2h/a/b/#m_fix"><p>Arsenal</p><p>Chelsea</p></a>
            <ul><li><p>1.90</p></li><li><p>3.50</p></li><li><p>4.00</p></li></ul>
        </div></div>
        </body></html>
        '''
        results_html = '''
        <html><head>
        <script type="application/ld+json">
        {"@type": ["Event", "SportsEvent"], "startDate": "2026-11-20T20:00:00Z", "url": "https://www.oddsportal.com/football/h2h/a/b/#m_res"}
        </script>
        </head><body>
        <div><div>
            <a href="https://www.oddsportal.com/football/h2h/a/b/#m_res">
                <p>Liverpool</p><div class="text-black-main">3</div>
                <p>Everton</p><div class="text-black-main">0</div>
            </a>
            <ul><li><p>1.40</p></li><li><p>4.50</p></li><li><p>7.00</p></li></ul>
        </div></div>
        </body></html>
        '''

        class BothFetcher:
            def fetch_list_html(self, url):
                return results_html if '/results/' in url else fixtures_html

            def fetch_detail(self, url, extractors):
                return '<html></html>', {'over_2_5': Decimal('1.85'), 'under_2_5': Decimal('1.95')}

        matches = run_scrape(ScrapeOptions(mode='both', days=7, max_pages=1), fetcher=BothFetcher())
        ids = {m.match_id for m in matches}
        self.assertEqual(ids, {'m_fix', 'm_res'})

    @patch('games.management.commands.scrape.time.sleep')
    @patch('games.management.commands.scrape.CamoufoxFetcher')
    @patch('games.management.commands.scrape.run_scrape', return_value=[])
    def test_scrape_command_loop_respects_interval_and_stops_cleanly(
        self, mock_run_scrape, mock_fetcher_cls, mock_sleep
    ):
        mock_sleep.side_effect = [None, KeyboardInterrupt]
        call_command('scrape', '--league', 'premier-league', '--mode', 'both', '--loop', '--interval', '1')
        self.assertEqual(mock_run_scrape.call_count, 2)
        self.assertEqual(mock_sleep.call_count, 2)
        mock_sleep.assert_called_with(1.0)
        mock_fetcher_cls.return_value.__enter__.assert_called_once()
        mock_fetcher_cls.return_value.__exit__.assert_called_once()

    def test_save_scraped_matches_preserves_date_when_result_has_no_exact_time(self):
        kickoff_dt = parse_iso_datetime('2026-12-12T17:30:00.000Z')
        save_scraped_matches([
            ScrapedMatch(
                match_id='m_date_keep',
                home_team='Arsenal',
                away_team='Chelsea',
                date=kickoff_dt,
                league='Premier League',
                url='https://www.oddsportal.com/football/h2h/a/b/#m_date_keep',
                odd_1=Decimal('2.00'),
                odds_draw=Decimal('3.40'),
                odd_2=Decimal('3.60'),
                location='Emirates Stadium',
                over_2_5=Decimal('1.85'),
                under_2_5=Decimal('1.95'),
                has_exact_time=True,
            )
        ])

        save_scraped_matches([
            ScrapedMatch(
                match_id='m_date_keep',
                home_team='Arsenal',
                away_team='Chelsea',
                date=parse_iso_datetime('2026-12-12T00:00:00.000Z'),
                league='Premier League',
                url='https://www.oddsportal.com/football/h2h/a/b/#m_date_keep',
                odd_1=Decimal('2.05'),
                odds_draw=Decimal('3.35'),
                odd_2=Decimal('3.55'),
                status='finished',
                home_score=2,
                away_score=1,
                details_fetched=False,
                has_exact_time=False,
            )
        ])

        match = Match.objects.get(match_id='m_date_keep')
        details = Match_details.objects.get(match=match)
        self.assertEqual(match.status, 'finished')
        self.assertEqual(match.date, kickoff_dt)
        self.assertEqual(details.time, kickoff_dt)

    def test_live_matches_parsed_as_live_from_now_snapshots(self):
        now1_path = DATA_DIR / 'Now1.Premier League Kursy bukmacherskie, Piłka nożna Anglia.html'
        now2_path = DATA_DIR / 'Now2.Premier League wyniki i wyniki, Piłka nożna Anglia _ OddsPortal.html'
        ref = datetime(2026, 12, 13, 14, 5, tzinfo=dt_timezone.utc)

        fixtures = parse_list_html(
            now1_path.read_text(encoding='utf-8', errors='ignore'),
            league=LEAGUES['premier-league'],
            now=ref,
            days=7,
        )
        by_id = {m.match_id: m for m in fixtures}
        self.assertIn('Op5wFtYI', by_id)
        self.assertEqual(by_id['Op5wFtYI'].status, 'live')
        self.assertEqual((by_id['Op5wFtYI'].home_score, by_id['Op5wFtYI'].away_score), (0, 0))
        self.assertEqual(by_id['Op5wFtYI'].location, 'Emirates Stadium')
        self.assertIn('jHSjtJWH', by_id)
        self.assertEqual(by_id['jHSjtJWH'].status, 'live')
        self.assertEqual((by_id['jHSjtJWH'].home_score, by_id['jHSjtJWH'].away_score), (1, 0))

        results = parse_results_html(
            now2_path.read_text(encoding='utf-8', errors='ignore'),
            league=LEAGUES['premier-league'],
            now=ref,
        )
        res_by_id = {m.match_id: m for m in results}
        self.assertEqual(res_by_id['Op5wFtYI'].status, 'live')
        self.assertEqual((res_by_id['Op5wFtYI'].home_score, res_by_id['Op5wFtYI'].away_score), (0, 0))
        self.assertEqual(res_by_id['jHSjtJWH'].status, 'live')
        self.assertEqual((res_by_id['jHSjtJWH'].home_score, res_by_id['jHSjtJWH'].away_score), (1, 0))
        self.assertEqual(res_by_id['riPrru25'].status, 'finished')
        self.assertFalse(res_by_id['riPrru25'].has_exact_time)
        self.assertEqual(
            (res_by_id['riPrru25'].date.year, res_by_id['riPrru25'].date.month, res_by_id['riPrru25'].date.day),
            (2026, 12, 12),
        )
        self.assertEqual((res_by_id['riPrru25'].date.hour, res_by_id['riPrru25'].date.minute), (0, 0))
