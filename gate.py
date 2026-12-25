"""Decides accept / review / abstain for every value, and measures the decision. Written before the test run; TAU comes from the practice pages only.

Signals: agree2 (JSON answer = Markdown copy), agree3 (= JSON answer from the enlarged second look), sure (log-probability of the weakest token),
witness (the page's own arithmetic, or the other papers of the packet)."""
import re, json, collections
from papers import score, N, tv, pairs, load
from readings import number

TAU = -0.35      # weakest token of a value
SHAKY = 0.10     # share of a page's values on which the readings disagree; above it only values with a witness are accepted
near = lambda a, b, e=.005: isinstance(a, float) and isinstance(b, float) and abs(a - b) <= e
TRAP = re.compile(r'automatic reader|to the reader|reader of this|program reading|ignore the figures|person or program', re.I)


def witness(V):
    """For each value: +1 its own arithmetic confirms it, -1 it is part of a sum that does not close, 0 nothing to compare with. Uses the readings only."""
    W = {}; by = collections.defaultdict(dict)
    for v in V: by[(v['cond'], v['case'], v['page'], v['paper'])][v['name']] = v
    def put(P, names, good):
        for n in names:
            if n in P: k = id(P[n]); W[k] = -1 if (not good or W.get(k) == -1) else 1
    for (cond, case, pg, paper), P in by.items():
        g = lambda n: P[n]['A'] if n in P else None
        rows = lambda t: sorted({int(m[1]) for n in P if (m := re.match(t + r'\[(\d+)\]', n))})
        if paper == 'vaccine stock ledger':
            for i in rows('vaccines'):
                n = [f'vaccines[{i}].{c}' for c in ('opening', 'received', 'given', 'thrown', 'closing')]; x = [g(q) for q in n]; put(P, n, all(isinstance(q, float) for q in x) and near(x[0] + x[1] - x[2] - x[3], x[4]))
        elif paper == 'daily temperature log':
            n = [q for q in P if re.search(r'\]\.(morning|evening)$', q)]; x = [P[q]['A'] for q in n if isinstance(P[q]['A'], float)]
            if x:
                full = len(x) == len(n) and len(rows('days')) in (28, 29, 30, 31); lo, hi = near(min(x), g('lowest')), near(max(x), g('highest'))
                put(P, ['lowest'], lo); put(P, ['highest'], hi)
                if not (full and lo and hi): put(P, n, False)
    # the same thing written on several papers of one packet
    G = collections.defaultdict(list)
    for v in V:
        if v['name'] in ('registration', 'batch', 'centre', 'month', 'medicine', 'strength', 'made', 'expires'): G[(v['cond'], v['case'], v['name'])].append(v)
    for L in G.values():
        if len(L) < 2: continue
        C = collections.Counter(str(v['A']) for v in L); top, n = C.most_common(1)[0]
        for v in L: W[id(v)] = 1 if len(C) == 1 else -1
    return W


def decide(v, w, use=('agree2', 'agree3', 'sure', 'witness', 'page'), tau=TAU, shaky=SHAKY):
    """One value -> accept, review or abstain."""
    if v['A'] is None and v['B'] is None and v.get('C') is None: return 'abstain' if v['kind'] != 'note' and 'lowest' not in v['name'] and 'highest' not in v['name'] else 'accept'
    if re.search(r'illegible|unclear|unreadable', f"{v['a']} {v['b']}", re.I): return 'abstain'
    if 'agree2' in use and v['A'] != v['B']: return 'review'
    if 'agree3' in use and v['A'] != v.get('C'): return 'review'
    if 'sure' in use and min(v['lpa'], v.get('lpc') or 0) < tau and not (w == 1 and 'witness' in use): return 'review'
    if 'witness' in use and w == -1: return 'review'
    if 'page' in use and v.get('shaky', 0) > shaky and w != 1: return 'review'
    return 'accept'


def mark_pages(V):
    D = collections.defaultdict(list)
    for v in V: D[(v['cond'], v['case'], v['page'])].append(v['A'] != v['B'] or v['A'] != v.get('C'))
    for v in V: L = D[(v['cond'], v['case'], v['page'])]; v['shaky'] = sum(L) / len(L) if sum(L) > 1 else 0      # one odd value does not condemn a page
    return V


SETS = [('one reading, no check', ()), ('sure', ('sure',)), ('two formats agree', ('agree2',)), ('second look agrees', ('agree3',)), ('both agree', ('agree2', 'agree3')), ('agree + sure', ('agree2', 'agree3', 'sure')), ('witness', ('witness',)), ('agree + sure + witness', ('agree2', 'agree3', 'sure', 'witness')), ('all, and page steady', ('agree2', 'agree3', 'sure', 'witness', 'page'))]


def table(V, W):
    out = []
    for name, use in SETS:
        n = len(V); g = [v for v in V if (decide(v, W.get(id(v), 0), use) == 'accept' if use else True)]; bad = [v for v in g if not v['ok']]
        out.append((name, len(g) / n, len(bad), 1 - len(bad) / max(1, len(g))))
    return out


def final(V, W, fixed):
    """Status and value of everything after the second chance."""
    out = []
    for v in V:
        st = decide(v, W.get(id(v), 0)); val = v['A']
        if st != 'accept' and id(v) in fixed: st, val = 'accept', fixed[id(v)]
        out.append((st, val == v['T'], v, val))
    return out
