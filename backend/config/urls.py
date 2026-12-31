from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView
from apps.common.views import dashboard, health

urlpatterns = [
    path('', dashboard, name='dashboard'),
    path('health/', health, name='health'),
    path('admin/', RedirectView.as_view(pattern_name='accounts:home', permanent=False), name='admin-portal'),
    path('technical-admin/', admin.site.urls),
    path('accounts/', include('apps.accounts.urls')),
    path('resources/', include('apps.resources.urls')),
    path('reporting/', include('apps.reporting.urls')),
    path('schedule/', include('apps.scheduling.urls')),
    path('tasks/', include('apps.tasks.urls')),
    path('sandbox/', include('apps.sandbox.urls')),
    path('wall/', include('apps.wall.urls')),
    path('audit/', include('apps.audit.urls')),
    path('notifications/', include('apps.notifications.urls')),
]
admin.site.site_header = 'SRE Intern Portal | Technical administration'
admin.site.site_title = 'SRE Intern Portal'
