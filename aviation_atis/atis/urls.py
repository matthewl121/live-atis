from django.urls import path
from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("api/reports/", views.reports_api, name="reports_api"),
    path("api/airport-search/", views.airport_search_api, name="airport_search_api"),
    path("api/ralph-audio/", views.ralph_audio_api, name="ralph_audio_api"),
]