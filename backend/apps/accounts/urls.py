from django.contrib.auth.views import LogoutView, PasswordChangeView, PasswordChangeDoneView
from django.urls import path, reverse_lazy
from .views.login import PortalLoginView
from .views.pages import avatar, company_logo, create_user, edit_user, home, ui_settings, workspace_logo

app_name = 'accounts'
urlpatterns = [
    path('', home, name='home'),
    path('new/', create_user, name='create_user'),
    path('<int:user_id>/edit/', edit_user, name='edit_user'),
    path('settings/', ui_settings, name='ui_settings'),
    path('avatar/', avatar, name='avatar'),
    path('company-logo/', company_logo, name='company_logo'),
    path('workspace-logo/', workspace_logo, name='workspace_logo'),
    path('login/', PortalLoginView.as_view(template_name='accounts/login.html', redirect_authenticated_user=True), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('password/change/', PasswordChangeView.as_view(
        template_name='accounts/password_change.html', success_url=reverse_lazy('accounts:password_change_done')
    ), name='password_change'),
    path('password/changed/', PasswordChangeDoneView.as_view(
        template_name='accounts/password_change_done.html'
    ), name='password_change_done'),
]
