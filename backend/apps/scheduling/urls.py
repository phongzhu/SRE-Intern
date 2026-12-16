from django.urls import path

from . import views

app_name = 'scheduling'
urlpatterns = [
    path('', views.home, name='home'),
    path('cell/<int:intern_id>/<str:day>/', views.cell_detail, name='cell'),
    path('requests/new/', views.file_request, name='file_request'),
    path('rotations/new/', views.configure, name='configure'),
    path('rotations/<int:pk>/', views.rotation_detail, name='rotation_detail'),
    path('rotations/<int:pk>/delete/', views.delete_rotation, name='delete_rotation'),
    path('rotations/<int:pk>/edit/', views.configure, name='edit_rotation'),
    path('rotations/<int:pk>/stop-repeating/', views.stop_repetition, name='stop_repetition'),
    path('rotations/<int:pk>/archive/', views.archive_rotation, name='archive_rotation'),
    path('groups/new/', views.group_form, name='create_group'),
    path('groups/<int:pk>/edit/', views.group_form, name='edit_group'),
]
