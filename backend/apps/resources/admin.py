from django.contrib import admin

from .models import Resource, ResourceType


@admin.register(Resource)
class ResourceAdmin(admin.ModelAdmin):
    list_display = ('title', 'resource_type', 'is_published', 'updated_at')
    list_filter = ('resource_type', 'is_published')
    search_fields = ('title', 'description')


@admin.register(ResourceType)
class ResourceTypeAdmin(admin.ModelAdmin):
    list_display = ('name', 'content_kind')
    search_fields = ('name',)
