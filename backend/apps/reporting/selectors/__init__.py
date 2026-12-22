from ..models import Observation


def observation_queryset(*, administrator, user=None):
    queryset = Observation.objects.select_related('intern', 'reviewed_by', 'environment')
    return queryset if administrator else queryset.filter(intern=user)
