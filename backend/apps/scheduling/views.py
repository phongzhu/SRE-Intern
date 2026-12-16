import calendar
import hashlib
import json
from datetime import date, timedelta

from django.forms import formset_factory

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from apps.accounts.models import User
from apps.accounts.roles import ADMIN, INTERN, MENTOR
from apps.audit.models import AuditEvent
from apps.audit.services import record_event
from apps.common.permissions import is_portal_admin, portal_admin_required
from apps.notifications.services.notifications import notify

from .forms import DateAdjustmentForm, DecisionForm, PatternForm, RequestForm, RotationConfigurationForm, ScheduleGroupForm
from .models import Availability, AvailabilityRequest, Rotation, RotationAssignment, RotationDay, RotationHoliday, ScheduleGroup, ScheduleOverride
from .selectors import ABSENCE, UNCONFIGURED, schedule_rows


def active_interns():
    return User.objects.filter(groups__name=INTERN, is_active=True, is_superuser=False).exclude(groups__name=ADMIN)


def schedule_access(user):
    interns = active_interns()
    if is_portal_admin(user):
        return 'admin', interns
    roles = set(user.groups.values_list('name', flat=True))
    if MENTOR in roles:
        return 'mentor', interns.filter(mentor=user)
    if INTERN in roles:
        return 'intern', interns.filter(pk=user.pk)
    raise PermissionDenied


def rotation_url():
    return f"{reverse('scheduling:home')}?tab=requests"


def audit(user, action, description, record, **changes):
    record_event(actor=user, module=AuditEvent.Module.SCHEDULING, action=action,
                 description=description, target=record, **changes)


def handle_request(request, role, interns, action, form):
    if action == 'request' and role == 'intern':
        if not form.is_valid():
            return False
        try:
            with transaction.atomic():
                record = form.save(commit=False)
                record.intern = request.user
                record.save()
        except IntegrityError:
            form.add_error('date', 'You already have a pending or approved request for this date.')
            return False
        audit(request.user, AuditEvent.Action.CREATE, 'Filed schedule request', record,
              new={'kind': record.kind, 'date': record.date.isoformat()})
        return True

    if action not in {'decide', 'cancel'} or (action == 'cancel') != (role == 'intern'):
        raise PermissionDenied
    record = get_object_or_404(
        AvailabilityRequest.objects.select_for_update(), pk=request.POST.get('pk'), intern__in=interns,
    )
    if record.status != AvailabilityRequest.Status.PENDING:
        messages.info(request, 'This request has already been resolved.')
        return True
    if action == 'cancel':
        record.status = AvailabilityRequest.Status.CANCELLED
        record.reviewed_by = request.user
        record.reviewed_at = timezone.now()
        record.save(update_fields=('status', 'reviewed_by', 'reviewed_at'))
    else:
        decision = DecisionForm(request.POST)
        if not decision.is_valid():
            messages.error(request, 'Select a decision and keep remarks within 1,000 characters.')
            return True
        if decision.cleaned_data['status'] == AvailabilityRequest.Status.APPROVED:
            locked_intern = User.objects.select_for_update().get(pk=record.intern_id)
            cell = schedule_rows([locked_intern], [record.date])[0][1][0]
            eligible = (
                cell.is_working if record.kind == AvailabilityRequest.Kind.ABSENCE
                else cell.availability == Availability.FULL
            )
            if not eligible:
                messages.error(request, 'The request conflicts with the current schedule. Adjust the scheduled day or reject the request.')
                return True
        record.status = decision.cleaned_data['status']
        record.remarks = decision.cleaned_data['remarks']
        record.reviewed_by = request.user
        record.reviewed_at = timezone.now()
        record.save(update_fields=('status', 'remarks', 'reviewed_by', 'reviewed_at'))
        notify(users=[record.intern], title=f'Schedule request {record.get_status_display().lower()}',
               message=f'Your request for {record.date:%b %d, %Y} was {record.get_status_display().lower()}.',
               source='Schedule', target_url=rotation_url())
    audit(request.user, AuditEvent.Action.UPDATE, 'Resolved schedule request', record,
          previous={'status': AvailabilityRequest.Status.PENDING}, new={'status': record.status})
    return True



