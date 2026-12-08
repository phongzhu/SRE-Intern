from django.urls import path
from .views.pages import archive_environment, environment_detail, home

app_name = 'sandbox'
urlpatterns = [
    path('', home, name='home'),
    path('environments/<int:pk>/', environment_detail, name='environment_detail'),
    path('environments/<int:pk>/archive/', archive_environment, name='archive_environment'),
]
