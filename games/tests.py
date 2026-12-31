from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Bet, Match, Match_details
from .scraper.pipeline import ScrapedMatch
from .scraper.repository import save_scraped_matches
from users.models import UserProfile


class GamesViewsTests(TestCase):
    def setUp(self):
        self.match = Match.objects.create(
            match_id='#TEST123',
            home_team='Everton',
            away_team='Coventry',
            date=timezone.now() + timedelta(days=1),
            location='Goodison Park',
            league='Premier League',
        )

    def test_games_list_renders_matches_with_hash_in_match_id(self):
        response = self.client.get(reverse('games:list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Everton')
        self.assertContains(response, 'Coventry')
        self.assertContains(response, 'Upcoming')

    def test_match_detail_resolves_match_id_with_hash(self):
        url = reverse('games:match_detail', args=[self.match.match_id])
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Everton')
        self.assertContains(response, 'Coventry')
        self.assertContains(response, 'Goodison Park')

    def test_finished_match_shows_score_description_and_odds(self):
        finished = Match.objects.create(
            match_id='FIN-001',
            home_team='Arsenal',
            away_team='Chelsea',
            date=timezone.now() - timedelta(days=1),
            location='Emirates Stadium',
            league='Premier League',
            status=Match.STATUS_FINISHED,
            home_score=2,
            away_score=1,
            description='Arsenal came from behind to win at the Emirates.',
        )
        Match_details.objects.create(
            match=finished,
            team_home=finished.home_team,
            team_away=finished.away_team,
            time=finished.date,
            odd_1=Decimal('1.95'),
            odds_draw=Decimal('3.50'),
            odd_2=Decimal('3.80'),
            over_2_5=Decimal('1.80'),
            under_2_5=Decimal('2.00'),
        )

        detail_resp = self.client.get(reverse('games:match_detail', args=[finished.match_id]))
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, 'Finished')
        self.assertContains(detail_resp, '2 - 1')
        self.assertContains(detail_resp, 'Arsenal came from behind to win at the Emirates.')
        self.assertContains(detail_resp, '1.95')

        list_resp = self.client.get(reverse('games:list'))
        self.assertContains(list_resp, '2 - 1')
        self.assertContains(list_resp, 'Finished')

    def test_authenticated_home_renders_match_list(self):
        user = User.objects.create_user(username='player', password='password123')
        self.client.force_login(user)

        response = self.client.get(reverse('home'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Everton')

    def test_live_matches_appear_before_upcoming_and_finished(self):
        Match.objects.create(
            match_id='FIN-ORDER',
            home_team='Chelsea',
            away_team='Fulham',
            date=timezone.now() - timedelta(days=1),
            location='Stamford Bridge',
            league='Premier League',
            status=Match.STATUS_FINISHED,
            home_score=2,
            away_score=0,
        )
        Match.objects.create(
            match_id='LIVE-ORDER',
            home_team='Arsenal',
            away_team='Bournemouth',
            date=timezone.now() - timedelta(minutes=10),
            location='Emirates Stadium',
            league='Premier League',
            status=Match.STATUS_LIVE,
            home_score=1,
            away_score=0,
        )

        response = self.client.get(reverse('games:list'))
        content = response.content.decode('utf-8')
        live_pos = content.index('Arsenal')
        upcoming_pos = content.index('Everton')
        finished_pos = content.index('Chelsea')
        self.assertLess(live_pos, upcoming_pos)
        self.assertLess(upcoming_pos, finished_pos)
        self.assertContains(response, 'match-card--live')


class BettingTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='bettor', password='password123')
        self.profile = UserProfile.objects.create(user=self.user, userBalance=Decimal('100.00'))

    def _create_match_with_odds(self, match_id='LIVE-BET', offset_minutes=-20, status=Match.STATUS_LIVE):
        match = Match.objects.create(
            match_id=match_id,
            home_team='Arsenal',
            away_team='Bournemouth',
            date=timezone.now() + timedelta(minutes=offset_minutes),
            location='Emirates Stadium',
            league='Premier League',
            status=status,
            home_score=1 if status == Match.STATUS_LIVE else None,
            away_score=0 if status == Match.STATUS_LIVE else None,
        )
        Match_details.objects.create(
            match=match,
            team_home=match.home_team,
            team_away=match.away_team,
            time=match.date,
            odd_1=Decimal('1.80'),
            odds_draw=Decimal('3.60'),
            odd_2=Decimal('4.50'),
            over_2_5=Decimal('1.85'),
            under_2_5=Decimal('1.95'),
        )
        return match

    def test_place_bet_during_live_match_and_settle_on_finish(self):
        match = self._create_match_with_odds()
        self.client.force_login(self.user)

        resp = self.client.post(
            reverse('games:match_detail', args=[match.match_id]),
            {'selection': '1', 'stake': '25.00'},
        )
        self.assertEqual(resp.status_code, 302)

        self.profile.refresh_from_db()
        self.assertEqual(self.profile.userBalance, Decimal('75.00'))
        bet = Bet.objects.get(user=self.user, match=match)
        self.assertEqual(bet.status, Bet.STATUS_PENDING)
        self.assertEqual(bet.odds, Decimal('1.80'))
        self.assertEqual(bet.potential_payout, Decimal('45.00'))

        # Scraper saves final result -> automatic payout
        save_scraped_matches([
            ScrapedMatch(
                match_id=match.match_id,
                home_team='Arsenal',
                away_team='Bournemouth',
                date=match.date,
                league='Premier League',
                url='https://www.oddsportal.com/football/h2h/a/b/#LIVE-BET',
                odd_1=Decimal('1.80'),
                odds_draw=Decimal('3.60'),
                odd_2=Decimal('4.50'),
                status='finished',
                home_score=2,
                away_score=1,
                details_fetched=False,
            )
        ])

        self.profile.refresh_from_db()
        bet.refresh_from_db()
        self.assertEqual(bet.status, Bet.STATUS_WON)
        self.assertEqual(bet.payout, Decimal('45.00'))
        self.assertEqual(self.profile.userBalance, Decimal('120.00'))

        # Re-saving finished match must not double-pay
        save_scraped_matches([
            ScrapedMatch(
                match_id=match.match_id,
                home_team='Arsenal',
                away_team='Bournemouth',
                date=match.date,
                league='Premier League',
                url='https://www.oddsportal.com/football/h2h/a/b/#LIVE-BET',
                odd_1=Decimal('1.80'),
                odds_draw=Decimal('3.60'),
                odd_2=Decimal('4.50'),
                status='finished',
                home_score=2,
                away_score=1,
                details_fetched=False,
            )
        ])
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.userBalance, Decimal('120.00'))

    def test_betting_rejected_after_time_bound_or_insufficient_balance(self):
        expired = self._create_match_with_odds(match_id='EXPIRED', offset_minutes=-120, status=Match.STATUS_LIVE)
        open_match = self._create_match_with_odds(match_id='OPEN', offset_minutes=60, status=Match.STATUS_UPCOMING)
        self.client.force_login(self.user)

        self.client.post(
            reverse('games:match_detail', args=[expired.match_id]),
            {'selection': '1', 'stake': '10.00'},
        )
        self.assertEqual(Bet.objects.filter(match=expired).count(), 0)

        self.client.post(
            reverse('games:match_detail', args=[open_match.match_id]),
            {'selection': '2', 'stake': '500.00'},
        )
        self.assertEqual(Bet.objects.filter(match=open_match).count(), 0)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.userBalance, Decimal('100.00'))

    def test_my_bets_page_lists_user_bets(self):
        match = self._create_match_with_odds(match_id='TRACK-1', offset_minutes=30, status=Match.STATUS_UPCOMING)
        self.client.force_login(self.user)
        self.client.post(
            reverse('games:match_detail', args=[match.match_id]),
            {'selection': 'X', 'stake': '10.00'},
        )

        resp = self.client.get(reverse('games:my_bets'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Arsenal vs Bournemouth')
        self.assertContains(resp, 'Draw (X)')
        self.assertContains(resp, 'Pending')
