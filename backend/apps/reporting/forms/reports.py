from datetime import timedelta
from pathlib import Path

from django import forms
from django.utils import timezone

from apps.resources.models import DOCUMENT_EXTENSIONS

from ..models import Report

SHIFTS = ('8 AM – 5 PM', '9 AM – 6 PM', '10 AM – 7 PM', '2 PM – 11 PM', '10 PM – 7 AM')
CATEGORIES = (
    'Implementation Documentation', 'Troubleshooting Report', 'Monitoring and Analysis Report', 'Security Report',
    'Sandbox Documentation', 'Research Report', 'Project Documentation', 'Other Technical Report',
)
UPLOAD_EXTENSIONS = ('pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx')
ATTACHMENT_EXTENSIONS = tuple(sorted({*DOCUMENT_EXTENSIONS, *UPLOAD_EXTENSIONS}))
MAX_FILES = 10
MAX_UPLOAD_SIZE = 9 * 1024 * 1024


def monday(day):
    return day - timedelta(days=day.weekday())


def text(required=False, max_length=6000):
    return forms.CharField(required=required, max_length=max_length)


def options(values, required=True):
    return forms.ChoiceField(required=required, choices=[(value, value) for value in values])


class ReportForm(forms.Form):
    """Validates one report. Drafts need only valid dates; submissions need every required field."""

    start = forms.DateField()
    end = forms.DateField(required=False)
    problems = text()

    def __init__(self, *args, draft, **kwargs):
        super().__init__(*args, **kwargs)
        self.draft = draft
        if draft:
            for name, field in self.fields.items():
                field.required = name == 'start'

    def clean(self):
        data = super().clean()
        start, end = data.get('start'), data.get('end')
        if start and not end and 'end' not in self.errors:
            self.add_error('end', 'Choose an end date.')
        elif start and end and end < start:
            self.add_error('end', 'Choose an end date on or after the start date.')
        return data

    def content(self):
        """Everything except the dates, ready to store as JSON."""
        values = {key: value for key, value in self.cleaned_data.items() if key not in ('start', 'end')}
        if values.get('hours') is not None:
            hours = float(values['hours'])
            values['hours'] = int(hours) if hours.is_integer() else hours
        return {key: '' if value is None else value for key, value in values.items()}


class DailyForm(ReportForm):
    number = forms.IntegerField(min_value=1, max_value=9999)
    shift = options(SHIFTS)
    hours = forms.DecimalField(min_value=0, max_value=24, max_digits=4, decimal_places=2)
    task = text(max_length=160)
    activities = text(required=True)

    def clean(self):
        self.cleaned_data['end'] = self.cleaned_data.get('start')
        data = super().clean()
        if not self.draft and data.get('start') and data['start'] > timezone.localdate():
            self.add_error('start', 'A daily report cannot be submitted for a future date.')
        return data


class WeeklyForm(ReportForm):
    number = forms.IntegerField(min_value=1, max_value=9999)
    experience = text(required=True)
    activities = text(required=True, max_length=20000)
    pending = text()
    artifacts = text()

    def clean(self):
        data = super().clean()
        start, end = data.get('start'), data.get('end')
        if start and end and end >= start and monday(start) != monday(end):
            self.add_error('end', 'Dates must be within one Monday–Sunday week.')
        return data


class TechnicalForm(ReportForm):
    title = text(required=True, max_length=160)
    category = options(CATEGORIES)
    task = text(max_length=160)
    objective = text(required=True)
    method = text(required=True)
    results = text(required=True)
    conclusion = text(required=True)


class UploadedReportForm(ReportForm):
    """A technical report whose body is an attached document."""

    title = text(required=True, max_length=160)
    category = options(CATEGORIES)
    task = text(max_length=160)
    description = text(required=True)

    def content(self):
        return {**super().content(), 'upload': True}


def form_class(kind, upload):
    if kind == Report.Kind.TECHNICAL:
        return UploadedReportForm if upload else TechnicalForm
    return {Report.Kind.DAILY: DailyForm, Report.Kind.WEEKLY: WeeklyForm}[kind]


def file_error(uploads, kept, *, upload, draft):
    """Return a message when the attachments cannot be accepted."""
    allowed = UPLOAD_EXTENSIONS if upload else ATTACHMENT_EXTENSIONS
    if any(Path(item.name).suffix.lower().lstrip('.') not in allowed for item in uploads):
        return 'This file type is not accepted. Use ' + ', '.join(allowed) + '.'
    if any(not item.size for item in uploads):
        return 'One of the selected files is empty.'
    if any(len(item.name) > 255 for item in uploads):
        return 'Shorten the file name to 255 characters or fewer.'
    if sum(item.size for item in uploads) > MAX_UPLOAD_SIZE:
        return 'Choose files totaling 9 MB or less.'
    total = len(uploads) + len(kept)
    if upload and total > 1:
        return 'Attach one report file.'
    if total > MAX_FILES:
        return f'Attach up to {MAX_FILES} files.'
    if upload and not draft and not total:
        return 'Select a report file before submitting.'
    return ''
