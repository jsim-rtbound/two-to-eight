"""Second chance for long tables. A log page that ended in review is cut into a top and a bottom part (they overlap by a few rows),
each part is read twice, and the rows are put back together by their day number."""
import gzip, json, os, sys, collections, re, calendar
from PIL import Image, ImageOps
import gate
from papers import score, N
from readings import page as mdpage

KIND = {'daily temperature log': ('days', ['day', 'morning', 'evening'], 'The columns are Day, Morning, By, Evening, By. The headings may be cut off. Keys of each object: day, the number in the Day column; morning, the temperature in the Morning column; evening, the temperature in the Evening column.', [0, 1, 3]),
        'ambulance trip log': ('trips', ['day', 'start', 'end', 'km'], 'The columns are Day, Trip for, Odometer start, Odometer end, Km, Driver initials. The headings may be cut off. Keys of each object: day, the number in the Day column; start, the Odometer start column, all digits; end, the Odometer end column, all digits; km, the Km column.', [0, 2, 3, 4])}
CUT = (0.0, 0.58), (0.42, 1.0)


def flagged(V):
    W = gate.witness(V); D = collections.defaultdict(list)
    for v in V:
        if v['paper'] in KIND: D[(v['cond'], v['case'], v['page'], v['paper'])].append(gate.decide(v, W.get(id(v), 0)) != 'accept')
    return [k for k, L in D.items() if sum(L) >= 3]


def build(a, mode, V, out):
    os.makedirs(out, exist_ok=True); J = {j['id']: j for j in map(json.loads, open(f'jobs/{mode}/jobs.jsonl', encoding='utf-8'))}; g = open(os.path.join(out, 'jobs.jsonl'), 'w', encoding='utf-8'); n = 0
    for c, case, pg, kind in flagged(V):
        im = Image.open(os.path.join(f'jobs/{mode}', J[f'{c}/{case}/{pg}']['images'][0])).convert('RGB'); w, h = im.size
        for part, (y0, y1) in enumerate(CUT):
            o = ImageOps.autocontrast(im.crop((0, int(h * y0), w, int(h * y1))), cutoff=1); k = min(1.8, (3e6 / (o.width * o.height)) ** .5); o = o.resize((int(o.width * k), int(o.height * k)), Image.LANCZOS); f = f'{a}_{c}_{case}_{pg}_{part}.jpg'; o.save(os.path.join(out, f), quality=92)
            what = 'This is one part of a page with a table. Give the table rows on it as one JSON object with the key "rows", a list of objects in order from the top. ' + KIND[kind][2] + ' Skip a row that is cut off at the edge. Give null for a cell that is empty or cannot be read. Do not guess and do not correct figures.'
            g.write(json.dumps(dict(id=f'half/{a}.{c}.{case}/{pg}.{part}', images=[f], prompt='Extract all text from this page.', max_new=1100, then=[what, 1100])) + '\n'); n += 1
    print(a, mode, n, 'half pages')


