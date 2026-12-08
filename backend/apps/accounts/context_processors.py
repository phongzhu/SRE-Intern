from apps.accounts.selectors.workspace import get_workspace_branding


def workspace_branding(request):
    return {'workspace_branding': get_workspace_branding()}