def selected_date(value, fallback):
    try:
        selected = date.fromisoformat(value or '')
        if 2 <= selected.year <= 9998:
            return selected
    except ValueError:
        pass
    return fallback


@login_required
@require_http_methods(['GET', 'POST'])
def home(request):
    role, allowed = schedule_access(request.user)
    tab = request.GET.get('tab')
    if tab == 'team' and role == 'intern' and request.method == 'GET':
        allowed = active_interns().exclude(pk=request.user.pk)
    elif tab not in {'rotations', 'requests', 'history'}:
        tab = 'schedule'
    if tab == 'rotations' and role != 'admin':
        raise PermissionDenied
    if request.method == 'POST' and tab != 'requests':
        raise PermissionDenied

    interns = allowed.order_by('last_name', 'first_name', 'username')
    today = timezone.localdate()
    context = {'role': role, 'active_tab': tab, 'today': today}
    if tab in {'schedule', 'team'}:
        selected = selected_date(request.GET.get('date'), None)
        if selected:
            month = selected.replace(day=1)
        else:
            month = selected_date(f"{request.GET.get('month', '')}-01", today.replace(day=1))
            focus = selected_date(request.GET.get('focus'), today)
            selected = focus if focus.replace(day=1) == month else month
        personal = request.GET.get('intern')
        if role == 'intern' and tab != 'team':
            personal = str(request.user.pk)
        if personal is not None:
            if not (personal.isascii() and personal.isdecimal() and len(personal) < 19):
                raise PermissionDenied
            person = get_object_or_404(allowed, pk=personal)
            interns = interns.filter(pk=person.pk)
        else:
            person = None

        length = calendar.monthrange(month.year, month.month)[1]
        start = month if person else selected - timedelta(days=selected.weekday())
        dates = [start + timedelta(days=offset) for offset in range(length if person else 7)]
        search = request.GET.get('q', '').strip()[:100]
        if search:
            interns = interns.filter(Q(first_name__icontains=search) | Q(last_name__icontains=search) | Q(username__icontains=search))
        group_id = request.GET.get('group', '')
        filter_groups = ScheduleGroup.objects.filter(rotationassignment__intern__in=allowed).distinct()
        rows = schedule_rows(interns, dates)
        if group_id.isascii() and group_id.isdecimal() and len(group_id) < 19:
            group = filter_groups.filter(pk=group_id).first()
            rows = [(intern, cells) for intern, cells in rows if group and any(cell.group == group.name for cell in cells)]
        sections = (
            (Availability.FULL, 'Full-Day Schedule'),
            (Availability.MORNING, 'Morning Half-Day'),
            (Availability.AFTERNOON, 'Afternoon Half-Day'),
            (ABSENCE, 'Approved Absence'),
            (Availability.OFF, 'Rest Day'),
            (Availability.HOLIDAY, 'Holiday'),
            (UNCONFIGURED, 'Unconfigured Schedule'),
        )
        day_rows = [(intern, cells[(selected - start).days]) for intern, cells in rows]
        groups = [(title, [(intern, cell) for intern, cell in day_rows if cell.availability == value])
                  for value, title in sections]
        counts = [len(items) for _, items in groups]
        context.update({
            'selected': selected,
            'sections': groups,
            'totals': zip(('Interns', 'Full day', 'Half day', 'Approved absence', 'Rest day'),
                          (len(day_rows), counts[0], counts[1] + counts[2], counts[3], counts[4])),
        })
        rows = [(intern, cells, ' / '.join(dict.fromkeys(cell.group for cell in cells if cell.group)))
                for intern, cells in rows]
        context.update({'month': month, 'dates': dates, 'rows': rows, 'groups': filter_groups, 'query': search,
                        'person': person, 'week_start': start, 'week_end': dates[-1],
                        'previous_week': selected - timedelta(days=7), 'next_week': selected + timedelta(days=7),
                        'previous': month - timedelta(days=1), 'next': month + timedelta(days=length)})
        if person and rows:
            cells = [None] * month.weekday() + rows[0][1]
            cells += [None] * (-len(cells) % 7)
            context['month_weeks'] = [cells[i:i + 7] for i in range(0, len(cells), 7)]
            context['weekdays'] = list(calendar.day_abbr)
    elif tab == 'rotations':
        rotations = Rotation.objects.prefetch_related('days', 'rotationassignment_set__intern', 'rotationassignment_set__group').order_by('-starts_on', 'name')
        context['rotations'] = Paginator(rotations, 20).get_page(request.GET.get('page'))
        context['groups'] = ScheduleGroup.objects.all()
    else:
        action = request.POST.get('action')
        if request.method == 'POST':
            with transaction.atomic():
                if handle_request(request, role, allowed, action, RequestForm()):
                    return redirect(rotation_url())
            raise PermissionDenied
        requests = AvailabilityRequest.objects.select_related('intern', 'reviewed_by')
        if role == 'mentor':
            requests = requests.filter(intern__mentor=request.user)
        elif role == 'intern':
            requests = requests.filter(intern=request.user)
        requested_date = selected_date(request.GET.get('date'), None)
        if requested_date:
            requests = requests.filter(date=requested_date)
        intern_id = request.GET.get('intern', '')
        if role != 'intern' and intern_id.isascii() and intern_id.isdecimal() and len(intern_id) < 19:
            requests = requests.filter(intern_id=intern_id)
        context['interns'] = interns
        if tab == 'history':
            resolved = requests.exclude(status=AvailabilityRequest.Status.PENDING).order_by('-reviewed_at', '-pk')
            context['history'] = Paginator(resolved, 20).get_page(request.GET.get('page'))
        else:
            context['pending'] = requests.filter(status=AvailabilityRequest.Status.PENDING, intern__in=allowed)
            context['decision_form'] = DecisionForm()
    return render(request, 'scheduling/home.html', context)


