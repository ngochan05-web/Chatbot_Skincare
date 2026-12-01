"""Read citations from the original workbook, verified against the clean rows."""
import re
from urllib.parse import unquote_plus, urlsplit

import openpyxl

from .data import ROOT, search_normalize
from .integrity import require

SHEET = 'Trang_ti\u0301nh1'
SOURCE_HEADER = 'Nguồn tài liệu (Source)'
URL = re.compile(r'https?://[^\s<>"\u201c\u201d]+', re.I)


def valid_url(value):
    if not isinstance(value, str) or re.search(r'[\s\x00-\x1f\x7f\\<>"\x27]', value):
        return False
    try:
        parts = urlsplit(value)
        port = parts.port
        return (parts.scheme.lower() in ('http', 'https') and bool(parts.hostname)
                and '.' in parts.hostname and parts.username is None
                and (port is None or 0 < port <= 65535))
    except ValueError:
        return False


def scope_url(value):
    """Ignore Google tracking for scope lookup while retaining the displayed URL."""
    parts = urlsplit(value)
    query = '&'.join(field for field in parts.query.split('&')
                     if unquote_plus(field.split('=', 1)[0]) != 'srsltid')
    return parts._replace(query=query).geturl()


def display_urls(sources):
    """Return distinct valid display links without overwriting saved provenance."""
    urls = {}
    for source in sources or ():
        if not isinstance(source, dict):
            continue
        for url in source.get('urls') or ():
            if valid_url(url):
                urls.setdefault(scope_url(url), url)
    return list(urls.values())


def load(rows, lexical_rows, *, apply_scopes=True):
    from .reference_updates import payload
    scopes = payload().get('citation_scopes', {}) if apply_scopes else {}
    book = openpyxl.load_workbook(ROOT / 'DATA_Q&A.xlsx', data_only=True)
    try:
        sheet = book[SHEET]
        headers = [cell.value for cell in sheet[3]]
        columns = {}
        for name in (SOURCE_HEADER, 'Câu hỏi mẫu của Người dùng (User Question)',
                     'Câu trả lời của Chatbot (Bot Answer)'):
            require(headers.count(name) == 1, ('Missing or ambiguous Excel header', name))
            columns[name] = headers.index(name) + 1
        question_column, answer_column = list(columns.values())[1:]
        sources = {}
        for row in rows:
            sid = row['id']
            original = lexical_rows[sid]
            number = original['row']
            require(sheet.cell(number, question_column).value == original['original_question']
                    and sheet.cell(number, answer_column).value == original['original_answer'],
                    ('Original/source workbook mismatch', sid))
            cell = sheet.cell(number, columns[SOURCE_HEADER])
            candidates = URL.findall(str(cell.value or ''))
            if cell.hyperlink and cell.hyperlink.target:
                candidates.append(cell.hyperlink.target)
            urls = list(dict.fromkeys(url for url in candidates if valid_url(url)))
            invalid = list(dict.fromkeys(url for url in candidates if not valid_url(url)))
            question = ' ' + search_normalize(row['question']) + ' '
            excluded = []
            for url in urls:
                scope = scopes.get(url) or scopes.get(scope_url(url))
                if scope and not any(' ' + search_normalize(term) + ' ' in question
                                     for term in scope['question_terms']):
                    excluded.append(url)
            urls = [url for url in urls if url not in excluded]
            issue = 'topic_mismatch' if excluded else 'invalid_url' if invalid else None if urls else 'missing_url'
            sources[sid] = dict(source_id=sid, urls=urls, issue=issue,
                                cell=cell.coordinate, invalid_urls=invalid)
            if excluded:
                sources[sid]['excluded_urls'] = excluded
        return sources
    finally:
        book.close()
