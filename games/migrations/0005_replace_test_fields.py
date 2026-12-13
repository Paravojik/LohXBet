from django.db import migrations, models


def initialize_odds(apps, schema_editor):
    test_model = apps.get_model('games', 'Test')
    for record in test_model.objects.all():
        teams = [team.strip() for team in record.teams.split('-', 1)]
        record.team_1 = teams[0]
        record.team_2 = teams[1] if len(teams) == 2 else teams[0]
        record.odd_1 = 0
        record.odd_2 = 0
        record.odds_draw = 0
        record.over_2_5 = 0
        record.under_2_5 = 0
        record.save()


class Migration(migrations.Migration):

    dependencies = [
        ('games', '0004_alter_test_odds'),
    ]

    operations = [
        migrations.AddField(
            model_name='test',
            name='team_1',
            field=models.CharField(max_length=100, null=True),
        ),
        migrations.AddField(
            model_name='test',
            name='team_2',
            field=models.CharField(max_length=100, null=True),
        ),
        migrations.AddField(
            model_name='test',
            name='odd_1',
            field=models.DecimalField(
                decimal_places=2,
                max_digits=6,
                null=True,
            ),
        ),
        migrations.AddField(
            model_name='test',
            name='odd_2',
            field=models.DecimalField(
                decimal_places=2,
                max_digits=6,
                null=True,
            ),
        ),
        migrations.AddField(
            model_name='test',
            name='odds_draw',
            field=models.DecimalField(
                decimal_places=2,
                max_digits=6,
                null=True,
            ),
        ),
        migrations.AddField(
            model_name='test',
            name='over_2_5',
            field=models.DecimalField(
                decimal_places=2,
                max_digits=6,
                null=True,
            ),
        ),
        migrations.AddField(
            model_name='test',
            name='under_2_5',
            field=models.DecimalField(
                decimal_places=2,
                max_digits=6,
                null=True,
            ),
        ),
        migrations.RunPython(initialize_odds, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='test',
            name='team_1',
            field=models.CharField(max_length=100),
        ),
        migrations.AlterField(
            model_name='test',
            name='team_2',
            field=models.CharField(max_length=100),
        ),
        migrations.AlterField(
            model_name='test',
            name='odd_1',
            field=models.DecimalField(decimal_places=2, max_digits=6),
        ),
        migrations.AlterField(
            model_name='test',
            name='odd_2',
            field=models.DecimalField(decimal_places=2, max_digits=6),
        ),
        migrations.AlterField(
            model_name='test',
            name='odds_draw',
            field=models.DecimalField(decimal_places=2, max_digits=6),
        ),
        migrations.AlterField(
            model_name='test',
            name='over_2_5',
            field=models.DecimalField(decimal_places=2, max_digits=6),
        ),
        migrations.AlterField(
            model_name='test',
            name='under_2_5',
            field=models.DecimalField(decimal_places=2, max_digits=6),
        ),
        migrations.RemoveField(model_name='test', name='teams'),
        migrations.RemoveField(model_name='test', name='odds'),
    ]
