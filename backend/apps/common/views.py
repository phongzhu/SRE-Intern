from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db import connection
from django.db.models import Count, Q
from django.db.utils import DatabaseError
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone

from apps.accounts.roles import INTERN, MENTOR
from apps.notifications.selectors.inbox import published_announcements
from apps.tasks.selectors import task_preview
from apps.wall.selectors import wall_preview

from .permissions import is_portal_admin
from .selectors import ACTIVITY_SORT_OPTIONS, recent_intern_activity

@login_required
def dashboard(request):
    user = request.user
    now = timezone.localtime()
    hour = now.hour
    greeting = 'Good morning' if hour < 12 else 'Good afternoon' if hour < 18 else 'Good evening'
    given_names = user.first_name.split(maxsplit=1)
    is_admin = is_portal_admin(user)
    announcements = published_announcements(user, administrator=is_admin)
    context = {
        'current_announcement': announcements.first(),
        'announcement_count': announcements.count(),
        'greeting': greeting,
        'greeting_name': given_names[0] if given_names else user.username,
        'is_portal_admin': is_admin,
        'wall': wall_preview(),
    }

    if not is_admin:
        roles = set(user.groups.values_list('name', flat=True))
        if MENTOR in roles:
            context['mentored_interns'] = user.mentees.filter(
                groups__name=INTERN, is_active=True,
            ).order_by('first_name', 'last_name', 'username')
            context['show_mentees'] = True
        if INTERN in roles:
            context['assigned_mentor'] = user.mentor
            if MENTOR not in roles:
                context.update(task_preview(user))

    if is_admin:
        recent_since = now - timedelta(days=7)
        interns = get_user_model().objects.exclude(
            Q(is_superuser=True) | Q(groups__name='Admin')
            | (Q(groups__name=MENTOR) & ~Q(groups__name=INTERN)),
        )
        awaiting_sign_in = Q(is_active=True, last_login__isnull=True)
        context['account_counts'] = interns.aggregate(
            active=Count('pk', filter=Q(is_active=True)),
            recently_signed_in=Count('pk', filter=Q(last_login__gte=recent_since)),
            awaiting_sign_in=Count('pk', filter=awaiting_sign_in),
        )

        accounts = interns.only('username', 'first_name', 'middle_name', 'last_name', 'suffix', 'date_joined', 'last_login')
        context['accounts_awaiting_sign_in'] = accounts.filter(awaiting_sign_in).order_by('date_joined', 'pk')[:3]
        activity_query = request.GET.get('activity_q', '').strip()[:100]
        activity_sort = request.GET.get('activity_sort', 'newest')
        if activity_sort not in ACTIVITY_SORT_OPTIONS:
            activity_sort = 'newest'
        context.update({
            'activity_query': activity_query,
            'activity_sort': activity_sort,
            'activity_sort_options': [(key, label) for key, (label, _) in ACTIVITY_SORT_OPTIONS.items()],
            'recent_activity': recent_intern_activity(interns, since=recent_since, query=activity_query, sort=activity_sort),
        })
    else:
        context['recent_activity'] = [{'label': 'Portal account created', 'timestamp': user.date_joined}]
        if user.last_login:
            context['recent_activity'].insert(0, {'label': 'Signed in to the portal', 'timestamp': user.last_login})

    return render(request, 'dashboard.html', context)

def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
    except DatabaseError:
        return JsonResponse({'status':'unavailable'}, status=503)
    return JsonResponse({'status':'ok'})
