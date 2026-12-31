from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone


class Match(models.Model):
    STATUS_UPCOMING = 'upcoming'
    STATUS_LIVE = 'live'
    STATUS_FINISHED = 'finished'
    STATUS_CHOICES = [
        (STATUS_UPCOMING, 'Upcoming'),
        (STATUS_LIVE, 'Live'),
        (STATUS_FINISHED, 'Finished'),
    ]

    match_id = models.CharField(max_length=100, unique=True)
    home_team = models.CharField(max_length=100)
    away_team = models.CharField(max_length=100)
    date = models.DateTimeField()
    location = models.CharField(max_length=200)
    league = models.CharField(max_length=100)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_UPCOMING)
    home_score = models.PositiveSmallIntegerField(null=True, blank=True)
    away_score = models.PositiveSmallIntegerField(null=True, blank=True)
    description = models.TextField(blank=True, default='')

    @property
    def has_score(self) -> bool:
        return self.home_score is not None and self.away_score is not None

    @property
    def effective_status(self) -> str:
        if self.status == self.STATUS_FINISHED:
            return self.STATUS_FINISHED
        if self.status == self.STATUS_LIVE:
            return self.STATUS_LIVE
        if self.has_score:
            return self.STATUS_FINISHED
        now = timezone.now()
        if self.date <= now - timedelta(hours=3):
            return self.STATUS_FINISHED
        if self.date <= now:
            return self.STATUS_LIVE
        return self.STATUS_UPCOMING

    @property
    def is_betting_open(self) -> bool:
        if self.effective_status not in (self.STATUS_UPCOMING, self.STATUS_LIVE):
            return False
        if timezone.now() >= self.date + timedelta(minutes=110):
            return False
        details = getattr(self, 'details', None)
        if details is None:
            return False
        return details.odd_1 > 0 and details.odds_draw > 0 and details.odd_2 > 0

    def get_winning_selection(self) -> str | None:
        if self.effective_status != self.STATUS_FINISHED or not self.has_score:
            return None
        if self.home_score > self.away_score:
            return Bet.SELECTION_HOME
        if self.home_score == self.away_score:
            return Bet.SELECTION_DRAW
        return Bet.SELECTION_AWAY

    def __str__(self):
        return f"{self.match_id}, {self.home_team} vs {self.away_team} on {self.date.strftime('%Y-%m-%d %H:%M')}"

class Match_details(models.Model):
    match = models.OneToOneField(
        Match,
        on_delete=models.CASCADE,
        related_name='details',
        null=True,
        blank=True,
    )
    team_home = models.CharField(max_length=100)
    team_away = models.CharField(max_length=100)
    time = models.DateTimeField()
    odd_1 = models.DecimalField(max_digits=6, decimal_places=2)
    odd_2 = models.DecimalField(max_digits=6, decimal_places=2)
    odds_draw = models.DecimalField(max_digits=6, decimal_places=2)
    over_2_5 = models.DecimalField(max_digits=6, decimal_places=2)
    under_2_5 = models.DecimalField(max_digits=6, decimal_places=2)
    extra_odds = models.JSONField(default=dict, blank=True)

    def __str__(self):
        return (
            f'{self.team_home} vs {self.team_away} at {self.time.strftime("%Y-%m-%d %H:%M")}: '
            f'{self.odd_1}/{self.odds_draw}/{self.odd_2}'
        )


class Bet(models.Model):
    SELECTION_HOME = '1'
    SELECTION_DRAW = 'X'
    SELECTION_AWAY = '2'
    SELECTION_CHOICES = [
        (SELECTION_HOME, 'Home (1)'),
        (SELECTION_DRAW, 'Draw (X)'),
        (SELECTION_AWAY, 'Away (2)'),
    ]

    STATUS_PENDING = 'pending'
    STATUS_WON = 'won'
    STATUS_LOST = 'lost'
    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_WON, 'Won'),
        (STATUS_LOST, 'Lost'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='bets',
    )
    match = models.ForeignKey(
        Match,
        on_delete=models.CASCADE,
        related_name='bets',
    )
    selection = models.CharField(max_length=1, choices=SELECTION_CHOICES)
    stake = models.DecimalField(max_digits=12, decimal_places=2)
    odds = models.DecimalField(max_digits=6, decimal_places=2)
    potential_payout = models.DecimalField(max_digits=12, decimal_places=2)
    payout = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=STATUS_PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    settled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user} - {self.match.match_id} ({self.selection}) {self.stake}$ @ {self.odds}'
