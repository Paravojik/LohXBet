from django.db import transaction

from games.models import Match, Match_details

from .pipeline import ScrapedMatch


@transaction.atomic
def save_scraped_matches(matches: list[ScrapedMatch]) -> int:
    for item in matches:
        match_obj, _ = Match.objects.update_or_create(
            match_id=item.match_id,
            defaults={
                'home_team': item.home_team,
                'away_team': item.away_team,
                'date': item.date,
                'location': item.location,
                'league': item.league,
                'status': item.status,
                'home_score': item.home_score,
                'away_score': item.away_score,
            },
        )
        Match_details.objects.update_or_create(
            match=match_obj,
            defaults={
                'team_home': item.home_team,
                'team_away': item.away_team,
                'time': item.date,
                'odd_1': item.odd_1,
                'odds_draw': item.odds_draw,
                'odd_2': item.odd_2,
                'over_2_5': item.over_2_5,
                'under_2_5': item.under_2_5,
                'extra_odds': {k: str(v) for k, v in item.extra_odds.items()},
            },
        )
    return len(matches)
