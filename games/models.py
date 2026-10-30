from django.db import models

# Create your models here.
class Match(models.Model):
    match_id = models.CharField(max_length=100, unique=True)
    home_team = models.CharField(max_length=100)
    away_team = models.CharField(max_length=100)
    date = models.DateTimeField()
    location = models.CharField(max_length=200)
    league=models.CharField(max_length=100)
 

    def __str__(self):
        return f"{self.match_id}, {self.home_team} vs {self.away_team} on {self.date.strftime('%Y-%m-%d %H:%M')}"
