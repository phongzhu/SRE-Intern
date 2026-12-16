from django.urls import path

from . import views

app_name = 'tasks'
urlpatterns = [
    path('', views.home, name='home'),
    path('availability/', views.availability, name='availability'),
    path('workload/', views.workload, name='workload'),
    path('assign/', views.assign, name='assign'),
    path('attachments/<int:pk>/', views.download_attachment, name='attachment'),
    path('log/', views.log_activity, name='log'),
    path('<int:pk>/', views.detail, name='detail'),
    path('<int:pk>/edit/', views.edit, name='edit'),
    path('<int:pk>/status/', views.update_status, name='update_status'),
    path('<int:pk>/feedback/', views.feedback, name='feedback'),
]
