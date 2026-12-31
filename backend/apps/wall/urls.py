from django.urls import path

from . import views

app_name = 'wall'
urlpatterns = [
    path('data/', views.data, name='data'),
    path('posts/', views.save, name='create'),
    path('posts/<int:pk>/', views.save, name='save'),
    path('posts/<int:pk>/delete/', views.delete, name='delete'),
    path('posts/<int:pk>/comment/', views.comment, name='comment'),
    path('posts/<int:pk>/report/', views.report, name='report'),
    path('posts/<int:pk>/moderate/', views.moderate, name='moderate'),
]
