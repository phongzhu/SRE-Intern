from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from ..models import Notification

@login_required
def home(request):
    if request.method == 'POST':
        notification = get_object_or_404(Notification, pk=request.POST.get('pk'), recipient=request.user)
        notification.read_at = timezone.now()
        notification.save(update_fields=('read_at',))
        return redirect('notifications:home')
    return render(request, 'notifications/home.html', {
        'notifications': Notification.objects.filter(recipient=request.user),
        'unread_count': Notification.objects.filter(recipient=request.user, read_at__isnull=True).count(),
    })
