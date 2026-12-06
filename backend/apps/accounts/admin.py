from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User

@admin.register(User)
class PortalUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ('Additional profile fields', {'fields':('middle_name','suffix','email_verified_at')}),
        ('Personalization', {'fields':('avatar','color_scheme','font_size','heading_font','body_font')}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Profile', {'fields':('email','first_name','middle_name','last_name','suffix')}),
    )
    readonly_fields = ('email_verified_at',)
    list_display = ('username','email','first_name','last_name','is_active')
