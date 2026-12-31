from django.urls import path
from .views import learning
from .views.pages import archive_environment, environment_detail, home

app_name = 'sandbox'
urlpatterns = [
    path('', home, name='home'),
    path('data/', learning.data, name='data'),
    path('modules/', learning.module_save, name='module_create'),
    path('modules/<int:pk>/', learning.module_save, name='module_save'),
    path('modules/<int:pk>/action/', learning.module_action, name='module_action'),
    path('modules/<int:pk>/progress/', learning.progress, name='progress'),
    path('links/', learning.link_save, name='link_create'),
    path('links/<int:pk>/', learning.link_save, name='link_save'),
    path('links/<int:pk>/delete/', learning.link_delete, name='link_delete'),
    path('environments/<int:pk>/', environment_detail, name='environment_detail'),
    path('environments/<int:pk>/archive/', archive_environment, name='archive_environment'),
]
