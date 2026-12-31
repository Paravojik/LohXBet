from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from users.models import UserProfile

from .models import Bet, Match

CENT = Decimal('0.01')


def _odds_for_selection(match: Match, selection: str) -> Decimal:
    details = match.details
    mapping = {
        Bet.SELECTION_HOME: details.odd_1,
        Bet.SELECTION_DRAW: details.odds_draw,
        Bet.SELECTION_AWAY: details.odd_2,
    }
    return mapping[selection]


def place_match_winner_bet(user, match: Match, selection: str, stake: Decimal) -> Bet:
    if selection not in (Bet.SELECTION_HOME, Bet.SELECTION_DRAW, Bet.SELECTION_AWAY):
        raise ValueError('Choose Home (1), Draw (X), or Away (2).')
    if not stake.is_finite() or stake <= 0:
        raise ValueError('Enter a positive stake amount.')

    stake = stake.quantize(CENT)
    if stake <= 0:
        raise ValueError('Stake must be at least 0.01.')

    with transaction.atomic():
        locked_match = Match.objects.select_related('details').select_for_update().get(pk=match.pk)
        if not locked_match.is_betting_open:
            raise ValueError('Betting is closed for this match.')

        odds = _odds_for_selection(locked_match, selection)
        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile = UserProfile.objects.select_for_update().get(pk=profile.pk)
        if profile.userBalance < stake:
            raise ValueError('Insufficient balance.')

        profile.userBalance -= stake
        profile.save(update_fields=['userBalance'])

        potential_payout = (stake * odds).quantize(CENT)
        return Bet.objects.create(
            user=user,
            match=locked_match,
            selection=selection,
            stake=stake,
            odds=odds,
            potential_payout=potential_payout,
        )


def settle_match_bets(match: Match) -> int:
    winning = match.get_winning_selection()
    if winning is None:
        return 0

    now = timezone.now()
    with transaction.atomic():
        pending_bets = list(
            Bet.objects.select_for_update()
            .filter(match=match, status=Bet.STATUS_PENDING)
            .select_related('user')
        )
        if not pending_bets:
            return 0

        winner_user_ids = {bet.user_id for bet in pending_bets if bet.selection == winning}
        for uid in winner_user_ids:
            UserProfile.objects.get_or_create(user_id=uid)
        profiles = {
            p.user_id: p
            for p in UserProfile.objects.select_for_update().filter(user_id__in=winner_user_ids)
        }

        for bet in pending_bets:
            if bet.selection == winning:
                payout = (bet.stake * bet.odds).quantize(CENT)
                bet.status = Bet.STATUS_WON
                bet.payout = payout
                profiles[bet.user_id].userBalance += payout
            else:
                bet.status = Bet.STATUS_LOST
                bet.payout = Decimal('0.00')
            bet.settled_at = now

        for profile in profiles.values():
            profile.save(update_fields=['userBalance'])
        Bet.objects.bulk_update(pending_bets, ['status', 'payout', 'settled_at'])
        return len(pending_bets)


def settle_pending_bets_for_user(user) -> int:
    match_ids = (
        Bet.objects.filter(
            user=user,
            status=Bet.STATUS_PENDING,
            match__home_score__isnull=False,
            match__away_score__isnull=False,
        )
        .values_list('match_id', flat=True)
        .distinct()
    )
    settled = 0
    for match in Match.objects.filter(pk__in=match_ids):
        settled += settle_match_bets(match)
    return settled
