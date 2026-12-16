from django.urls import path

from . import views

app_name = 'tasks'
urlpatterns = [
    path('', views.home, name='home'),
    path('types/new/', views.manage_type, name='create_type'),
    path('types/edit/', views.manage_type, {'action': 'edit'}, name='edit_type'),
    path('types/delete/', views.manage_type, {'action': 'delete'}, name='delete_type'),
    path('alerts/', views.alerts, name='alerts'),
    path('availability/', views.availability, name='availability'),
    path('workload/', views.workload, name='workload'),
    path('assign/', views.assign, name='assign'),
    path('attachments/<int:pk>/', views.download_attachment, name='attachment'),
    path('log/', views.log_activity, name='log'),
    path('<int:pk>/', views.detail, name='detail'),
    path('<int:pk>/delete/', views.delete_task, name='delete'),
    path('<int:pk>/edit/', views.edit, name='edit'),
    path('<int:pk>/status/', views.update_status, name='update_status'),
    path('<int:pk>/comments/', views.comment, name='comment'),
    path('<int:pk>/updates/<int:update_id>/reply/', views.comment, name='reply'),
]
