from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from users.models import UserProfile

from .models import Bet, Match
from .services import place_match_winner_bet, settle_pending_bets_for_user


def get_matches():
    matches = list(Match.objects.select_related('details'))
    live = sorted(
        (m for m in matches if m.effective_status == Match.STATUS_LIVE),
        key=lambda m: m.date,
    )
    upcoming = sorted(
        (m for m in matches if m.effective_status == Match.STATUS_UPCOMING),
        key=lambda m: m.date,
    )
    finished = sorted(
        (m for m in matches if m.effective_status == Match.STATUS_FINISHED),
        key=lambda m: m.date,
        reverse=True,
    )
    return live + upcoming + finished


def games_list(request):
    return render(request, 'games/games_list.html', {'matches': get_matches()})


def match_detail(request, match_id):
    match = get_object_or_404(Match.objects.select_related('details'), match_id=match_id)

    if request.method == 'POST':
        if not request.user.is_authenticated:
            return redirect('login')
        selection = request.POST.get('selection', '').strip()
        try:
            stake = Decimal(request.POST.get('stake', '').strip())
        except InvalidOperation:
            stake = Decimal('0')

        try:
            bet = place_match_winner_bet(request.user, match, selection, stake)
        except ValueError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(
                request,
                f'Bet placed: {bet.get_selection_display()} for {bet.stake}$ at {bet.odds} '
                f'(potential payout: {bet.potential_payout}$).',
            )
            return redirect('games:match_detail', match_id=match.match_id)

    user_bets = []
    user_balance = None
    if request.user.is_authenticated:
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        user_balance = profile.userBalance
        user_bets = list(Bet.objects.filter(user=request.user, match=match))

    return render(
        request,
        'games/match_detail.html',
        {
            'match': match,
            'user_bets': user_bets,
            'user_balance': user_balance,
        },
    )


@login_required
def my_bets(request):
    settle_pending_bets_for_user(request.user)
    bets = list(Bet.objects.filter(user=request.user).select_related('match'))
    total_staked = sum((b.stake for b in bets), Decimal('0.00'))
    total_payout = sum((b.payout for b in bets if b.status == Bet.STATUS_WON), Decimal('0.00'))
    pending_count = sum(1 for b in bets if b.status == Bet.STATUS_PENDING)
    won_count = sum(1 for b in bets if b.status == Bet.STATUS_WON)

    return render(
        request,
        'games/my_bets.html',
        {
            'bets': bets,
            'total_staked': total_staked,
            'total_payout': total_payout,
            'pending_count': pending_count,
            'won_count': won_count,
        },
    )