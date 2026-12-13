from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Match, Match_details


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
