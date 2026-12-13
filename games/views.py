from django.shortcuts import get_object_or_404, render

from .models import Match


def get_matches():
    return Match.objects.select_related('details').order_by('date')


def games_list(request):
    return render(request, 'games/games_list.html', {'matches': get_matches()})


def match_detail(request, match_id):
    match = get_object_or_404(Match.objects.select_related('details'), match_id=match_id)
    return render(request, 'games/match_detail.html', {'match': match})