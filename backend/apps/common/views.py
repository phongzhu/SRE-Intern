from django.contrib.auth.decorators import login_required
from django.db import connection
from django.db.utils import DatabaseError
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from .permissions import is_portal_admin

@login_required
def dashboard(request):
    modules = [
        {'title':'Resources', 'url':'resources:home', 'icon':'resources'},
        {'title':'Observations and Reports', 'url':'reporting:home', 'icon':'reports'},
        {'title':'Sandbox Overview', 'url':'sandbox:home', 'icon':'sandbox'},
        {'title':'Notifications', 'url':'notifications:home', 'icon':'notifications'},
    ]
    if is_portal_admin(request.user):
        modules.extend([
            {'title':'User Management', 'url':'accounts:home', 'icon':'users'},
            {'title':'Audit Trail', 'url':'audit:home', 'icon':'audit'},
        ])
    hour = timezone.localtime().hour
    greeting = 'Good morning' if hour < 12 else 'Good afternoon' if hour < 18 else 'Good evening'
    return render(request, 'dashboard.html', {
        'modules': modules,
        'greeting': greeting,
        'role_label': 'Portal administrator' if is_portal_admin(request.user) else 'Intern account',
    })

def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
    except DatabaseError:
        return JsonResponse({'status':'unavailable'}, status=503)
    return JsonResponse({'status':'ok'})
