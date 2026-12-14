from collections import defaultdict
from dataclasses import dataclass

from .models import Availability, AvailabilityRequest, RotationAssignment, ScheduleOverride

UNCONFIGURED = 'unconfigured'
ABSENCE = AvailabilityRequest.Kind.ABSENCE
WORKING = {Availability.FULL, Availability.MORNING, Availability.AFTERNOON}
LABELS = {**dict(Availability.choices), UNCONFIGURED: 'Unconfigured', ABSENCE: 'Approved absence'}
CODES = {
    Availability.FULL: 'DAY', Availability.MORNING: 'AM', Availability.AFTERNOON: 'PM',
    ABSENCE: 'ABS', Availability.OFF: 'OFF', Availability.HOLIDAY: 'HOL', UNCONFIGURED: '—',
}


@dataclass
class ScheduleCell:
    date: object
    availability: str = UNCONFIGURED
    original: str = UNCONFIGURED
    group: str = ''
    hours: str = ''
    adjusted: bool = False
    approved: bool = False

    @property
    def label(self):
        return LABELS[self.availability]

    @property
    def code(self):
        return CODES[self.availability]

    @property
    def original_label(self):
        return LABELS[self.original]

    @property
    def is_working(self):
        return self.availability in WORKING


def day_hours(pattern, availability):
    if not pattern or availability not in WORKING or not (pattern.starts_at and pattern.ends_at):
        return ''
    start, end = pattern.starts_at, pattern.ends_at
    if pattern.availability == Availability.FULL and availability in {Availability.MORNING, Availability.AFTERNOON}:
        if not pattern.split_at:
            return ''
        if availability == Availability.MORNING:
            end = pattern.split_at
        else:
            start = pattern.split_at
    elif pattern.availability != availability:
        return ''
    return f'{start:%H:%M}–{end:%H:%M}'


def schedule_rows(interns, dates):
    interns = list(interns)
    dates = list(dates)
    assignments = defaultdict(list)
    patterns, holidays = {}, {}
    for item in RotationAssignment.objects.filter(
        intern__in=interns, effective_on__lte=dates[-1],
    ).select_related('rotation', 'group').prefetch_related('rotation__days', 'rotation__holidays').order_by('-effective_on'):
        assignments[item.intern_id].append(item)
        if item.rotation_id not in patterns:
            patterns[item.rotation_id] = {(day.week, day.weekday): day for day in item.rotation.days.all()}
            holidays[item.rotation_id] = {holiday.date for holiday in item.rotation.holidays.all()}
    overrides = {(item.intern_id, item.date): item.availability for item in ScheduleOverride.objects.filter(
        intern__in=interns, date__range=(dates[0], dates[-1]),
    )}
    approved = {(item.intern_id, item.date): item.kind for item in AvailabilityRequest.objects.filter(
        intern__in=interns, date__range=(dates[0], dates[-1]), status=AvailabilityRequest.Status.APPROVED,
    )}
    rows = []
    for intern in interns:
        cells = []
        for date in dates:
            key = (intern.pk, date)
            cell = ScheduleCell(date)
            pattern = None
            assignment = next((item for item in assignments[intern.pk] if item.effective_on <= date), None)
            if assignment:
                rotation = assignment.rotation
                if (date >= rotation.starts_on and (rotation.ends_on is None or date <= rotation.ends_on)
                        and (rotation.archived_on is None or date < rotation.archived_on)):
                    cell.group = assignment.group.name if assignment.group else ''
                    week = (date - rotation.starts_on).days // 7 % rotation.weeks + 1
                    pattern = patterns[rotation.pk].get((week, date.weekday()))
                    if date in holidays[rotation.pk]:
                        cell.original = Availability.HOLIDAY
                    elif pattern:
                        cell.original = pattern.availability
            cell.adjusted = key in overrides
            cell.approved = key in approved
            cell.availability = approved.get(key, overrides.get(key, cell.original))
            cell.hours = day_hours(pattern, cell.availability)
            cells.append(cell)
        rows.append((intern, cells))
    return rows


def weekly_calendar(interns, dates):
    return [(intern, [cell.label for cell in cells]) for intern, cells in schedule_rows(interns, dates)]
