from django.urls import path

from .views import reports
from .views.exports import export
from .views.observations import observation_create, observation_detail, observation_evidence
from .views.pages import SectionRedirect, home

app_name = 'reporting'
urlpatterns = [
    path('', home, name='home'),
    path('data/', reports.data, name='data'),
    path('save/', reports.save, name='save'),
    path('tasks/', reports.tasks, name='tasks'),
    path('export/', export, name='export'),
    path('records/<int:pk>/', reports.detail, name='detail'),
    path('records/<int:pk>/review/', reports.review, name='review'),
    path('files/<int:pk>/', reports.attachment, name='file'),
    path('observations/new/', observation_create, name='observation_create'),
    path('observations/<int:pk>/', observation_detail, name='observation_detail'),
    path('observations/<int:pk>/evidence/', observation_evidence, name='observation_evidence'),
    path('daily/', SectionRedirect.as_view(section='daily'), name='daily'),
    path('daily/<int:pk>/', SectionRedirect.as_view(section='daily'), name='daily_detail'),
    path('weekly/new/', SectionRedirect.as_view(section='new/weekly'), name='weekly_create'),
    path('weekly/<int:pk>/', SectionRedirect.as_view(section='weekly'), name='weekly_detail'),
    path('weekly/<int:pk>/history/', SectionRedirect.as_view(section='weekly')),
]
