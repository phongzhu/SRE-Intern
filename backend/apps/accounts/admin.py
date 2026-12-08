from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User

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
