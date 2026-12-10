from io import BytesIO
import re
from xml.etree import ElementTree as XML
from zipfile import ZIP_DEFLATED, ZipFile

from django.utils import timezone

HEADERS = ('Audit ID', 'Timestamp', 'Actor', 'Role', 'Module', 'Action', 'Activity',
           'Target type', 'Target ID', 'Result')
INVALID_XML = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]')

PACKAGE_FILES = {
    '[Content_Types].xml': '''<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
        <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
        <Default Extension="xml" ContentType="application/xml"/>
        <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
        <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
    </Types>''',
    '_rels/.rels': '''<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
        <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
    </Relationships>''',
    'xl/workbook.xml': '''<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
        xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
        <sheets><sheet name="Audit Trail" sheetId="1" r:id="rId1"/></sheets>
    </workbook>''',
    'xl/_rels/workbook.xml.rels': '''<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
        <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
    </Relationships>''',
}


def event_row(event):
    return (
        event.pk, timezone.localtime(event.created_at).isoformat(timespec='seconds'), event.actor_identifier,
        event.get_actor_role_display(), event.get_module_display(), event.get_action_display(),
        event.description, event.target_type, event.target_id, event.get_outcome_display(),
    )


def render_xlsx(rows):
    worksheet = XML.Element('worksheet', xmlns='http://schemas.openxmlformats.org/spreadsheetml/2006/main')
    data = XML.SubElement(worksheet, 'sheetData')
    for number, values in enumerate(rows, start=1):
        row = XML.SubElement(data, 'row', r=str(number))
        for column, value in enumerate(values):
            cell = XML.SubElement(row, 'c', r=f'{chr(65 + column)}{number}', t='inlineStr')
            text = XML.SubElement(XML.SubElement(cell, 'is'), 't', {'xml:space': 'preserve'})
            text.text = INVALID_XML.sub('', str(value))
    output = BytesIO()
    with ZipFile(output, 'w', ZIP_DEFLATED) as archive:
        for path, content in PACKAGE_FILES.items():
            archive.writestr(path, content)
        archive.writestr('xl/worksheets/sheet1.xml', XML.tostring(worksheet, encoding='utf-8', xml_declaration=True))
    return output.getvalue()
