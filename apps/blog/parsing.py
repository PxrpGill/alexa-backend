"""Парсинг статей блога с сайта клиники (Tilda).

Статьи на aleksa-dent.ru/blog свёрстаны в Tilda из повторяющихся блоков
(`data-record-type`). Внутри статьи нас интересуют:

* ``33``  — заголовок раздела (``<h2>``; ``<h1>`` — это заголовок самой статьи);
* ``127`` — текстовый блок (``<p>``, списки, вложенные таблицы Quill);
* ``248`` — финальный CTA-блок с призывом записаться;
* ``847`` — карточки «заголовок + описание»;
* ``431`` — таблица, которую Tilda хранит текстом в ``data-part1/2``.

Результат — HTML, пригодный для CKEditor-поля ``BlogPost.content``.
"""

import re

# Тип блока Tilda -> что с ним делаем.
REC_RE = re.compile(
    r'<div id="rec\d+" class="r t-rec[^"]*"[^>]*data-record-type="(\d+)"'
)
_HEADING_RE = re.compile(r'<h([12])\b[^>]*\bfield="title"[^>]*>(.*?)</h\1>', re.S)
_DATA_ATTR_RE = re.compile(r'\s+data-[\w-]+="[^"]*"')
_STYLE_ATTR_RE = re.compile(r'\s+style="[^"]*"')


def _split_records(html):
    """Разбить страницу на блоки Tilda: список ``(record_type, html)``."""
    parts = re.split(r'(?=<div id="rec\d+" class="r t-rec)', html)
    out = []
    for part in parts:
        match = REC_RE.match(part)
        if match:
            out.append((match.group(1), part))
    return out


def _balanced_inner(html, start):
    """Содержимое ``<div>``, начинающегося на позиции ``start`` (без счёта вложенности тега)."""
    i = html.index('<div', start)
    j = html.index('>', i) + 1
    depth = 1
    k = j
    while depth > 0:
        nxt_open = html.find('<div', k)
        nxt_close = html.find('</div>', k)
        if nxt_close == -1:
            return html[j:]
        if nxt_open != -1 and nxt_open < nxt_close:
            depth += 1
            k = nxt_open + 4
        else:
            depth -= 1
            if depth == 0:
                return html[j:nxt_close]
            k = nxt_close + 6
    return html[j:]


def _field_inner(record, field):
    """Внутренний HTML элемента ``<div ... field="field">``."""
    match = re.search(r'<div[^>]*\bfield="%s"[^>]*>' % field, record)
    if not match:
        return None
    return _balanced_inner(record, match.start())


def _clean(text):
    text = re.sub(r'<style.*?</style>', '', text, flags=re.S)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def _normalize_tables(html):
    """Привести таблицы Quill к чистому виду CKEditor.

    Убираем обёртку ``<div class="quill-table__wrapper">``, ``colgroup``, все
    атрибуты тегов внутри ``<table>`` и обёртку ``<p class="quill-table__cell-line">``
    вокруг содержимого ячеек.
    """

    def fix_table(match):
        table = match.group(0)
        table = re.sub(r'<colgroup>.*?</colgroup>', '', table, flags=re.S)
        table = re.sub(r'<(/?)(\w+)[^>]*>', r'<\1\2>', table)
        table = re.sub(r'<p>(.*?)</p>', r'\1', table, flags=re.S)
        return table

    html = re.sub(r'<table\b.*?</table>', fix_table, html, flags=re.S)
    html = re.sub(
        r'<div class="quill-table__wrapper">(.*?)</div>',
        r'\1',
        html,
        flags=re.S,
    )
    return html


def _parse_text_block(inner):
    """Разбить текстовый блок Tilda на абзацы CKEditor."""
    inner = _clean(inner)
    inner = re.sub(r'<br\s*/?>', '<br>', inner)
    chunks = re.split(r'(?:<br>\s*){2,}', inner)
    out = []
    for chunk in chunks:
        chunk = chunk.strip()
        if not chunk:
            continue
        if re.search(r'<(ol|ul|table|div|h[1-6])\b', chunk):
            out.append(chunk)
        else:
            out.append('<p>%s</p>' % chunk)
    return '\n'.join(out)


def _parse_cards(record):
    """Карточки Tilda (t847) -> чередование ``<h2>`` и ``<p>``."""
    out = []
    pattern = (
        r'field="li_title__\d+"[^>]*>(.*?)</div>\s*</div>\s*'
        r'<div[^>]*field="li_descr__\d+"[^>]*>(.*?)</div>'
    )
    for match in re.finditer(pattern, record, re.S):
        title = _clean(re.sub(r'<[^>]+>', '', match.group(1)))
        descr = _clean(re.sub(r'<[^>]+>', '', match.group(2)))
        if title:
            out.append('<h2>%s</h2>' % title)
        if descr:
            out.append('<p>%s</p>' % descr)
    return out


def _parse_tilda_table(record):
    """Таблица t431: ``data-part1`` — шапка, ``data-part2`` — строки.

    Ячейки разделены ``;``, строки — переводом строки.
    """

    def part(number):
        match = re.search(
            r'<div[^>]*class="t431__data-part%d"[^>]*>(.*?)</div>' % number,
            record, re.S,
        )
        return re.sub(r'<[^>]+>', '', match.group(1)) if match else ''

    header = [c.strip() for c in part(1).split(';') if c.strip()]
    rows = [
        [c.strip() for c in line.split(';')]
        for line in part(2).split('\n')
        if line.strip()
    ]

    html = ['<table>']
    if header:
        html.append('<tr>' + ''.join('<th>%s</th>' % c for c in header) + '</tr>')
    for row in rows:
        if any(row):
            html.append('<tr>' + ''.join('<td>%s</td>' % c for c in row) + '</tr>')
    html.append('</table>')
    return '\n'.join(html)


def parse_post_content(html):
    """Вернуть HTML-контент статьи из полной страницы Tilda."""
    records = _split_records(html)

    start = next(
        (i for i, (rtype, _) in enumerate(records) if rtype == '33'), None
    )
    if start is None:
        return ''

    end = len(records)
    for i in range(start, len(records)):
        if records[i][0] == '248':
            end = i + 1
            break

    content = []
    for rtype, record in records[start:end]:
        if rtype == '33':
            match = _HEADING_RE.search(record)
            if not match or match.group(1) == '1':
                continue  # H1 совпадает с заголовком статьи из фида
            text = match.group(2).strip()
            text = re.sub(r'^<strong>(.*)</strong>$', r'\1', text, flags=re.S)
            content.append('<h2>%s</h2>' % text)
        elif rtype in ('127', '248'):
            inner = _field_inner(record, 'text')
            if inner:
                content.append(_parse_text_block(inner))
        elif rtype == '847':
            content.extend(_parse_cards(record))
        elif rtype == '431':
            content.append(_parse_tilda_table(record))

    result = '\n'.join(part for part in content if part.strip())
    result = _normalize_tables(result)
    result = _DATA_ATTR_RE.sub('', result)
    result = _STYLE_ATTR_RE.sub('', result)
    return result.strip()
