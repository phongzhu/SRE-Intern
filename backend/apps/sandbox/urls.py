from django.urls import path
from .views.pages import home

app_name = 'sandbox'
urlpatterns = [path('', home, name='home')]
