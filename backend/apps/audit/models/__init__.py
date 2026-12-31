from django.conf import settings
from django.db import models


class AuditEvent(models.Model):
    class Module(models.TextChoices):
        AUTH = 'auth', 'Authentication'
        USERS = 'users', 'User Management'
        RESOURCES = 'resources', 'Resources'
        OBSERVATIONS = 'observations', 'Observations'
        REPORTS = 'reports', 'Reports'
        SANDBOX = 'sandbox', 'Sandbox'
        TASKS = 'tasks', 'Tasks'
        SCHEDULING = 'scheduling', 'Intern Schedule'
        WALL = 'wall', 'Freedom Wall'
        NOTIFICATIONS = 'notifications', 'Notifications'
        AUDIT = 'audit', 'Audit Trail'

    class Action(models.TextChoices):
        LOGIN = 'login', 'Signed in'
        LOGOUT = 'logout', 'Signed out'
        LOGIN_FAILED = 'login_failed', 'Failed login'
        PASSWORD = 'password', 'Changed password'
        CREATE = 'create', 'Created'
        UPDATE = 'update', 'Updated'
        DELETE = 'delete', 'Deleted'
        ACTIVATE = 'activate', 'Activated'
        DEACTIVATE = 'deactivate', 'Deactivated'
        ROLES = 'roles', 'Changed roles'
        PUBLISH = 'publish', 'Published'
        UNPUBLISH = 'unpublish', 'Unpublished'
        ARCHIVE = 'archive', 'Archived'
        SUBMIT = 'submit', 'Submitted'
        REVIEW = 'review', 'Reviewed'
        ASSIGN = 'assign', 'Assigned'
        END_ASSIGNMENT = 'end_assignment', 'Ended assignment'
        EXPORT = 'export', 'Exported'

    class Role(models.TextChoices):
        ADMIN = 'admin', 'Admin'
        INTERN = 'intern', 'Intern'
        MENTOR = 'mentor', 'Mentor'
        OTHER = 'other', 'Other'
        UNKNOWN = 'unknown', 'Unknown'

    class Outcome(models.TextChoices):
        SUCCESS = 'success', 'Success'
        FAILURE = 'failure', 'Failure'

    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    actor_identifier = models.CharField(max_length=150)
    actor_role = models.CharField(max_length=12, choices=Role.choices)
    action = models.CharField(max_length=16, choices=Action.choices)
    module = models.CharField(max_length=16, choices=Module.choices)
    target_type = models.CharField(max_length=50, blank=True)
    target_id = models.CharField(max_length=64, blank=True)
    description = models.CharField(max_length=250)
    previous_values = models.JSONField(default=dict)
    new_values = models.JSONField(default=dict)
    outcome = models.CharField(max_length=10, choices=Outcome.choices, default=Outcome.SUCCESS)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at', '-pk')
        indexes = [
            models.Index(fields=('created_at', 'id')),
            models.Index(fields=('module', 'created_at')),
            models.Index(fields=('action', 'created_at')),
        ]
