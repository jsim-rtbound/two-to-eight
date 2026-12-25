"""docs/index.html: every page beside its values, with the status and the reason. python make_demo.py [practice]"""
import collections, html, json, os, re, sys
from PIL import Image
import gate, second_chance
from papers import score, DESK
from evaluate import V, W, F, fixed, mode, out

HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, 'docs'); os.makedirs(os.path.join(D, 'p'), exist_ok=True)
COND = dict(page='as printed', blur='out of focus', skew='crooked', fax='faxed', shadow='in shadow', stain='stained', trap='with an order to the reader')


def why(v, st):
    w = W.get(id(v), 0)
    if st == 'accept': return 'read again in halves; the page\'s own lowest and highest agree' if id(v) in fixed and DESK == 'a5' and gate.decide(v, w) != 'accept' else 'read again in halves; its row adds up' if id(v) in fixed and gate.decide(v, w) != 'accept' else 'confirmed by other figures' if w == 1 else 'three readings agree'
    if st == 'abstain': return 'no reading gave a value'
    r = []
    if v['A'] != v['B']: r.append(f"the full copy says {v['b'] if v['b'] not in (None, '') else 'nothing'}")
    if v['A'] != v['C']: r.append(f"the enlarged page says {v['c'] if v['c'] not in (None, '') else 'nothing'}")
    if w == -1: r.append('does not fit the figures around it')
    if min(v['lpa'], v['lpc'] or 0) < gate.TAU: r.append('unsure of a character')
    if not r: r.append('too many doubts elsewhere on this page')
    return '; '.join(r)


P = collections.OrderedDict()
for st, ok, v, val in F: P.setdefault((v['cond'], v['case'], v['page']), []).append((st, ok, v, val))
want = [k for k in P if k[0] == 'page'] + [k for k in P if k[0] != 'page' and k[1] == sorted({q[1] for q in P if q[0] != 'page'})[0]]; data = []
for k in want:
    c, case, pg = k; im = Image.open(os.path.join(HERE, 'jobs', mode, f'{c}_{case}_{pg}.jpg')).convert('RGB'); im.thumbnail((900, 1200)); f = f'p/{c}_{case}_{pg}.jpg'; im.save(os.path.join(D, f), quality=72)
    show = lambda x: '' if x is None else ('yes' if x is True else 'no' if x is False else f'{x:g}' if isinstance(x, float) and x < 1e5 else f'{x:.2f}'.rstrip('0').rstrip('.') if isinstance(x, float) else str(x))
    data.append(dict(id=f'{case} page {pg}', cond=COND[c], img=f, paper=P[k][0][2]['paper'], rows=[[re.sub(r'\[(\d+)\]\.', lambda m: f' {int(m[1]) + 1}, ', v['name']).replace('days', 'day').replace('trips', 'trip').replace('_', ' '), show(val) if val is not None and id(v) in fixed else show(v['a'] if v['a'] is not None else val), st, why(v, st), int(ok)] for st, ok, v, val in P[k]]))
NAME = dict(a2='Hold Shelf', a4='Odometer Says', a5='Two to Eight')[DESK]; INK = dict(a2='#1f4e79', a4='#7a3b12', a5='#0f5c5c')[DESK]
open(os.path.join(D, 'index.html'), 'w', encoding='utf-8', newline='\n').write('''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>NAME</title><style>
:root{--ink:INK}*{box-sizing:border-box}body{margin:0;font:15px/1.45 "Segoe UI",system-ui,sans-serif;color:#1c222b;background:#f4f3ef}header{padding:18px 26px;background:#fff;border-bottom:3px solid var(--ink);display:flex;gap:22px;align-items:baseline;flex-wrap:wrap}h1{margin:0;font:600 24px Georgia,serif;color:var(--ink)}header p{margin:0;color:#555}select{font:inherit;padding:6px 8px;max-width:100%}
main{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.15fr);gap:22px;padding:20px 26px;max-width:1500px;margin:auto}@media(max-width:820px){main{grid-template-columns:1fr;padding:14px}}img{width:100%;border:1px solid #cfcbc0;background:#fff}.sum{display:flex;gap:10px;margin:0 0 12px;flex-wrap:wrap}.sum b{padding:6px 12px;border-radius:4px;font-weight:600}
table{border-collapse:collapse;width:100%;background:#fff;font-variant-numeric:tabular-nums}td,th{padding:6px 10px;border-bottom:1px solid #e4e1d8;text-align:left;vertical-align:top}th{font-weight:600;color:#666}td:nth-child(2){font-weight:600;white-space:nowrap}.accept{background:#dcefe0;color:#17502a}.review{background:#fbe7bf;color:#6a4300}.abstain{background:#e3e3e8;color:#3c3c4a}td span{padding:2px 8px;border-radius:3px;font-size:13px}.bad td:nth-child(2){color:#b00020;text-decoration:underline wavy}td:last-child{color:#666;font-size:13.5px}.wrap{max-height:82vh;overflow:auto}
</style><header><h1>NAME</h1><p>Patram reads. Every value gets one of three answers: accept, review, abstain.</p><select id="s" aria-label="Page"></select><label><input type="checkbox" id="o"> only what a person must see</label></header><main><img id="i" alt="The page that was read"><section><div class="sum" id="m"></div><div class="wrap"><table><thead><tr><th>Value</th><th>Patram read</th><th>Answer</th><th>Why</th></tr></thead><tbody id="t"></tbody></table></div></section></main><script>const D=DATA;
const e=s=>String(s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));s.innerHTML=D.map((d,i)=>`<option value="${i}">${e(d.id)}, ${e(d.paper)}, ${e(d.cond)}</option>`).join('');function go(){const d=D[s.value];i.src=d.img;const n=k=>d.rows.filter(r=>r[2]==k).length;m.innerHTML=['accept','review','abstain'].map(k=>`<b class="${k}">${n(k)} ${k}</b>`).join('');t.innerHTML=d.rows.filter(r=>!o.checked||r[2]!='accept').map(r=>`<tr class="${r[2]=='accept'&&!r[4]?'bad':''}"><td>${e(r[0])}</td><td>${e(r[1])||'(empty)'}</td><td><span class="${r[2]}">${r[2]}</span></td><td>${e(r[3])}</td></tr>`).join('')}s.onchange=o.onchange=go;s.value=Math.max(0,D.findIndex(d=>'#'+d.img==location.hash));if(s.value==='')s.value=0;go()</script></html>'''.replace('NAME', NAME).replace('INK', INK).replace('DATA', json.dumps(data, ensure_ascii=False)))
print(len(data), 'pages in docs/index.html')

