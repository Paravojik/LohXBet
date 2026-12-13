from django.contrib import admin

from .models import Match, Match_details


@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    list_display = ('match_id', 'home_team', 'away_team', 'status', 'home_score', 'away_score', 'date', 'league')
    list_filter = ('league', 'status', 'date')
    search_fields = ('match_id', 'home_team', 'away_team', 'league')


@admin.register(Match_details)
class MatchDetailsAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'team_home',
        'team_away',
        'time',
        'odd_1',
        'odd_2',
        'odds_draw',
        'over_2_5',
        'under_2_5',
    )
    search_fields = ('team_home', 'team_away')
