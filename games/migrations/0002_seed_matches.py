from datetime import datetime

from django.db import migrations
from django.utils import timezone


MATCHES = [
    {
        'match_id': 'PL-2026-001',
        'home_team': 'Arsenal',
        'away_team': 'Chelsea',
        'date': '2026-10-24T15:00:00',
        'location': 'Emirates Stadium',
        'league': 'Premier League',
    },
    {
        'match_id': 'LL-2026-001',
        'home_team': 'Real Madrid',
        'away_team': 'Valencia',
        'date': '2026-10-24T18:30:00',
        'location': 'Santiago Bernabeu',
        'league': 'La Liga',
    },
    {
        'match_id': 'SA-2026-001',
        'home_team': 'Inter Milan',
        'away_team': 'AC Milan',
        'date': '2026-10-25T20:45:00',
        'location': 'San Siro',
        'league': 'Serie A',
    },
    {
        'match_id': 'BL-2026-001',
        'home_team': 'Borussia Dortmund',
        'away_team': 'Bayern Munich',
        'date': '2026-10-25T17:30:00',
        'location': 'Signal Iduna Park',
        'league': 'Bundesliga',
    },
]


def seed_matches(apps, schema_editor):
    match_model = apps.get_model('games', 'Match')
    for match in MATCHES:
        match_model.objects.update_or_create(
            match_id=match['match_id'],
            defaults={
                'home_team': match['home_team'],
                'away_team': match['away_team'],
                'date': timezone.make_aware(datetime.fromisoformat(match['date'])),
                'location': match['location'],
                'league': match['league'],
            },
        )


def remove_matches(apps, schema_editor):
    match_model = apps.get_model('games', 'Match')
    match_model.objects.filter(
        match_id__in=[match['match_id'] for match in MATCHES]
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('games', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_matches, remove_matches),
    ]
