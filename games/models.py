from datetime import timedelta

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
        if self.status == self.STATUS_FINISHED or self.has_score:
            return self.STATUS_FINISHED
        if self.status == self.STATUS_LIVE:
            return self.STATUS_LIVE
        now = timezone.now()
        if self.date <= now - timedelta(hours=3):
            return self.STATUS_FINISHED
        if self.date <= now:
            return self.STATUS_LIVE
        return self.STATUS_UPCOMING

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
