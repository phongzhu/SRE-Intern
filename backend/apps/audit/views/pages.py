from apps.common.permissions import portal_admin_required
from django.shortcuts import render

@portal_admin_required
def home(request):
    return render(request, 'audit/home.html')
