from django.db.models import Case, F, Q, Value, When
from django.db.models.functions import Coalesce, Concat, Lower, NullIf, Trim


ACTIVITY_SORT_OPTIONS = {
    'newest': ('Newest first', ('-timestamp',)),
    'oldest': ('Oldest first', ('timestamp',)),
    'name-asc': ('Intern name A–Z', ('account_sort', '-timestamp')),
    'name-desc': ('Intern name Z–A', ('-account_sort', '-timestamp')),
}


def recent_intern_activity(accounts, *, since, query, sort):
    name_parts = [
        Case(When(**{field: ''}, then=Value('')), default=Concat(Value(' '), field))
        for field in ('middle_name', 'last_name', 'suffix')
    ]
    display_name = Coalesce(NullIf(Trim(Concat('first_name', *name_parts)), Value('')), F('username'))
    event_queries = []
    for field, label in [('date_joined', 'Account created'), ('last_login', 'Signed in')]:
        events = accounts.filter(**{f'{field}__gte': since}).order_by().annotate(
            account=display_name,
            account_sort=Lower(display_name),
            label=Value(label),
            timestamp=F(field),
        )
        for term in query.split():
            events = events.filter(
                Q(account__icontains=term) | Q(username__icontains=term) | Q(label__icontains=term)
            )
        event_queries.append(events.values('pk', 'account', 'account_sort', 'label', 'timestamp'))

    _, ordering = ACTIVITY_SORT_OPTIONS[sort]
    return event_queries[0].union(event_queries[1], all=True).order_by(*ordering, '-pk', 'label')[:20]
