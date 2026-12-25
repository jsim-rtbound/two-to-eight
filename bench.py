"""Public benchmarks, scored with the same accept / review / abstain rule. Values are compared after removing spaces, currency signs and separators only."""
import re, json, glob, sys, difflib, collections
from papers import load
import os
HERE = os.path.dirname(os.path.abspath(__file__))
from gate import TAU, SHAKY


def loads(t):
    t = re.sub(r'^```\w*|```$', '', (t or '').strip()).strip()
    for s in (t, t[:t.rfind('}') + 1], t[:t.rfind('}') + 1] + ']', t[:t.rfind('}') + 1] + ']}'):
        try: return json.loads(s)
        except Exception: pass
    return None


def low(read, value):
    """Log-probability of the weakest token among those that spell the value."""
    t, at, pos = ''.join(read['tokens']), [], 0; v = str(value); i = t.find(v)
    if i < 0 or not v: return min(read['lp'] or [0])
    for tok, lp in zip(read['tokens'], read['lp']):
        if pos < i + len(v) and pos + len(tok) > i and re.search(r'\d', tok): at.append(lp)      # digits only: '$ 5' against '$5' is not a doubt about the figure
        pos += len(tok)
    return min(at or [0])


def rule(a, b, c, lpa, lpc, w, use, shaky=0):
    if a is None: return 'abstain' if b is None and c is None else 'review'
    if 'agree2' in use and a != b: return 'review'
    if 'agree3' in use and a != c: return 'review'
    if 'sure' in use and min(lpa, lpc) < TAU and not (w == 1 and 'witness' in use): return 'review'
    if 'witness' in use and w == -1: return 'review'
    if 'page' in use and shaky > SHAKY and w != 1: return 'review'
    return 'accept'


def cells(k):
    """Answer key of FinTabNet: rows of texts, one place per column."""
    C = iter(k['cells'][0] if len(k['cells']) == 1 else k['cells']); R = []; span = 1
    for t in k['html']:
        if t == '<tr>': R.append([])
        elif 'colspan' in t: span = int(re.search(r'\d+', t)[0])
        elif t == '</td>': R[-1] += [re.sub(r'<[^>]+>', '', ''.join(next(C)['tokens'])).strip()] + [''] * (span - 1); span = 1
    return R


lab = lambda s: re.sub(r'[^a-z0-9]', '', re.sub(r'\(\w\)', '', str(s or '').lower()))
fig = lambda s: re.sub(r'\([a-z]\)$', '', re.sub(r'[\s$€£%,*]', '', str(s or ''))).replace('—', '-').replace('–', '-').replace('(.', '(0.').replace('(-', '(').strip()
cellsof = lambda L: [f for f in map(fig, L) if f]      # a row is compared as its printed cells from left to right; lone $ and % cells vanish
YEAR = re.compile(r'(?:19|20)\d\d|.*(?:january|february|march|april|may|june|july|august|september|october|november|december).*', re.I)


def fin(recs, key):
    V = []
    for r in recs:
        if not r['id'].startswith('fin/') or len(r['reads']) < 3: continue
        T = cells(key[int(r['id'].split('/')[1])]); md = []
        for l in r['reads'][0]['text'].splitlines():
            l = re.sub(r'[*_]{2}|<[^>]+>', '', l).strip()
            if l.startswith('|'):
                if not re.fullmatch(r'[\s|:\-]+', l): md.append([c.strip() for c in l.strip('|').split('|')])
            elif (m := re.match(r'(.*?[A-Za-z)][^\d$(]*?)\s+((?:\$?\s*\(?-?[\d,.]+\)?%?\s*|[—–-]\s+)+)$', l)): md.append([m[1]] + re.findall(r'\(?-?[\d,.]+\)?|[—–-]', m[2]))
        J = []
        for q in r['reads'][1:3]: x = loads(q['text']); J.append([[y.get('row')] + list(y.get('values') or []) for y in x if isinstance(y, dict)] if isinstance(x, list) else [])
        def rows(M):      # line up by row label, in order
            out = {}; sm = difflib.SequenceMatcher(None, [lab(x[0]) for x in T], [lab(x[0]) for x in M if x], autojunk=False)
            for i, j, n in sm.get_matching_blocks():
                for q in range(n): out[i + q] = M[j + q]
            return out
        A, B, C = rows(J[0]), rows(md), rows(J[1]); P = []
        for i, row in enumerate(T):
            t = cellsof(row[1:]); figs = [x for x in t if re.search(r'\d', x)]
            if not figs or all(YEAR.fullmatch(x) for x in figs) or not all(re.fullmatch(r'[\d.()\-/x]+|na|n/a', x, re.I) for x in t): continue
            R = {k: cellsof(M[i][1:]) if i in M else None for k, M in (('a', A), ('b', B), ('c', C))}
            for c, x in enumerate(t):
                if not re.search(r'\d', x): continue
                g = lambda k: R[k][c] if R[k] and len(R[k]) == len(R['a'] or R[k]) and c < len(R[k]) else None; a = g('a')
                raw = next((y for y in A[i][1:] if fig(y) == a), None) if a else None; rc = next((y for y in C[i][1:] if fig(y) == a), None) if a and i in C else None
                P.append(dict(id=r['id'], name=f'{row[0][:30]}/{c + 1}', a=a, b=g('b'), c=g('c'), T=x, ok=a == x, lpa=low(r['reads'][1], raw) if raw else 0, lpc=low(r['reads'][2], rc) if rc else 0, w=0))
        V += P
    return V


def shaky(V):
    D = collections.defaultdict(list)
    for v in V: D[v['id']].append(v['a'] != v['b'] or v['a'] != v['c'])
    for v in V: v['shaky'] = sum(D[v['id']]) / len(D[v['id']]) if sum(D[v['id']]) > 1 else 0
    return V


SETS = [('one reading, no check', ()), ('sure', ('sure',)), ('two readings agree', ('agree2',)), ('second look agrees', ('agree3',)), ('both agree', ('agree2', 'agree3')), ('witness', ('witness',)), ('agree + sure + witness', ('agree2', 'agree3', 'sure', 'witness')), ('all, and page steady', ('agree2', 'agree3', 'sure', 'witness', 'page'))]
def show(name, V):
    if not V: return []
    if 'shaky' not in V[0]: shaky(V)
    print('==', name, len(V), 'values,', len({v['id'] for v in V}), 'pages')
    rows = []
    for n, use in SETS:
        g = [v for v in V if (v['a'] is not None if not use else rule(v['a'], v['b'], v['c'], v['lpa'], v['lpc'], v['w'], use, v['shaky']) == 'accept')]; bad = [v for v in g if not v['ok']]
        print(f"   {n:24} accepted {len(g) / len(V):.3f}  wrong among accepted {len(bad):3}  accuracy {1 - len(bad) / max(1, len(g)):.4f}"); rows.append(dict(set=name, name=n, values=len(V), accepted=len(g), wrong=len(bad)))
    S = [v for v in V if not v['ok'] and rule(v['a'], v['b'], v['c'], v['lpa'], v['lpc'], v['w'], SETS[-1][1], v['shaky']) == 'accept']; [print('      through:', v['id'], v['name'], '| got', v['a'], '| key', v['T']) for v in S]
    return rows + [dict(set=name, through=[dict(id=v['id'], name=v['name'], got=str(v['a']), key=str(v['T'])) for v in S])]


def run(R, mode):
    if mode != 'test': return []
    K = json.load(open(os.path.join(HERE, 'benchmark', 'key.json'), encoding='utf-8'))
    return show('tables', fin(R, K))
