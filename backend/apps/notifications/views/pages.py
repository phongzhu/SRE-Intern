from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from apps.common.permissions import is_portal_admin, portal_admin_required
from ..forms import ComposeForm
from ..models import Announcement, EmailDelivery, Notification
from ..selectors.inbox import inbox, published_announcements
from ..services.announcements import save_announcement, set_publication
from ..services.notifications import notify


def notifications_tab(tab):
    return redirect(f"{reverse('notifications:home')}?tab={tab}")


@login_required
def home(request):
    admin = is_portal_admin(request.user)
    tabs = {'inbox', 'announcements', 'sent', 'email'} if admin else {'inbox', 'announcements'}
    tab = request.GET.get('tab', 'inbox')
    if tab not in tabs:
        raise PermissionDenied
    records = inbox(request.user)
    unread = request.GET.get('filter') == 'unread'
    if request.method == 'POST':
        action = request.POST.get('action')
        if tab == 'inbox' and action in ('read', 'read_all'):
            if action == 'read':
                receipt = get_object_or_404(records, pk=request.POST.get('pk'))
                records = records.filter(pk=receipt.pk)
            records.filter(read_at__isnull=True).update(read_at=timezone.now())
            return redirect(f"{reverse('notifications:home')}?filter=unread" if unread else 'notifications:home')
        if admin and tab == 'announcements' and action in ('unpublish', 'archive'):
            with transaction.atomic():
                announcement = get_object_or_404(Announcement.objects.select_for_update(), pk=request.POST.get('pk'))
                if announcement.status != Announcement.Status.ARCHIVED:
                    status = Announcement.Status.DRAFT if action == 'unpublish' else Announcement.Status.ARCHIVED
                    set_publication(announcement, status)
            return notifications_tab('announcements')
        raise PermissionDenied
    context = {
        'tab': tab, 'admin': admin, 'unread': unread,
        'unread_count': records.filter(read_at__isnull=True).count(),
    }
    if tab == 'inbox':
        context['notifications'] = records.filter(read_at__isnull=True) if unread else records
    elif tab == 'announcements':
        context['announcements'] = (
            Announcement.objects.select_related('notification__sender').order_by('-notification__created_at')
            if admin else published_announcements(request.user)
        )
        context['now'] = timezone.now()
    elif tab == 'sent':
        context['sent_messages'] = Notification.objects.filter(kind=Notification.Kind.DIRECT).select_related('sender').prefetch_related('recipients__user')
    elif tab == 'email':
        deliveries = EmailDelivery.objects.select_related('recipient__notification').order_by('-scheduled_at', '-pk')
        selected = request.GET.get('status', '')
        totals = dict(deliveries.order_by().values_list('status').annotate(total=Count('pk')))
        context.update({
            'delivery_totals': [(label, totals.get(value, 0)) for value, label in EmailDelivery.Status.choices],
            'delivery_statuses': EmailDelivery.Status.choices,
            'selected_status': selected,
            'deliveries': deliveries.filter(status=selected) if selected in EmailDelivery.Status.values else deliveries,
        })
    return render(request, 'notifications/home.html', context)


@portal_admin_required
def compose(request, pk=None):
    announcement = None
    initial = {}
    if pk is not None:
        announcement = get_object_or_404(
            Announcement.objects.select_related('notification').exclude(status=Announcement.Status.ARCHIVED),
            pk=pk,
        )
        initial = {
            'kind': Notification.Kind.ANNOUNCEMENT,
            'recipients': announcement.audience.all(),
            'title': announcement.notification.title,
            'message': announcement.notification.message,
            'email': announcement.email, 'pinned': announcement.pinned,
            'expires_at': announcement.expires_at,
        }
    form = ComposeForm(request.POST if request.method == 'POST' else None, initial=initial)
    if announcement:
        form.fields['kind'].disabled = True
    if form.is_valid():
        data = form.cleaned_data
        publish = request.POST.get('intent') == 'publish'
        if data['kind'] == Notification.Kind.ANNOUNCEMENT:
            try:
                save_announcement(data=data, sender=request.user, publish=publish, announcement=announcement)
            except ValidationError as error:
                form.add_error(None, error)
            else:
                return notifications_tab('announcements')
        elif publish:
            notify(
                users=data['recipients'], title=data['title'], message=data['message'],
                source='Sent Messages', sender=request.user, kind=Notification.Kind.DIRECT, email=data['email'],
            )
            return notifications_tab('sent')
        else:
            form.add_error('kind', 'Save draft is available for announcements.')
    return render(request, 'notifications/compose.html', {'form': form, 'announcement': announcement})
