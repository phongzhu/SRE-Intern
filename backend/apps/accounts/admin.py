from django.contrib import admin
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth.admin import UserAdmin
from .models import User
from .permissions import can_manage_account
from .services.login_limits import LoginLimitFormMixin


class TechnicalAdminLoginForm(LoginLimitFormMixin, AdminAuthenticationForm):
    pass


admin.site.login_form = TechnicalAdminLoginForm


@admin.register(User)
class PortalUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ('Additional profile fields', {'fields':('middle_name','suffix','email_verified_at')}),
        ('Personalization', {'fields':('avatar','company_logo','website_name','website_tagline','color_scheme','primary_color','secondary_color','background_color','theme_mode','font_size','heading_font','body_font')}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Profile', {'fields':('email','first_name','middle_name','last_name','suffix')}),
    )
    readonly_fields = ('email_verified_at',)
    list_display = ('username','email','first_name','last_name','is_active')

    def get_readonly_fields(self, request, obj=None):
        fields = super().get_readonly_fields(request, obj)
        if request.user.is_superuser:
            return fields
        return (*fields, 'is_staff', 'is_superuser', 'groups', 'user_permissions')

    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj) and (obj is None or can_manage_account(request.user, obj))

    def has_delete_permission(self, request, obj=None):
        return super().has_delete_permission(request, obj) and (obj is None or can_manage_account(request.user, obj))
