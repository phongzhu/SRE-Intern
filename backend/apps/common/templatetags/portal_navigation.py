from django import template
from django.urls import reverse

register = template.Library()

MODULES = {
    'accounts': 'User management',
    'audit': 'Audit trail',
    'notifications': 'Notifications',
    'reporting': 'Observations & reports',
    'sandbox': 'Sandbox',
    'tasks': 'Task Management',
    'scheduling': 'Intern Schedule',
}

PAGES = {
    'accounts': {'create_user': 'Add account', 'edit_user': 'Edit account'},
    'audit': {'detail': 'Activity details', 'export': 'Export logs'},
    'notifications': {'compose': 'Compose', 'edit_announcement': 'Edit announcement'},
    'reporting': {
        'observation_create': 'Record observation', 'observation_detail': 'Observation details',
        'weekly_create': 'Submit weekly report', 'weekly_detail': 'Weekly report',
        'daily': 'Daily reports', 'daily_detail': 'Daily report details',
        'weekly_history': 'Revision history', 'export_pdf': 'Report exports',
    },
    'resources': {'create': 'Add resource', 'edit': 'Edit resource', 'detail': 'Resource details', 'manage_types': 'Manage types', 'remove_type': 'Remove type'},
    'sandbox': {'environment_detail': 'Environment details'},
    'scheduling': {'cell': 'Schedule details', 'file_request': 'File request', 'configure': 'Create rotation', 'rotation_detail': 'Rotation details', 'edit_rotation': 'Revise rotation', 'delete_rotation': 'Delete rotation', 'create_group': 'Create group', 'edit_group': 'Edit group'},
    'tasks': {'assign': 'Assign task', 'log': 'Log ad hoc task', 'detail': 'Task details', 'edit': 'Edit task'},
}

TABS = {
    'scheduling': {'rotations': 'Manage Rotations', 'team': 'Team Schedule', 'requests': 'Requests', 'history': 'Request history'},
    'notifications': {'announcements': 'Announcements', 'sent': 'Sent messages', 'email': 'Email delivery'},
    'reporting': {'observations': 'Monitoring observations', 'weekly': 'Weekly reports', 'exports': 'Report exports'},
    'sandbox': {'environments': 'Environments', 'assignments': 'Assignments', 'exercises': 'Exercises'},
}

SETTINGS_TABS = {
    'scheduling': {'rotations': 'Manage Rotations', 'requests': 'Requests'},'appearance': 'Appearance', 'character': 'Character', 'security': 'Security', 'workspace': 'Workspace branding'}


@register.simple_tag(takes_context=True)
def portal_breadcrumbs(context):
    match = context['request'].resolver_match
    if not match or not match.namespace:
        return [('Workspace', None)]

    module, page = match.namespace, match.url_name
    workspace = [('Workspace', reverse('dashboard'))]
    if module == 'accounts' and page in {'ui_settings', 'password_change', 'password_change_done'}:
        settings = 'Profile & UI settings'
        if page == 'ui_settings':
            current = SETTINGS_TABS.get(context.get('active_tab'))
        else:
            current = 'Change password' if page == 'password_change' else 'Password changed'
        if current:
            return workspace + [(settings, reverse('accounts:ui_settings')), (current, None)]
        return workspace + [(settings, None)]

    label = MODULES.get(module)
    if module == 'resources':
        label = 'Resource Management' if context.get('is_portal_admin') else 'Resources'
    if not label:
        return [('Workspace', None)]
    current = PAGES.get(module, {}).get(page)
    if page == 'home':
        active_tab = context.get('active_tab') or context.get('tab')
        current = TABS.get(module, {}).get(active_tab)
    if current:
        return workspace + [(label, reverse(f'{module}:home')), (current, None)]
    return workspace + [(label, None)]
