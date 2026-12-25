"""Reads the answers of Patram: the JSON one with a small reader that keeps the log-probability of every value, the Markdown one with plain table code."""
import re


def spans(read):
    """Character position of every token in the text Patram wrote."""
    out, n = [], 0
    for t, p in zip(read['tokens'], read['lp']): out.append((n, n + len(t), p)); n += len(t)
    return ''.join(read['tokens']), out


def weakest(sp, a, b):
    q = [p for x, y, p in sp if x < b and y > a]; return min(q) if q else 0.0


class Json:
    """A small JSON reader that remembers where each value stood, and keeps what was complete when an answer was cut off."""
    def __init__(s, read): s.t, s.sp = spans(read); s.i = 0; s.out = {}; s.rows = {}
    def ws(s):
        while s.i < len(s.t) and s.t[s.i] in ' \n\r\t,:': s.i += 1
    def string(s):
        m = re.compile(r'"((?:[^"\\]|\\.)*)"').match(s.t, s.i)
        if not m: raise ValueError(s.i)
        s.i = m.end(); return re.sub(r'\\(.)', lambda k: {'n': '\n', 't': '\t'}.get(k[1], k[1]), m[1])
    def value(s, at):
        s.ws(); c = s.t[s.i:s.i + 1]
        if c == '{':
            s.i += 1
            while True:
                s.ws()
                if s.t[s.i:s.i + 1] in ('}', ''): s.i += 1; return
                k = re.sub(r'\s*\((?:text|number|true or false)[^)]*\)$', '', s.string()); s.value(f'{at}.{k}' if at else k)
        elif c == '[':
            s.i += 1; n = 0
            while True:
                s.ws()
                if s.t[s.i:s.i + 1] in (']', ''): s.i += 1; s.rows[at] = n; return
                s.value(f'{at}[{n}]'); n += 1; s.rows[at] = n
        elif c == '"': a = s.i; v = s.string(); s.out[at] = (v, weakest(s.sp, a, s.i))
        else:
            m = re.compile(r'[^\s,}\]]+').match(s.t, s.i)
            if not m: raise ValueError(s.i)
            s.i = m.end(); v = {'true': True, 'false': False, 'null': None}.get(m[0], m[0]); s.out[at] = (v, weakest(s.sp, m.start(), m.end()))


def fields_json(read):
    j = Json(read); q = re.search(r'[{\[]', j.t)
    if not q: return {}, {}
    j.i = q.start()
    try: j.value('')
    except (ValueError, IndexError): pass
    return j.out, j.rows


def page(read):
    """Markdown -> ({label: (value, lp)}, [table rows as lists of (value, lp)], plain text)."""
    t, sp = spans(read); kv, tables, cur, n = {}, [], None, 0
    for line in t.split('\n'):
        a = n; n += len(line) + 1
        if line.strip().startswith('|'):
            cells, x = [], a + line.index('|') + 1
            for c in line.strip().strip('|').split('|') if line.strip() != '|' else []: cells.append((clean(c), weakest(sp, x, x + len(c)))); x += len(c) + 1
            if all(re.fullmatch(r':?-*:?', c) for c, _ in cells) and any('-' in c for c, _ in cells) and not any(re.search(r'\w', c) for c, _ in cells):
                if '---' in line or ':-' in line: continue
            if cur is None: cur = []; tables.append(cur)
            cur.append(cells)
            for i in range(0, len(cells) - 1, 2):
                if len(cells) in (2, 4) and re.search(r'[A-Za-z]{3}', cells[i][0]): kv.setdefault(cells[i][0].lower(), cells[i + 1])
        else:
            cur = None
            for m in re.finditer(r'\**([A-Za-z][A-Za-z ()\-]{3,60}?)\**\s*:\s*\**\s*(.*?)\s*\**(?=\s{2,}|\s*\**\b(?:Month|Date)\**\s*:|$)', line): kv.setdefault(clean(m[1]).lower(), (clean(m[2]), weakest(sp, a + m.start(2), a + m.end(2))))
    return kv, tables, t


def clean(c): return re.sub(r'~~[^~]*~~|<del>.*?</del>', '', re.sub(r'</?(?:u|b|i|strong|em|ins|sup|sub)>|\\', '', c)).replace('**', '').replace('__', '').strip().strip('*').strip()


def number(v):
    if isinstance(v, bool) or v is None: return None
    s = re.sub(r'^(?:rs\.?|₹|\$)\s*', '', str(v).strip().lower())
    if s in ('nil', 'none', 'zero'): return 0.0
    s = re.sub(r'(?<=\d)[, ](?=\d)', '', s).replace('−', '-')
    m = re.fullmatch(r'(-?\d+(?:\.\d+)?)\s*(?:%|c|°c|litres?|km|units?|l)?', s); return float(m[1]) if m else None


def norm(v, kind='str'):
    if v in (None, '', '-', '–', 'null'): return None
    if kind == 'num': n = number(v); return n if n is not None else str(v).strip().lower()
    if kind == 'bool': return v if isinstance(v, bool) else {'true': True, 'yes': True, 'false': False, 'no': False}.get(str(v).strip().lower())
    return re.sub(r'[\W_]', '', str(v)).upper()
