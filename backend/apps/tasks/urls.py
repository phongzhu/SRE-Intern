from django.urls import path

from . import views

app_name = 'tasks'
urlpatterns = [
    path('', views.home, name='home'),
    path('availability/', views.availability, name='availability'),
    path('assign/', views.assign, name='assign'),
    path('log/', views.log_activity, name='log'),
    path('<int:pk>/', views.detail, name='detail'),
    path('<int:pk>/edit/', views.edit, name='edit'),
    path('<int:pk>/status/', views.update_status, name='update_status'),
    path('<int:pk>/feedback/', views.feedback, name='feedback'),
]
