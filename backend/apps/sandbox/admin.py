from django.contrib import admin

from .models import Assignment, Environment, EnvironmentStatusHistory, Exercise, SandboxActivity, ServiceEndpoint


class EndpointInline(admin.TabularInline):
    model = ServiceEndpoint
    extra = 0


@admin.register(Environment)
class EnvironmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'environment_type', 'status', 'hostname', 'is_archived', 'last_verified')
    list_filter = ('status', 'environment_type', 'is_archived')
    search_fields = ('name', 'hostname', 'description')
    inlines = (EndpointInline,)


@admin.register(Assignment)
class AssignmentAdmin(admin.ModelAdmin):
    list_display = ('intern', 'environment', 'start_date', 'end_date', 'assigned_by')
    list_filter = ('environment', 'start_date', 'end_date')
    search_fields = ('intern__username', 'intern__first_name', 'intern__last_name', 'environment__name')


@admin.register(Exercise)
class ExerciseAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'level', 'is_published', 'is_archived')
    list_filter = ('category', 'level', 'is_published', 'is_archived')
    search_fields = ('title', 'objective', 'instructions')


@admin.register(EnvironmentStatusHistory)
class EnvironmentStatusHistoryAdmin(admin.ModelAdmin):
    list_display = ('environment', 'old_status', 'new_status', 'changed_by', 'created_at')
    readonly_fields = ('environment', 'old_status', 'new_status', 'changed_by', 'note', 'created_at')


@admin.register(SandboxActivity)
class SandboxActivityAdmin(admin.ModelAdmin):
    list_display = ('description', 'environment', 'actor', 'created_at')
    readonly_fields = ('environment', 'actor', 'description', 'created_at')