def rows_of(rec, kind):
    keys, at = KIND[kind][1], KIND[kind][3]; num = lambda x: N(x, 'num')
    try: x = json.loads(re.sub(r'^```\w*|```$', '', rec['reads'][1]['text'].strip()).strip())
    except Exception: x = {}
    J = [[num(r.get(k)) for k in keys] for r in (x.get('rows') or []) if isinstance(r, dict)] if isinstance(x, dict) else []
    M = []
    for t in re.findall(r'<tr>(.*?)</tr>', rec['reads'][0]['text'], re.S):
        r = [re.sub(r'<[^>]+>', '', c).strip() for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', t, re.S)]
        if len(r) > max(at) and re.fullmatch(r'\d{1,2}', r[0]): M.append([num(r[i]) for i in at])
    for t in mdpage(rec['reads'][0])[1]:
        for r in t:
            if len(r) > max(at) and re.fullmatch(r'\d{1,2}', r[0][0].strip()): M.append([num(r[i][0]) for i in at])
    return J, M


def month_days(v):
    m = re.match(r'([A-Z]{3})[A-Z]*(\d{4})$', str(v or '')); n = 'JANFEBMARAPRMAYJUNJULAUGSEPOCTNOVDEC'.find(m[1]) if m else -1
    return calendar.monthrange(int(m[2]), n // 3 + 1)[1] if n >= 0 and n % 3 == 0 else None


def recover(V, recs, a, shaky=gate.SHAKY):
    """Values that the second chance settles.
    Temperature log: when a value is printed twice in a row the model sometimes skips one, and the column comes back one short with every later value a row too high.
    So a column with a hole is thrown away whole, whatever else it says; the columns that are left vote, and the month's lowest and highest must come out.
    Trip log: a row counts if both readings of the part agree, end minus start is the km, and it links to the rows beside it."""
    P = collections.defaultdict(dict); D = collections.defaultdict(dict); fixed = {}; log = []
    for r in recs:
        if r['id'].startswith(f'half/{a}.'): _, m, q = r['id'].split('/'); _, c, case = m.split('.'); pg, part = q.split('.'); P[(c, case, pg)][int(part)] = r
    for v in V: D[(v['cond'], v['case'], v['page'])][v['name']] = v
    for key, X in P.items():
        if set(X) != {0, 1} or key not in D: continue
        N0 = D[key]; kind = next(iter(N0.values()))['paper']; tab, cols = KIND[kind][0], KIND[kind][1]; good = {}
        n = 1 + max(int(re.search(r'\[(\d+)\]', q)[1]) for q in N0 if '[' in q)
        if tab == 'days':
            if next(iter(N0.values()))['shaky'] > shaky: log.append((key, 'page too unsteady')); continue
            days = month_days(N0['month']['A']); votes = collections.defaultdict(collections.Counter)
            if not days: log.append((key, 'month not read')); continue
            reads = [[[N0[f'days[{i}].{c}'][k] if f'days[{i}].{c}' in N0 else None for c in cols] for i in range(n)] for k in 'ABC']
            for part in (0, 1): reads += rows_of(X[part], kind)
            for q, R in enumerate(reads):
                d = [r[0] for r in R]
                if not R or None in d or d != [d[0] + i for i in range(len(d))] or (q in (0, 1, 2, 3, 4) and d[0] != 1) or (q in (0, 1, 2, 5, 6) and d[-1] != days): continue
                for c in (1, 2):
                    if None in [r[c] for r in R]: continue
                    for r in R: votes[(int(r[0]) - 1, c)][r[c]] += 1
            for at, C in votes.items():
                (x, m), rest = C.most_common(1)[0], sum(C.values())
                if m >= 2 and m >= .7 * rest: good[at] = x
            lo, hi = N0['lowest'], N0['highest']
            if not good or not (lo['A'] == lo['C'] == min(good.values()) and hi['A'] == hi['C'] == max(good.values())): log.append((key, 'lowest or highest does not come out')); continue
            for i in {i for i, _ in good}: good[(i, 0)] = float(i + 1)
            for q in ('lowest', 'highest'): fixed[id(N0[q])] = N0[q]['A']
        else:
            for part in (0, 1):
                J, M = rows_of(X[part], kind); off = 0 if part == 0 else n - len(J)
                if len(J) != len(M): continue
                ok = [None not in x and x[1:] == y[1:] and abs(x[2] - x[1] - x[3]) < .005 for x, y in zip(J, M)]
                for i, x in enumerate(J):
                    up = i > 0 and ok[i - 1] and J[i - 1][2] == x[1]; down = i + 1 < len(J) and ok[i + 1] and J[i + 1][1] == x[2]
                    if ok[i] and (up or i == 0) and (down or i == len(J) - 1) and (up or down):
                        for c in (1, 2, 3):
                            if good.setdefault((i + off, c), x[c]) != x[c]: good[(i + off, c)] = None
        k = 0
        for (i, c), x in good.items():
            v = N0.get(f'{tab}[{i}].{cols[c]}')
            if v and x is not None: fixed[id(v)] = x; k += 1
        log.append((key, 'settled', k, 'of', sum('[' in q for q in N0)))
    return fixed, log


if __name__ == '__main__':
    from papers import DESK
    mode = sys.argv[1]; V = gate.mark_pages([v for v in score([json.loads(l) for l in gzip.open(f'readings/{mode}.jsonl.gz', 'rt', encoding='utf-8')], DESK) if not v['covered']]); build(DESK, mode, V, f'jobs/{mode}_second_chance')