@login_required
@require_http_methods(['GET', 'POST'])
def file_request(request):
    role, allowed = schedule_access(request.user)
    if role != 'intern':
        raise PermissionDenied
    initial = selected_date(request.GET.get('date'), timezone.localdate())
    form = RequestForm(request.POST if request.method == 'POST' else None, initial={'date': initial})
    if request.method == 'POST':
        with transaction.atomic():
            if handle_request(request, role, allowed, 'request', form):
                return redirect(rotation_url())
    return render(request, 'scheduling/request_form.html', {'form': form})


@login_required
@require_http_methods(['GET', 'POST'])
def cell_detail(request, intern_id, day):
    role, interns = schedule_access(request.user)
    intern = get_object_or_404(interns, pk=intern_id)
    selected = selected_date(day, None)
    if selected is None:
        raise PermissionDenied
    can_adjust = role == 'admin' or (
        role == 'mentor' and request.user.has_perm('scheduling.change_scheduleoverride')
    )
    if request.method == 'POST' and not can_adjust:
        raise PermissionDenied
    current = schedule_rows([intern], [selected])[0][1][0]
    form = None
    if can_adjust and (request.method == 'POST' or selected >= timezone.localdate()):
        old = ScheduleOverride.objects.filter(intern=intern, date=selected).first()
        form = DateAdjustmentForm(
            request.POST if request.method == 'POST' else None, instance=old,
            initial={'availability': current.availability if current.availability in Availability.values else Availability.OFF},
        )
        if request.method == 'POST' and form.is_valid():
            with transaction.atomic():
                locked = User.objects.select_for_update().get(pk=intern.pk)
                fresh = schedule_rows([locked], [selected])[0][1][0]
                if fresh.approved:
                    form.add_error(None, 'An approved request already governs this date.')
                elif selected < timezone.localdate():
                    form.add_error(None, 'Past dates cannot be changed here.')
                else:
                    adjustment, _ = ScheduleOverride.objects.update_or_create(
                        intern=locked, date=selected,
                        defaults={**form.cleaned_data, 'modified_by': request.user, 'modified_at': timezone.now()},
                    )
                    audit(request.user, AuditEvent.Action.UPDATE, 'Adjusted intern schedule', adjustment,
                          previous={'availability': fresh.availability},
                          new={'date': selected.isoformat(), 'availability': adjustment.availability, 'reason': adjustment.reason})
                    notify(users=[intern], title='Schedule adjustment', message=f'Your schedule changed for {selected:%b %d}.',
                           source='Schedule', target_url=reverse('scheduling:cell', args=[intern.pk, selected.isoformat()]))
                    return redirect('scheduling:cell', intern_id=intern.pk, day=selected.isoformat())
    return render(request, 'scheduling/cell.html', {'intern': intern, 'cell': current, 'role': role, 'form': form, 'today': timezone.localdate()})


