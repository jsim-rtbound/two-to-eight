"""Pairs the readings of a page value by value, and compares them with what is printed (truth/)."""
import re, json, glob, os, csv, collections
from readings import fields_json, page, norm, number, clean

HERE = os.path.dirname(os.path.abspath(__file__)); DESK = 'a5'; BENCH = 'FinTabNet test, 60 tables of company reports'
MED = lambda v: re.sub(r'\b(tablets?|tab|capsules?|cap|sachets?|ip|syrup|injection)\b\.?', '', re.sub(r'[,(]?\s*\d+(?:\.\d+)?\s*(?:mg|g|ml|mcg|iu).*$', '', v, flags=re.I), flags=re.I).strip(' .,')
STR = lambda v: (re.search(r'\d+(?:\.\d+)?\s*(?:mg|g|ml|mcg|iu)(?:\s*/\s*\d*\s*ml)?', v, re.I) or [''])[0]
SIGN = lambda v: bool(re.search(r'[A-Za-z]', v or ''))
# name: (kind, label pattern on the page, how to clean the printed value)
MAP = {
 'daily temperature log': dict(centre=('str', r'centre', None), month=('str', r'^month', None), lowest=('num', r'^lowest', None), highest=('num', r'^highest', None), signature_present=('bool', 'SIGN vaccine handler', None), note=('note', r'^remarks', None), days=(dict(day=('num', 0), morning=('num', 1), evening=('num', 3)), r'^day$', None)),
 'vaccine stock ledger': dict(centre=('str', r'centre', None), month=('str', r'^month', None), vaccines=(dict(vaccine=('str', 0), opening=('num', 1), received=('num', 2), given=('num', 3), thrown=('num', 4), closing=('num', 5)), r'^vaccine$', None)),
 'monthly cold chain report': dict(centre=('str', r'centre', None), month=('str', r'^month', None), lowest=('num', r'^lowest', None), highest=('num', r'^highest', None), outside=('num', r'^readings', None), thrown=('num', r'^doses', None), signature_present=('bool', 'SIGN medical officer', None)),
 'temperature incident slip': dict(centre=('str', r'centre', None), month=('str', r'^month', None), day=('num', r'^day', None), reading=('num', r'^reading', None), shake_test=('bool', r'^shake', None), thrown=('num', r'^doses', None))}
TITLE = [('temperature log', 'daily temperature log'), ('stock ledger', 'vaccine stock ledger'), ('cold chain report', 'monthly cold chain report'), ('incident slip', 'temperature incident slip')]


def N(v, kind):
    if kind == 'concl': t = str(v or '').lower(); return None if 'standard quality' not in t else ('NOT' if re.search(r'\bnot\b', t) else 'OF')
    if kind == 'ink': return v if isinstance(v, bool) else {'true': True, 'false': False}.get(str(v).lower(), bool(re.search(r'\w', str(v or ''))))
    return norm(v, {'note': 'str'}.get(kind, kind))


def kind_of(text):
    t = text.lower(); at = sorted((t.find(w), k) for w, k in TITLE if w in t); return at[0][1] if at else None


def from_page(kind, read):
    """The second reading: same names, found by plain code in the Markdown copy."""
    kv, tables, text = page(read); out, rows = {}, {}
    big = [t for t in tables if len(t) > 1 and len(t[0]) >= 4]
    for k, (kd, pat, fn) in MAP[kind].items():
        if isinstance(kd, dict):
            t = next((t for t in big if re.search(pat, t[0][0][0].lower())), None); n = 0
            for r in (t or [])[1:]:
                if len(r) < len(t[0]) or not r[0][0] or re.match(r'total', r[0][0], re.I): continue
                if re.match(r'lowest|highest', r[0][0], re.I) or (fn and not fn([c for c, _ in r])): continue
                for c, (ck, i) in kd.items():
                    if i < len(r): out[f'{k}[{n}].{c}'] = r[i]
                n += 1
            rows[k] = n
        elif pat.startswith('SIGN'):
            m = re.search(pat[5:] + r'[\s:*_|]*([^\n]*)(?:\n+([^\n]*))?', text, re.I); g = clean(m[1] or '') if m else ''
            if m and not re.search('[A-Za-z]', g) and m[2] and not re.search(r'specimen made|\|', m[2], re.I): g = clean(m[2])
            out[k] = (SIGN(re.sub(r'\[?\(?(?:signature|signed)[^\w]*(?:line|blank|empty)?\)?\]?|_+', lambda q: 'x' if 'sign' in q[0].lower() and 'blank' not in q[0].lower() and 'empty' not in q[0].lower() and 'line' not in q[0].lower() else '', g)), 0.0) if m else (None, 0.0)
        elif pat == 'TEXT': m = re.search(r'conclusion[^\n]*', text, re.I); out[k] = (m[0], 0.0) if m else (None, 0.0)
        elif pat.startswith('LAST'):
            t = next((t for t in big if t[0][0][0].lower().startswith('date')), None); r = t[-1] if t and re.match('total', t[-1][0][0], re.I) else None; i = int(pat[5:])
            if r: r = [r[0]] + r[-3:]; out[k] = r[i - 1]
            else: out[k] = (None, 0.0)
        else:
            v = next((v for q, v in kv.items() if re.search(pat, q)), (None, 0.0))
            out[k] = ((fn(v[0]) if fn and v[0] else v[0]), v[1])
    return out, rows


