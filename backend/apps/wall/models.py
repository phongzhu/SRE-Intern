"""Freedom Wall records.

The author of an anonymous post is stored so they can still edit or delete it. Never expose it:
do not register these models in the technical admin, and do not add post authors to audit records.
"""
from django.conf import settings
from django.db import models
from django.utils import timezone


class Entry(models.Model):
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='+')
    role = models.CharField(max_length=10)
    anonymous = models.BooleanField(default=False)
    message = models.TextField(max_length=3000)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        abstract = True


class Post(Entry):
    class Category(models.TextChoices):
        GENERAL = 'general', 'General Discussion'
        SUGGESTIONS = 'suggestions', 'Suggestions'
        CONCERNS = 'concerns', 'Concerns'
        APPRECIATION = 'appreciation', 'Appreciation'
        REFLECTIONS = 'reflections', 'Learning Reflections'
        REQUESTS = 'requests', 'Activity Requests'
        QUESTIONS = 'questions', 'Technical Questions'

    class Status(models.TextChoices):
        NONE = '', ''
        UNADDRESSED = 'unaddressed', 'Unaddressed'
        UNDER_REVIEW = 'under_review', 'Under Review'
        ADDRESSED = 'addressed', 'Addressed'

    title = models.CharField(max_length=120)
    category = models.CharField(max_length=12, choices=Category.choices)
    # Only feedback categories have a status.
    status = models.CharField(max_length=12, choices=Status.choices, blank=True)
    pinned = models.BooleanField(default=False)
    hidden = models.BooleanField(default=False)

    class Meta:
        ordering = ('-created_at', '-pk')

    def __str__(self):
        return self.title


class Comment(Entry):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='comments')
    parent = models.ForeignKey('self', null=True, blank=True, on_delete=models.CASCADE, related_name='replies')

    class Meta:
        ordering = ('created_at', 'pk')


class PostReport(models.Model):
    """A reader's request for an admin to look at a post. Open until an admin dismisses it."""

    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='reports')
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='+')
    reason = models.CharField(max_length=500)
    dismissed = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ('created_at', 'pk')
        constraints = [
            models.UniqueConstraint(fields=('post', 'reporter'), condition=models.Q(dismissed=False), name='wall_one_open_report'),
        ]


class ModerationEvent(models.Model):
    """What admins and mentors did. Keeps the title because removed posts are deleted."""

    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='+')
    action = models.CharField(max_length=40)
    title = models.CharField(max_length=120)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ('-created_at', '-pk')
