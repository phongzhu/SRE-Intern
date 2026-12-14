from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from django.core.exceptions import SuspiciousFileOperation

OFFICE_TYPES = {'.xlsx', '.pptx'}
PREVIEW_ERRORS = (BadZipFile, ElementTree.ParseError, KeyError, OSError, ValueError, RuntimeError, SuspiciousFileOperation)
MAX_XML_BYTES = 2 * 1024 * 1024
MAX_PREVIEW_LINES = 250
MAX_PREVIEW_CHARACTERS = 45000


def read_xml(archive, name):
    with archive.open(name) as file:
        content = file.read(MAX_XML_BYTES + 1)
    if len(content) > MAX_XML_BYTES:
        raise ValueError('Office preview exceeds the preview limit.')
    return ElementTree.fromstring(content)


def paragraphs(root):
    for paragraph in root.iterfind('.//{*}p'):
        value = ''.join(node.text or '' for node in paragraph.iterfind('.//{*}t')).strip()
        if value:
            yield value


def word_paragraph(paragraph):
    def text_content(node):
        for child in node:
            tag = child.tag.rsplit('}', 1)[-1]
            if tag == 't':
                yield child.text or ''
            elif tag == 'tab':
                yield '\t'
            elif tag in {'br', 'cr'}:
                yield '\n'
            elif tag not in {'p', 'drawing', 'pict', 'txbxContent', 'instrText'}:
                yield from text_content(child)
    return ''.join(text_content(paragraph)).strip()


def word_blocks(node):
    for child in node:
        tag = child.tag.rsplit('}', 1)[-1]
        if tag == 'p':
            text = word_paragraph(child)
            if not text:
                continue
            style_node = child.find('./{*}pPr/{*}pStyle')
            style = next(iter(style_node.attrib.values()), '').lower() if style_node is not None else ''
            if style.startswith('toc') and text.rsplit('\t', 1)[-1].isdigit() and '\t' in text:
                yield {'kind': 'toc', 'cells': text.rsplit('\t', 1)}
            elif style.startswith(('heading', 'title')):
                yield {'kind': 'heading', 'cells': [text]}
            else:
                yield {'kind': 'paragraph', 'cells': [text]}
        elif tag == 'tbl':
            rows = []
            for row in child.findall('./{*}tr')[:MAX_PREVIEW_LINES]:
                cells = [
                    '\n'.join(filter(None, map(word_paragraph, cell.findall('./{*}p'))))
                    for cell in row.findall('./{*}tc')[:20]
                ]
                if any(cells):
                    rows.append({
                        'cells': cells,
                        'header': row.find('./{*}trPr/{*}tblHeader') is not None,
                    })
            if rows:
                yield {'kind': 'table', 'rows': rows}
        elif tag in {'document', 'body', 'sdt', 'sdtContent', 'customXml'}:
            yield from word_blocks(child)


def extract_word_preview(document):
    try:
        with document.open('rb') as file, ZipFile(file) as archive:
            root = read_xml(archive, 'word/document.xml')
            blocks = []
            remaining = MAX_PREVIEW_CHARACTERS
            entries_left = MAX_PREVIEW_LINES

            def limit_cells(values):
                nonlocal remaining
                cells = []
                for value in values:
                    cells.append(value[:remaining])
                    remaining -= len(cells[-1])
                return cells

            for block in word_blocks(root):
                if entries_left <= 0 or remaining <= 0:
                    break
                if block['kind'] == 'table':
                    rows = []
                    for row in block['rows'][:entries_left]:
                        if remaining <= 0:
                            break
                        rows.append({**row, 'cells': limit_cells(row['cells'])})
                    blocks.append({'kind': 'table', 'rows': rows})
                    entries_left -= len(rows)
                else:
                    blocks.append({**block, 'cells': limit_cells(block['cells'])})
                    entries_left -= 1
            return blocks
    except PREVIEW_ERRORS:
        return []


def office_lines(archive, extension):
    if extension == '.pptx':
        for index in range(1, 21):
            try:
                slide = read_xml(archive, f'ppt/slides/slide{index}.xml')
            except KeyError:
                break
            yield f'Slide {index}'
            yield from paragraphs(slide)
        return

    try:
        strings = [
            ''.join(node.text or '' for node in item.iterfind('.//{*}t'))
            for item in read_xml(archive, 'xl/sharedStrings.xml').findall('{*}si')
        ]
    except KeyError:
        strings = []
    for index in range(1, 11):
        try:
            sheet = read_xml(archive, f'xl/worksheets/sheet{index}.xml')
        except KeyError:
            break
        yield f'Sheet {index}'
        for row in sheet.iterfind('.//{*}row'):
            cells = []
            for cell in row.findall('{*}c')[:20]:
                value = cell.findtext('{*}v', '')
                if cell.get('t') == 's' and value.isdecimal():
                    position = int(value)
                    value = strings[position] if position < len(strings) else ''
                if cell.get('t') == 'inlineStr':
                    value = ''.join(node.text or '' for node in cell.iterfind('.//{*}t'))
                cells.append(value[:240])
            if any(cells):
                yield ' · '.join(cells)


def extract_office_preview(document, extension):
    try:
        with document.open('rb') as file, ZipFile(file) as archive:
            lines = []
            remaining = MAX_PREVIEW_CHARACTERS
            for line in office_lines(archive, extension):
                if len(lines) >= MAX_PREVIEW_LINES or remaining <= 0:
                    break
                lines.append(line[:remaining])
                remaining -= len(lines[-1])
            return lines
    except PREVIEW_ERRORS:
        return []
