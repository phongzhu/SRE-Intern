from django.urls import path
from .views.pages import home

app_name = 'reporting'
urlpatterns = [path('', home, name='home')]
