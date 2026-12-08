from html import escape
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile


def _paragraph(text, *, style=None):
    properties = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ''
    return f'<w:p>{properties}<w:r><w:t xml:space="preserve">{escape(str(text))}</w:t></w:r></w:p>'


def _person_name(user):
    return user.get_full_name() or user.username


def _record_lines(report_type, rows, include_feedback):
    lines = []
    for row in rows:
        if report_type == 'observations':
            lines.extend([
                f'{_person_name(row.intern)} | {row.environment.name if row.environment else "No environment linked"} | {row.observed_at:%Y-%m-%d %H:%M} | {row.service} / {row.tool}',
                f'CPU {row.cpu_percent}% | Memory {row.memory_percent}% | {row.get_condition_display()} | {row.get_status_display()}',
                f'Notes: {row.notes or "—"}',
            ])
            if include_feedback:
                lines.append(f'Administrative feedback: {row.feedback or "—"}')
        elif report_type == 'weekly':
            lines.extend([
                f'{_person_name(row.intern)} | {row.week_start:%Y-%m-%d} to {row.week_end:%Y-%m-%d} | Revision {row.revision_number} | {row.get_status_display()}',
                f'Tasks accomplished: {row.tasks_accomplished}',
                f'Technical findings: {row.technical_findings}',
                f'Skills gained: {row.skills_gained}',
                f'Challenges: {row.challenges}',
                f'Next steps: {row.next_steps}',
            ])
            if include_feedback:
                lines.append(f'Administrative feedback: {row.feedback or "—"}')
        else:
            lines.append(f'{_person_name(row)} | {row.email or "No email"} | {"Submitted" if row.has_report else "Not submitted"}')
        lines.append('')
    return lines or ['No records were found for this report.']


def render_docx(context):
    report_type = context['report_type']
    titles = {'weekly': 'Weekly activity reports', 'observations': 'Monitoring observations', 'compliance': 'Submission compliance'}
    paragraphs = [_paragraph('eTap SRE Intern Portal', style='Subtitle'), _paragraph(titles[report_type], style='Title')]
    generated = context['generated_at']
    paragraphs.append(_paragraph(f'Generated {generated:%B %d, %Y %H:%M}'))
    start_date, end_date = context.get('start_date'), context.get('end_date')
    if start_date or end_date:
        paragraphs.append(_paragraph(f'Date range: {start_date or "Any"} to {end_date or "Any"}'))
    if context.get('include_summary'):
        paragraphs.append(_paragraph('Summary', style='Heading1'))
        paragraphs.extend(_paragraph(f'{key.replace("_", " ").title()}: {value}') for key, value in context['summary'].items())
    if context.get('include_charts'):
        paragraphs.append(_paragraph('Charts and visualizations', style='Heading1'))
        if report_type == 'observations':
            for chart in context['charts']:
                paragraphs.append(_paragraph(f'{chart["service"]} · {chart["period_minutes"]} min ({chart["record_count"]} records): average CPU {chart["average_cpu"]:.1f}%, memory {chart["average_memory"]:.1f}%'))
        else:
            paragraphs.extend(_paragraph(f'{key.replace("_", " ").title()}: {value}') for key, value in context['summary'].items())
    if context.get('include_details'):
        paragraphs.append(_paragraph('Records', style='Heading1'))
        paragraphs.extend(_paragraph(line) for line in _record_lines(report_type, context['rows'], context.get('include_feedback')))
    paragraphs.append(_paragraph('This report contains portal records only. It does not include live AWS monitoring data.'))
    document_xml = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
        + ''.join(paragraphs)
        + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="1020" w:bottom="1134" w:left="1020"/></w:sectPr></w:body></w:document>')
    content_types = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
        '</Types>')
    relationships = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        '</Relationships>')
    document_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        '</Relationships>')
    styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:rPr><w:b/><w:sz w:val="36"/></w:rPr></w:style>'
        '<w:style w:type="paragraph" w:styleId="Subtitle"><w:name w:val="Subtitle"/><w:rPr><w:color w:val="526B9F"/></w:rPr></w:style>'
        '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:rPr><w:b/><w:sz w:val="28"/><w:color w:val="293766"/></w:rPr></w:style>'
        '</w:styles>')
    output = BytesIO()
    with ZipFile(output, 'w', ZIP_DEFLATED) as archive:
        archive.writestr('[Content_Types].xml', content_types)
        archive.writestr('_rels/.rels', relationships)
        archive.writestr('word/document.xml', document_xml)
        archive.writestr('word/_rels/document.xml.rels', document_rels)
        archive.writestr('word/styles.xml', styles)
    return output.getvalue()
