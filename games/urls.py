from django.urls import path

from . import views

app_name = 'games'

urlpatterns = [
    path('', views.games_list, name='list'),

    path('match/<str:match_id>/', views.match_detail, name='match_detail'),
]
    