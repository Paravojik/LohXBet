from django.contrib import admin

from .models import Match


@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    list_display = ('match_id', 'home_team', 'away_team', 'date', 'league')
    list_filter = ('league', 'date')
    search_fields = ('match_id', 'home_team', 'away_team', 'league')
