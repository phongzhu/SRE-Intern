from django.urls import path
from .views.pages import home

app_name = 'audit'
urlpatterns = [path('', home, name='home')]
