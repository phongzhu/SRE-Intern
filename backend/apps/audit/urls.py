from django.urls import path

from .views.pages import detail, export, home

app_name = 'audit'
urlpatterns = [
    path('', home, name='home'),
    path('export/', export, name='export'),
    path('<int:pk>/', detail, name='detail'),
]