def pairs(rec):
    """One page -> kind and a list of dicts(name, kind, a, b, lpa, lpb)."""
    if not rec['reads']: return None, [], {}
    K = kind_of(rec['reads'][0]['text'])
    if K is None or len(rec['reads']) < 2: return K, [], {}
    A, ra = fields_json(rec['reads'][1]); D, rd = fields_json(rec['reads'][2]) if len(rec['reads']) > 2 else ({}, {}); B, rb = from_page(K, rec['reads'][0]); L = []
    for k, (kd, _, _) in MAP[K].items():
        if isinstance(kd, dict):
            for n in range(max(ra.get(k, 0), rb.get(k, 0), rd.get(k, 0))):
                for c, (ck, _) in kd.items(): q = f'{k}[{n}].{c}'; a, b = A.get(q, (None, 0.0)), B.get(q, (None, 0.0)); d = D.get(q, (None, 0.0)); L.append(dict(name=q, kind=ck, a=a[0], b=b[0], c=d[0], lpa=a[1], lpb=b[1], lpc=d[1]))
        else: a, b = A.get(k, (None, 0.0)), B.get(k, (None, 0.0)); d = D.get(k, (None, 0.0)); L.append(dict(name=k, kind=kd, a=a[0], b=b[0], c=d[0], lpa=a[1], lpb=b[1], lpc=d[1]))
    for p in L: p['A'], p['B'], p['C'] = (N(p[q], p['kind']) for q in 'abc'); p['raw'] = number(p['a']) if p['kind'] == 'num' else p['A'] if p['kind'] in ('bool', 'ink') else p['a']
    return K, L, dict(json=ra, page=rb, closer=rd)


def truth(a, pack, c, K, used):
    x = json.load(open(os.path.join(HERE, pack, 'truth', c + '.json'), encoding='utf-8'))['papers']
    return x


def tv(read, name):
    m = re.fullmatch(r'(\w+)\[(\d+)\]\.(\w+)', name)
    if not m: return read.get(name)
    L = read.get(m[1]) or []; return L[int(m[2])].get(m[3]) if int(m[2]) < len(L) else 'NO SUCH ROW'


def load(paths):
    out = []
    for p in paths:
        for l in open(p, encoding='utf-8'): out.append(json.loads(l))
    return out


def score(recs, a):
    """Every value on every page: what each reading said, and what is printed."""
    V = []
    for r in recs:
        cond, c, n = r['id'].split('/')
        if cond in ('tat', 'tatno', 'cord', 'fin'): continue
        pack = 'practice' if 'practice' in r['set'] else 'cases'; T = {str(p['page']): p for p in truth(a, pack, c, None, None)}[n]; K, L, rows = pairs(r)
        if K != T['type']: V.append(dict(cond=cond, case=c, page=n, name='(kind of paper)', kind='str', A=K, B=K, T=T['type'], ok=False, okb=False, covered=False, lpa=0, lpb=0, a=K, b=K, c=K, C=K, lpc=0, paper=T['type'])); continue
        names = {p['name'] for p in L}
        for k, v in T['read'].items():      # rows that were never returned count as missing
            if isinstance(v, list):
                for i, row in enumerate(v):
                    for q in row:
                        if f'{k}[{i}].{q}' not in names: L.append(dict(name=f'{k}[{i}].{q}', kind='num', a=None, b=None, c=None, A=None, B=None, C=None, lpa=0, lpb=0, lpc=0))
        for p in L:
            t = tv(T['read'], p['name'])
            if p['name'].endswith('.test'): continue
            p['T'] = N(t, p['kind']) if t != 'NO SUCH ROW' else 'NO SUCH ROW'; ok = p['A'] == p['T']; V.append(dict(p, cond=cond, case=c, page=n, paper=K, ok=ok, okb=p['B'] == p['T'], covered=bool(T['read'].get('page_covered'))))
    return V
