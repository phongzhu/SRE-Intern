from django.db.models import Count, Prefetch, Q

from apps.accounts.roles import ADMIN

from .models import Comment, ModerationEvent, Post, PostReport


def visible_posts():
    return Post.objects.filter(hidden=False)


def display_name(user):
    return (user.get_full_name() or user.username) if user else 'Former member'


def author_name(entry):
    return 'Anonymous Intern' if entry.anonymous else display_name(entry.author)


def _entry(entry, user):
    """The only place an author is turned into output. `own` is about the reader, nobody else."""
    return {
        'id': entry.pk, 'name': author_name(entry), 'anonymous': entry.anonymous, 'role': entry.role,
        'own': entry.author_id == user.pk, 'date': entry.created_at.isoformat(), 'message': entry.message,
    }


def wall_data(user, role):
    posts = visible_posts().select_related('author').prefetch_related(
        Prefetch('comments', Comment.objects.select_related('author')),
        Prefetch('reports', PostReport.objects.filter(dismissed=False), to_attr='open_reports'),
    )
    rows = [{
        **_entry(post, user), 'title': post.title, 'category': post.get_category_display(),
        'status': post.get_status_display(), 'pinned': post.pinned,
        'report': ' · '.join(report.reason for report in post.open_reports) if role == ADMIN else '',
        'comments': [{**_entry(comment, user), 'parent': comment.parent_id} for comment in post.comments.all()],
    } for post in posts]
    history = [{
        'action': event.action, 'title': event.title, 'name': display_name(event.actor), 'date': event.created_at.isoformat(),
    } for event in ModerationEvent.objects.select_related('actor')] if role == ADMIN else []
    return {'posts': rows, 'history': history}


def wall_preview():
    """Counts and the two newest posts for the home page."""
    posts = visible_posts()
    newest = posts.select_related('author').annotate(comment_count=Count('comments'))[:2]
    return {
        **posts.aggregate(total=Count('pk'), addressed=Count('pk', filter=Q(status=Post.Status.ADDRESSED))),
        'posts': [{'id': post.pk, 'title': post.title, 'author': author_name(post), 'comments': post.comment_count} for post in newest],
    }
