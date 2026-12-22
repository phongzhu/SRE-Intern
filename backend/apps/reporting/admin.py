from django.contrib import admin

from .models import Observation, ObservationReview, ObservationRevision, Report, ReportEvent, WeeklyReport, WeeklyReportReview, WeeklyReportRevision


class ObservationRevisionInline(admin.TabularInline):
    model = ObservationRevision
    extra = 0
    can_delete = False
    def has_add_permission(self, request, obj=None):
        return False
    readonly_fields = ('revision_number', 'snapshot', 'feedback', 'status', 'submitted_at', 'archived_at')


class ObservationReviewInline(admin.TabularInline):
    model = ObservationReview
    extra = 0
    can_delete = False
    def has_add_permission(self, request, obj=None):
        return False
    readonly_fields = ('reviewer', 'action', 'feedback', 'created_at')


@admin.register(Observation)
class ObservationAdmin(admin.ModelAdmin):
    list_display = ('service', 'intern', 'observed_at', 'cpu_percent', 'memory_percent', 'condition', 'status')
    list_filter = ('status', 'condition', 'tool')
    search_fields = ('service', 'tool', 'intern__username', 'intern__first_name', 'intern__last_name')
    readonly_fields = tuple(field.name for field in Observation._meta.fields)
    inlines = (ObservationRevisionInline, ObservationReviewInline)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class WeeklyReportRevisionInline(admin.TabularInline):
    model = WeeklyReportRevision
    extra = 0
    can_delete = False
    def has_add_permission(self, request, obj=None):
        return False
    readonly_fields = ('revision_number', 'snapshot', 'feedback', 'status', 'submitted_at', 'archived_at')


class WeeklyReportReviewInline(admin.TabularInline):
    model = WeeklyReportReview
    extra = 0
    can_delete = False
    def has_add_permission(self, request, obj=None):
        return False
    readonly_fields = ('reviewer', 'action', 'feedback', 'created_at')


@admin.register(WeeklyReport)
class WeeklyReportAdmin(admin.ModelAdmin):
    list_display = ('intern', 'week_start', 'week_end', 'revision_number', 'status', 'submitted_at')
    list_filter = ('status', 'week_start')
    search_fields = ('intern__username', 'intern__first_name', 'intern__last_name')
    readonly_fields = tuple(field.name for field in WeeklyReport._meta.fields)
    inlines = (WeeklyReportRevisionInline, WeeklyReportReviewInline)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class ReportEventInline(admin.TabularInline):
    model = ReportEvent
    extra = 0
    can_delete = False
    readonly_fields = ('actor', 'role', 'label', 'feedback', 'snapshot', 'created_at')

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ('title', 'owner', 'kind', 'status', 'start', 'updated_at')
    list_filter = ('kind', 'status')
    search_fields = ('owner__username', 'owner__first_name', 'owner__last_name')
    readonly_fields = tuple(field.name for field in Report._meta.fields)
    inlines = (ReportEventInline,)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
