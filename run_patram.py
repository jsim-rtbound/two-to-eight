"""Reads every page again with Patram. Needs one 20 GB GPU or two 16 GB ones; about five hours on two T4s.

    python run_patram.py                    all test pages -> readings/test.jsonl.gz, then the second chance
    python run_patram.py --only page/G1    a few pages, printed next to the saved reading
"""
import argparse, glob, gzip, json, os, subprocess, sys, time
from PIL import Image
from patram import Patram

HERE = os.path.dirname(os.path.abspath(__file__)); p = argparse.ArgumentParser(); p.add_argument('--only'); p.add_argument('--model', default='bharatgenai/Patram1.5-7B'); o = p.parse_args()


def read(m, folder, only=None):
    out = []
    for j in map(json.loads, open(os.path.join(HERE, 'jobs', folder, 'jobs.jsonl'), encoding='utf-8')):
        if only and not j['id'].startswith(only): continue
        pic = lambda f: Image.open(os.path.join(HERE, 'jobs', folder, f)).convert('RGB'); m.new_page(); im = pic(j['images'][0]); r = dict(set=folder.replace('_', ' '), id=j['id'], reads=[m.ask(im, j['prompt'], j['max_new'])]); nxt = j.get('then')
        if 'route' in j: t = r['reads'][0]['text'].lower(); at = sorted((t.find(w), q, n) for w, q, n in j['route'] if w in t); nxt = at[0][1:] if at else None      # the title it read picks the list of fields
        if nxt:
            r['reads'].append(m.ask(im, *nxt))
            if j.get('closer'): m.new_page(); r['reads'].append(m.ask(pic(j['closer']), *nxt))
        out.append(r); print(len(out), j['id'], [q['sec'] for q in r['reads']], flush=True)
    return out


def save(name, R):
    with gzip.open(os.path.join(HERE, 'readings', name + '.jsonl.gz'), 'wt', encoding='utf-8') as g: g.writelines(json.dumps(r, ensure_ascii=False) + '\n' for r in R)


m = Patram(o.model)
if o.only:
    old = {r['id']: r for r in map(json.loads, gzip.open(os.path.join(HERE, 'readings', 'test.jsonl.gz'), 'rt', encoding='utf-8'))}
    for r in read(m, 'test', o.only): print(r['id'], ['same as saved' if a['text'] == b['text'] else 'DIFFERENT' for a, b in zip(r['reads'], old[r['id']]['reads'])]); print(r['reads'][1]['text'] if len(r['reads']) > 1 else r['reads'][0]['text'])
else:
    save('test', read(m, 'test'))
    if os.path.exists(os.path.join(HERE, 'jobs', 'test_second_chance', 'jobs.jsonl')): subprocess.run([sys.executable, 'second_chance.py', 'test'], cwd=HERE, check=True); save('test_second_chance', read(m, 'test_second_chance'))
    subprocess.run([sys.executable, 'evaluate.py'], cwd=HERE, check=True)
