from django.db import transaction

from games.models import Match, Match_details
from games.services import settle_match_bets

from .pipeline import ScrapedMatch


@transaction.atomic
def save_scraped_matches(matches: list[ScrapedMatch]) -> int:
    for item in matches:
        existing_match = Match.objects.filter(match_id=item.match_id).select_related('details').first()
        existing_details = getattr(existing_match, 'details', None) if existing_match else None

        location = item.location
        if not item.details_fetched and existing_match and existing_match.location:
            location = existing_match.location

        match_date = item.date
        if not item.has_exact_time and existing_match is not None and existing_match.date is not None:
            match_date = existing_match.date

        match_obj, _ = Match.objects.update_or_create(
            match_id=item.match_id,
            defaults={
                'home_team': item.home_team,
                'away_team': item.away_team,
                'date': match_date,
                'location': location,
                'league': item.league,
                'status': item.status,
                'home_score': item.home_score,
                'away_score': item.away_score,
            },
        )

        over_2_5 = item.over_2_5
        under_2_5 = item.under_2_5
        extra_odds = {k: str(v) for k, v in item.extra_odds.items()}
        if not item.details_fetched and existing_details is not None:
            over_2_5 = existing_details.over_2_5
            under_2_5 = existing_details.under_2_5
            extra_odds = dict(existing_details.extra_odds or {})

        Match_details.objects.update_or_create(
            match=match_obj,
            defaults={
                'team_home': item.home_team,
                'team_away': item.away_team,
                'time': match_date,
                'odd_1': item.odd_1,
                'odds_draw': item.odds_draw,
                'odd_2': item.odd_2,
                'over_2_5': over_2_5,
                'under_2_5': under_2_5,
                'extra_odds': extra_odds,
            },
        )
        settle_match_bets(match_obj)
    return len(matches)
