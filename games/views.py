from django.shortcuts import render

from .models import Match


def get_matches():
    return Match.objects.order_by('date')


def games_list(request):
    return render(request, 'games/games_list.html', {'matches': get_matches()})

def match_detail(request, match_id):
    match = Match.objects.get(match_id=match_id)
    return render(request, 'games/match_detail.html', {'match': match})