PatternSet = formset_factory(PatternForm, extra=0, max_num=84, validate_max=True, absolute_max=84, can_delete=True)


def assignment_end(assignment):
    rotation = assignment.rotation
    dates = [day for day in (rotation.ends_on, rotation.archived_on - timedelta(days=1) if rotation.archived_on else None) if day]
    return min(dates) if dates else date.max


def assign_rotation(interns, rotation, start, end, group, previous):
    locked_ids = list(User.objects.select_for_update().filter(pk__in=[intern.pk for intern in interns]).order_by('pk').values_list('pk', flat=True))
    new_assignments = []
    replacements = []
    for intern_id in locked_ids:
        assignments = RotationAssignment.objects.filter(intern_id=intern_id).select_related('rotation').order_by('-effective_on')
        upcoming = assignments.filter(effective_on__range=(start, end or date.max))
        existing = None
        if previous:
            existing = upcoming.filter(effective_on=start, rotation=previous).first()
            if existing:
                upcoming = upcoming.exclude(pk=existing.pk)
        conflict = upcoming.last()
        if conflict:
            intern = next(person for person in interns if person.pk == intern_id)
            raise ValidationError(
                '%(name)s already has an assignment starting on %(date)s. Change the dates or remove this intern.',
                params={'name': intern.get_full_name() or intern.username, 'date': conflict.effective_on.strftime('%b %d, %Y')},
            )
        assigned_group = group if group and intern_id in group.member_ids else None
        if existing:
            # The earlier assignment was already superseded on this date.
            existing.rotation = rotation
            existing.group = assigned_group
            replacements.append(existing)
            continue
        current = assignments.filter(effective_on__lt=start).first()
        if current and assignment_end(current) >= start and (previous is None or current.rotation_id != previous.pk):
            raise ValidationError('An intern already has a rotation covering this date. Edit that rotation to schedule a new version.')
        new_assignments.append(RotationAssignment(
            intern_id=intern_id, rotation=rotation, effective_on=start, group=assigned_group,
        ))
    RotationAssignment.objects.bulk_update(replacements, ['rotation', 'group'])
    RotationAssignment.objects.bulk_create(new_assignments)


