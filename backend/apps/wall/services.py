from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from apps.accounts.roles import ADMIN, INTERN, MENTOR
from apps.audit.models import AuditEvent
from apps.audit.services import record_event

from .models import Comment, ModerationEvent, Post, PostReport

Status = Post.Status
FEEDBACK = {Post.Category.SUGGESTIONS, Post.Category.CONCERNS, Post.Category.REQUESTS}

# Action: who may do it, what the history says, audit action.
MODERATION = {
    'pin': ({ADMIN}, 'Post pinned', AuditEvent.Action.UPDATE),
    'unpin': ({ADMIN}, 'Post unpinned', AuditEvent.Action.UPDATE),
    'hide': ({ADMIN}, 'Post hidden', AuditEvent.Action.UNPUBLISH),
    'remove': ({ADMIN}, 'Post removed', AuditEvent.Action.DELETE),
    'dismiss': ({ADMIN}, 'Report dismissed', AuditEvent.Action.REVIEW),
    'reviewing': ({ADMIN, MENTOR}, 'Feedback under review', AuditEvent.Action.REVIEW),
    'address': ({ADMIN, MENTOR}, 'Feedback addressed', AuditEvent.Action.REVIEW),
}


def _starting_status(category):
    return Status.UNADDRESSED if category in FEEDBACK else Status.NONE


@transaction.atomic
def save_post(*, user, role, values, post=None):
    """Create a post, or update the author's own. Only interns may post anonymously."""
    if post is None:
        post = Post(author=user, role=role)
    else:
        post = Post.objects.select_for_update().get(pk=post.pk)
        if post.author_id != user.pk:
            raise PermissionDenied
    if post.category != values['category']:
        post.status = _starting_status(values['category'])
    post.category, post.title, post.message = values['category'], values['title'], values['message']
    post.anonymous = values['anonymous'] and post.role == INTERN
    post.save()
    if post.anonymous:
        # The author's earlier comments would otherwise give them away.
        post.comments.filter(author=user).update(anonymous=True)
    return post


def add_comment(*, user, role, post, message, parent=None):
    anonymous = post.anonymous and post.author_id == user.pk
    return Comment.objects.create(post=post, author=user, role=role, anonymous=anonymous, message=message, parent=parent)


def report_post(*, user, post, reason):
    if post.author_id == user.pk:
        raise PermissionDenied
    PostReport.objects.update_or_create(post=post, reporter=user, dismissed=False, defaults={'reason': reason})


@transaction.atomic
def moderate_post(*, user, role, post, action):
    if action not in MODERATION:
        raise ValidationError('Choose a valid action.')
    roles, label, audit_action = MODERATION[action]
    if role not in roles:
        raise PermissionDenied
    post = Post.objects.select_for_update().get(pk=post.pk)
    if action in ('reviewing', 'address') and post.status in (
        Status.NONE, Status.ADDRESSED, Status.UNDER_REVIEW if action == 'reviewing' else None,
    ):
        raise ValidationError('This post is not waiting for that action. Reload the page and try again.')
    ModerationEvent.objects.create(actor=user, action=label, title=post.title)
    # Names the moderator and the post, never the post's author.
    record_event(actor=user, module=AuditEvent.Module.WALL, action=audit_action, description=label, target=post)
    if action == 'remove':
        post.delete()
        return
    if action == 'dismiss':
        post.reports.filter(dismissed=False).update(dismissed=True)
        return
    if action in ('pin', 'unpin'):
        post.pinned = action == 'pin'
    elif action == 'hide':
        post.hidden = True
    else:
        post.status = Status.ADDRESSED if action == 'address' else Status.UNDER_REVIEW
    post.save(update_fields=('pinned', 'hidden', 'status'))
