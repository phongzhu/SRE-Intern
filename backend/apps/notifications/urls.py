from django.urls import path

from .views.pages import compose, home

app_name = 'notifications'
urlpatterns = [
    path('', home, name='home'),
    path('compose/', compose, name='compose'),
    path('announcements/<int:pk>/edit/', compose, name='edit_announcement'),
]