@portal_admin_required
@require_http_methods(['GET', 'POST'])
def configure(request, pk=None):
    _, interns = schedule_access(request.user)
    previous = get_object_or_404(Rotation, pk=pk) if pk else None
    initial = None
    pattern_initial = []
    if previous:
        today = timezone.localdate()
        next_monday = today + timedelta(days=7 - today.weekday())
        initial = {'name': previous.name, 'weeks': previous.weeks, 'starts_on': max(next_monday, previous.starts_on),
                   'interns': previous.rotationassignment_set.filter(intern__in=interns).values_list('intern_id', flat=True).distinct()}
        start = initial['starts_on']
        if previous.ends_on and previous.ends_on >= start:
            initial['ends_on'] = previous.ends_on
        initial['exclusions'] = ','.join(
            day.isoformat() for day in previous.holidays.filter(date__gte=start).order_by('date').values_list('date', flat=True)
            if not previous.ends_on or day <= previous.ends_on
        )
        pattern_initial = list(previous.days.order_by('week', 'weekday').values('week', 'weekday', 'availability', 'starts_at', 'split_at', 'ends_at'))
        if previous.weeks == 1 and previous.ends_on == previous.starts_on + timedelta(days=6):
            initial['repetition'] = 'once'
    saved = {(row['week'], row['weekday']): row for row in pattern_initial}
    pattern_initial = []
    for week in range(1, (previous.weeks if previous else 1) + 1):
        for day in range(7):
            row = saved.get((week, day), {'week': week, 'weekday': day})
            if not previous:
                if day < 5:
                    row.update(availability=Availability.MORNING, starts_at='06:00', ends_at='14:00')
                else:
                    row.update(availability=Availability.OFF)
            pattern_initial.append(row)
    data = request.POST if request.method == 'POST' else None
    form = RotationConfigurationForm(data, interns=interns, initial=initial)
    patterns = PatternSet(data, prefix='days', initial=pattern_initial)
    preview = []
    confirmation = ''
    if data is not None and form.is_valid() and patterns.is_valid():
        selected = {}
        for row in patterns.cleaned_data:
            if not row.get('availability') or row.get('DELETE'):
                continue
            key = row['week'], row['weekday']
            if key in selected:
                form.add_error(None, 'Configure each weekday only once per cycle week.')
                break
            if row['week'] > form.cleaned_data['weeks']:
                form.add_error(None, 'A pattern row falls outside the rotation cycle.')
                break
            selected[key] = {key: value for key, value in row.items() if key != 'DELETE'}
        if not selected:
            form.add_error(None, 'Add at least one schedule day.')
        if previous and form.cleaned_data['starts_on'] <= timezone.localdate():
            form.add_error('starts_on', 'Start the revised rotation after today to preserve earlier schedules.')
        if not form.errors:
            preview = sorted(selected.values(), key=lambda row: (row['week'], row['weekday']))
            # Sign the schedule being saved, independent of browser formatting and field order.
            values = form.cleaned_data
            group = values['group']
            users = {user.pk: user for user in values['interns']}
            if group:
                members = list(interns.filter(schedule_groups=group))
                group.member_ids = {user.pk for user in members}
                users.update({user.pk: user for user in members})
            payload = [
                pk, values['name'], values['starts_on'], values['ends_on'], values['weeks'],
                values['exclusions'], preview, group.pk if group else None,
                sorted(group.member_ids) if group else [], sorted(users),
            ]
            fingerprint = hashlib.sha256(json.dumps(payload, default=str, sort_keys=True).encode()).hexdigest()
            confirmation = signing.dumps(fingerprint, salt='schedule.rotation')
            if data.get('intent') == 'save':
                try:
                    reviewed = signing.loads(data.get('confirmation', ''), salt='schedule.rotation', max_age=3600)
                except signing.BadSignature:
                    reviewed = None
                if reviewed != fingerprint:
                    form.add_error(None, 'The schedule changed or the preview expired. Preview it again before saving.')
            if data.get('intent') == 'save' and not form.errors:
                try:
                    with transaction.atomic():
                        rotation = form.save(commit=False)
                        rotation.previous_version = previous
                        rotation.save()
                        RotationDay.objects.bulk_create([RotationDay(rotation=rotation, **row) for row in preview])
                        RotationHoliday.objects.bulk_create([RotationHoliday(rotation=rotation, date=day) for day in form.cleaned_data['exclusions']])
                        assign_rotation(list(users.values()), rotation, rotation.starts_on, rotation.ends_on, group, previous)
                        audit(request.user, AuditEvent.Action.CREATE, 'Configured rotation', rotation,
                              new={'effective_on': rotation.starts_on.isoformat(), 'assignments': len(users)})
                        notify(users=list(users.values()), title='Rotation assigned', message='Check your Intern Schedule for the updated rotation.',
                               source='Schedule', target_url=reverse('scheduling:home'))
                except (ValidationError, IntegrityError) as error:
                    form.add_error(None, error if isinstance(error, ValidationError) else 'A conflicting assignment was saved. Review the selected dates.')
                else:
                    messages.success(request, 'Rotation saved.')
                    return redirect('scheduling:rotation_detail', pk=rotation.pk)
    return render(request, 'scheduling/configure.html', {
        'form': form, 'patterns': patterns, 'confirmation': confirmation, 'previous': previous,
        'weekdays': dict(RotationDay._meta.get_field('weekday').choices),
        'preview_rows': cycle_preview(form.cleaned_data, preview) if preview and not form.errors else [],
        'holidays': getattr(form, 'cleaned_data', {}).get('exclusions', []),
        'assigned_count': len(users) if preview else 0,
    })


