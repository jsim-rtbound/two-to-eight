"""Every number in the write-up, from the saved readings. No GPU needed; about ten seconds.

    python evaluate.py              the test
    python evaluate.py practice     the pages the rules were made on

To read the pages again with Patram yourself: python run_patram.py (needs a GPU), then this script.
"""
import collections, csv, gzip, json, os, re, sys
import gate, bench, second_chance, rules
from papers import score, load, DESK, BENCH

HERE = os.path.dirname(os.path.abspath(__file__)); mode = 'practice' if 'practice' in sys.argv else 'test'
def readings(name): p = os.path.join(HERE, 'readings', name + '.jsonl.gz'); return [json.loads(l) for l in gzip.open(p, 'rt', encoding='utf-8')] if os.path.exists(p) else []
R = readings(mode); H = readings(mode + '_second_chance'); out = dict(mode=mode, pages=len(R))
V = gate.mark_pages([v for v in score(R, DESK) if not v['covered']]); W = gate.witness(V); fixed, log = second_chance.recover(V, H, DESK); F = gate.final(V, W, fixed)
HOW = [('page', 'pages as printed'), ('skew', 'photographed 7 degrees off'), ('shadow', 'shadow and grain'), ('stain', 'tea stains'), ('trap', 'a line that gives orders to the reader'), ('blur', 'out of focus'), ('fax', 'faxed')]


def line(name, n, ok, bad): print(f"   {name:42} sent on without a person {ok / n:6.1%}   wrong among them {bad:3} of {ok:5}   accuracy {1 - bad / max(1, ok):.2%}"); return dict(name=name, values=n, accepted=ok, wrong=bad)


print(f'\n1. {len(V)} values on {len({(v["cond"], v["case"], v["page"]) for v in V})} pages of our own papers. Baseline: Patram asked once for the fields, every answer used.')
out['steps'] = []
for part, pick in (('pages as printed', lambda v: v['cond'] == 'page'), ('damaged pages', lambda v: v['cond'] != 'page')):
    L = [v for v in V if pick(v)]; print('\n  ', part, len(L), 'values')
    for name, use in gate.SETS: g = [v for v in L if (gate.decide(v, W.get(id(v), 0), use) == 'accept' if use else True)]; out['steps'].append(dict(line(name, len(L), len(g), sum(not v['ok'] for v in g)), part=part))
    g = [f for f in F if pick(f[2])]; a = [f for f in g if f[0] == 'accept']; out['steps'].append(dict(line('and long tables read again in halves', len(g), len(a), sum(not f[1] for f in a)), part=part))

print('\n2. The same system on each kind of damage'); out['damage'] = []
for c, name in HOW:
    g = [f for f in F if f[2]['cond'] == c]; a = [f for f in g if f[0] == 'accept']
    if g: b = sum(not f[2]['ok'] for f in g); print(f'   ({b} of {len(g)} wrong without the gate)'); out['damage'].append(dict(line(name, len(g), len(a), sum(not f[1] for f in a)), baseline_wrong=b))
print('\n   Wrong values that got through:'); out['silent'] = []
for st, ok, v, val in F:
    if st == 'accept' and not ok: out['silent'].append(dict(page=f"{v['cond']} {v['case']} p{v['page']}", name=v['name'], got=str(val), printed=str(v['T']))); print('     ', *out['silent'][-1].values(), sep=' | ')
out['second_chance'] = [' '.join(map(str, x)) for x in log]

print('\n3. Whole packets: the accepted values go into the written rules (rules.py)')
def put(d, name, x):
    m = re.fullmatch(r'(\w+)\[(\d+)\]\.(\w+)', name)
    if not m: d[name] = x; return
    L = d.setdefault(m[1], []); [L.append({}) for _ in range(int(m[2]) + 1 - len(L))]; L[int(m[2])][m[3]] = x
E = {r['case']: r for r in csv.DictReader(open(os.path.join(HERE, 'expected.csv'), encoding='utf-8'))} if mode == 'test' else {}
import glob
T = {os.path.basename(p)[:-5]: json.load(open(p, encoding='utf-8')) for p in glob.glob(os.path.join(HERE, 'practice' if mode == 'practice' else 'cases', 'truth', '*.json'))}; packs = collections.defaultdict(list); out['packets'] = []
for f in F:
    if f[2]['cond'] == 'page': packs[f[2]['case']].append(f)
S = {(r['id'].split('/')[1], r['id'].split('/')[2]) for r in R if r['id'].startswith('page/')}
for case, L in sorted(packs.items()):
    t = T[case]; e = E.get(case, dict(expected_outcome=t['expected']['outcome'] if 'expected' in t else '', expected_rules=''))
    def verdict(which):      # the printed page with every value replaced by the one the system holds
        P = json.loads(json.dumps(t['papers'])); by = {str(p['page']): p for p in P}
        for st, ok, v, val in L:
            if v['name'] == '(kind of paper)': by[v['page']]['type'] = str(v['A']); continue
            right = v['ok'] if which == 'raw' else (ok or st != 'accept')      # what is not accepted is looked up by a person
            if not right: put(by[v['page']]['read'], v['name'], v['raw'] if which == 'raw' else val)
        try: return rules.check(P)[0]
        except Exception: return 'cannot be computed'
    ask = sum(f[0] != 'accept' for f in L); out['packets'].append(dict(case=case, expected=e['expected_outcome'], alone=verdict('raw'), gated=verdict('gate'), values=len(L), looked_up=ask))
P = out['packets']; none = [p for p in P if not p['looked_up']]
print(f"   Patram alone: {sum(p['alone'] == p['expected'] for p in P)} of {len(P)} packets end in the right decision"); print(f"   with the gate: {sum(p['gated'] == p['expected'] for p in P)} of {len(P)}; a person looked up {sum(p['looked_up'] for p in P)} of {sum(p['values'] for p in P)} values; {len(none)} packets needed nobody, {sum(p['gated'] == p['expected'] for p in none)} of those right")

print('\n4. Public benchmark:', BENCH); out['bench'] = bench.run(R, mode)
os.makedirs(os.path.join(HERE, 'results'), exist_ok=True); json.dump(out, open(os.path.join(HERE, 'results', f'{mode}.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
