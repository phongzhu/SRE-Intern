from django.urls import path
from .views.pages import home

app_name = 'notifications'
urlpatterns = [path('', home, name='home')]
