from django.urls import path

from .views import daily
from .views.exports import export_pdf, weekly_report_pdf
from .views.observations import observation_create, observation_detail, observation_evidence
from .views.pages import home
from .views.weekly_reports import weekly_report_create, weekly_report_detail, weekly_report_history

app_name = 'reporting'
urlpatterns = [
    path('', home, name='home'),
    path('daily/', daily.home, name='daily'),
    path('daily/<int:pk>/', daily.detail, name='daily_detail'),
    path('daily/<int:pk>/pdf/', daily.pdf, name='daily_pdf'),
    path('observations/new/', observation_create, name='observation_create'),
    path('observations/<int:pk>/', observation_detail, name='observation_detail'),
    path('observations/<int:pk>/evidence/', observation_evidence, name='observation_evidence'),
    path('weekly/new/', weekly_report_create, name='weekly_create'),
    path('weekly/<int:pk>/', weekly_report_detail, name='weekly_detail'),
    path('weekly/<int:pk>/history/', weekly_report_history, name='weekly_history'),
    path('weekly/<int:pk>/pdf/', weekly_report_pdf, name='weekly_pdf'),
    path('exports/pdf/', export_pdf, name='export_pdf'),
]
