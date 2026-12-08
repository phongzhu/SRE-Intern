from django.urls import path

from .views import pages

app_name = 'resources'
urlpatterns = [
    path('', pages.home, name='home'),
    path('new/', pages.edit, name='create'),
    path('types/new/', pages.create_type, name='create_type'),
    path('<int:pk>/', pages.detail, name='detail'),
    path('<int:pk>/edit/', pages.edit, name='edit'),
    path('<int:pk>/download/', pages.download, name='download'),
]