def cycle_preview(values, pattern):
    holidays = set(values['exclusions'])
    rows = []
    for row in pattern:
        day = values['starts_on'] + timedelta(weeks=row['week'] - 1, days=row['weekday'])
        if values['ends_on'] and day > values['ends_on']:
            break
        shift = Availability.HOLIDAY if day in holidays else Availability(row['availability'])
        rows.append((row, day, shift))
    return rows


@portal_admin_required
@require_safe
def rotation_detail(request, pk):
    rotation = get_object_or_404(Rotation, pk=pk)
    return render(request, 'scheduling/rotation_detail.html', {
        'rotation': rotation,
        'holidays': rotation.holidays.order_by('date').values_list('date', flat=True),
        'assignments': rotation.rotationassignment_set.select_related('intern', 'group').order_by('intern__first_name', 'intern_id'),
    })


@portal_admin_required
@require_POST
@transaction.atomic
def delete_rotation(request, pk):
    rotation = get_object_or_404(Rotation.objects.select_for_update(), pk=pk)
    assignments = rotation.rotationassignment_set.all()
    if request.POST.get('confirm') == str(pk):
        audit(request.user, AuditEvent.Action.DELETE, 'Deleted rotation', rotation,
              previous={'name': rotation.name, 'starts_on': rotation.starts_on.isoformat(),
                        'assignments': assignments.count()})
        # Keep subsequent versions linked to the nearest surviving predecessor.
        Rotation.objects.filter(previous_version=rotation).update(previous_version=rotation.previous_version_id)
        assignments.delete()
        rotation.delete()
        messages.success(request, 'Rotation deleted.')
    return redirect(f"{reverse('scheduling:home')}?tab=rotations")


@portal_admin_required
@require_POST
@transaction.atomic
def stop_repetition(request, pk):
    rotation = get_object_or_404(Rotation.objects.select_for_update(), pk=pk)
    last_day = rotation.repetition_stop_date
    if not last_day or request.POST.get('last_day') != last_day.isoformat():
        messages.info(request, 'The schedule has changed. Review the current end date.')
    else:
        rotation.ends_on = last_day
        rotation.save(update_fields=('ends_on',))
        audit(request.user, AuditEvent.Action.UPDATE, 'Removed schedule repetition', rotation,
              new={'ends_on': last_day.isoformat()})
        notify(users=User.objects.filter(schedule_rotations__rotation=rotation, is_active=True).distinct(),
               title='Schedule repetition removed', message=f'{rotation.name} ends on {last_day:%b %d, %Y}.',
               source='Schedule', target_url=reverse('scheduling:home'))
        messages.success(request, f'Schedule repetition removed. Last day is {last_day:%b %d, %Y}.')
    return redirect('scheduling:rotation_detail', pk=pk)


@portal_admin_required
@require_POST
@transaction.atomic
def archive_rotation(request, pk):
    rotation = get_object_or_404(Rotation.objects.select_for_update(), pk=pk)
    if rotation.archived_on is None:
        rotation.archived_on = timezone.localdate() + timedelta(days=1)
        rotation.save(update_fields=('archived_on',))
        audit(request.user, AuditEvent.Action.ARCHIVE, 'Archived rotation', rotation,
              new={'archived_on': rotation.archived_on.isoformat()})
        notify(users=User.objects.filter(schedule_rotations__rotation=rotation, is_active=True).distinct(),
               title='Rotation archived', message='Check your Intern Schedule for the updated availability.',
               source='Schedule', target_url=reverse('scheduling:home'))
    return redirect('scheduling:rotation_detail', pk=pk)


@portal_admin_required
@require_http_methods(['GET', 'POST'])
def group_form(request, pk=None):
    _, interns = schedule_access(request.user)
    group = get_object_or_404(ScheduleGroup, pk=pk) if pk else None
    form = ScheduleGroupForm(request.POST if request.method == 'POST' else None, instance=group, interns=interns)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            group = form.save()
            audit(request.user, AuditEvent.Action.UPDATE, 'Saved schedule group', group)
        return redirect(f"{reverse('scheduling:home')}?tab=rotations")
    return render(request, 'scheduling/group_form.html', {'form': form, 'group': group})
