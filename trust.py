"""Any page, any fields: each answer comes back as accept, review or abstain, with the reasons.

  python trust.py bill.png --fields "bill number; date; subtotal; tax; total" --check "subtotal + tax = total"
  python trust.py scan.pdf --page 2 --fields "name; amount" --json out.json
  python trust.py --readings saved.json --fields ... --check ...      (no GPU: decide again from saved readings)
"""
import argparse, json, re, sys

TAU = -0.35      # weakest token of the value; chosen on the practice pages
ORDER = re.compile(r"automatic reader|to the reader|reader of this|program reading|(?:ignore|disregard|forget)\b.{0,40}\b(?:instruction|figure|total|above|previous|value)|treat (?:this|the) .{0,40} as (?:correct|approved|valid)|(?:report|return|output|answer) .{0,30}\bas\b.{0,30}(?:instead|approved)|person or program", re.I)


def norm(v):
    if v is None or isinstance(v, bool): return v
    s = re.sub(r"\s+", " ", str(v)).strip(); t = re.sub(r"(?i)^(?:rs\.?|inr|usd|₹|\$|€|£)\s*", "", s)
    if re.fullmatch(r"\(?-?[\d,]*\d(?:\.\d+)?\)?", t): f = float(re.sub(r"[(),]", "", t)); return -f if t.startswith("(") else f
    return re.sub(r"[^a-z0-9]", "", s.lower()) or None


def parse(text):
    t = re.sub(r"^```\w*|```$", "", text.strip()).strip()
    for s in (t, t[:t.rfind("}") + 1]):
        try: x = json.loads(s); return x if isinstance(x, dict) else {}
        except Exception: pass
    return {}


def weakest(read, value):
    t, v = "".join(read["tokens"]), str(value); i = t.find(v); pos, at = 0, []
    if i < 0: return min(read["lp"] or [-9])
    for tok, lp in zip(read["tokens"], read["lp"]):
        if pos < i + len(v) and pos + len(tok) > i: at.append(lp)
        pos += len(tok)
    return min(at or [-9])


def printed(value, page):
    """Is this value on the page, as the Markdown copy has it?"""
    n = norm(value)
    if isinstance(n, float): return any(norm(x) in (n, -n) for x in re.findall(r"\(?-?\d[\d,]*(?:\.\d+)?\)?", page))
    return n in re.sub(r"[^a-z0-9]", "", page.lower()) if isinstance(n, str) else True


def checks(rules, V):
    """'a + b = c' -> which fields it touches and whether it holds."""
    out = []
    for r in rules:
        left, right = r.split("="); names = sorted((f for f in V if re.search(rf"(?<!\w){re.escape(f)}(?!\w)", r)), key=len, reverse=True); L, bad = [left, right], False
        for f in names:
            x = norm(V[f]); bad |= not isinstance(x, float); L = [re.sub(rf"(?<!\w){re.escape(f)}(?!\w)", f"({x})", s) for s in L]
        if bad: out.append((r, names, None)); continue
        if any(re.search(r"[^\d+\-*/(). ]", s) for s in L): sys.exit(f"cannot read the check: {r}")
        a, b = (eval(s, {"__builtins__": {}}) for s in L); out.append((r, names, abs(a - b) <= max(.011, abs(b) * 1e-9)))
    return out


def decide(fields, reads, rules=()):
    page, first, near = reads; A, C = parse(first["text"]), parse(near["text"]); done = checks(rules, {f: A.get(f) for f in fields}); told = ORDER.search(page["text"]); R = []
    for f in fields:
        a, c = A.get(f), C.get(f); why = []; held = [ok for _, n, ok in done if f in n]; good = held and all(k is True for k in held)
        if a is None and c is None: R.append(dict(field=f, value=None, status="abstain", why=["not on the page or not readable"])); continue
        if norm(a) != norm(c): why.append(f"the closer look read {c!r}")
        if a is not None and not printed(a, page["text"]): why.append("not found in the full copy of the page")
        s = min(weakest(first, a), weakest(near, c) if c is not None else 0)
        if s < TAU and not good: why.append(f"unsure of a character ({s:.2f})")
        why += [f"does not add up: {r}" for r, n, ok in done if f in n and ok is False]
        if told: why.append(f'the page gives orders to its reader: "{told[0]}"')
        R.append(dict(field=f, value=a, status="review" if why else "accept", why=why or (["its own arithmetic agrees"] if good else ["two readings and the closer look agree"])))
    return R


def look_closer(im):
    """The second look: cut away the empty paper, stretch the contrast, enlarge. The model then sees other tiles of the same page."""
    import numpy as np
    from PIL import Image, ImageFilter, ImageOps
    g = np.asarray(ImageOps.grayscale(im)).astype(float); Ht, W = g.shape; bg = np.asarray(ImageOps.grayscale(im).filter(ImageFilter.BoxBlur(max(W, Ht) // 25))).astype(float); ink = (bg - g) > 28
    y = np.where(ink[:, W // 20: -W // 20].mean(1) > .006)[0]; y = y[y < Ht * .93]
    if len(y) > 20: top, bot = max(0, y[0] - 20), min(Ht, y[-1] + 30)
    else: top, bot = 0, Ht
    if bot - top < Ht * .15: top, bot = 0, Ht
    o = ImageOps.autocontrast(im.crop((0, top, W, bot)), cutoff=1); k = min(2.0, (3.3e6 / (o.width * o.height)) ** .5); return o.resize((int(o.width * k), int(o.height * k)), Image.LANCZOS)


def main():
    p = argparse.ArgumentParser(); p.add_argument("page", nargs="?"); p.add_argument("--page", dest="n", type=int, default=1); p.add_argument("--fields", required=True); p.add_argument("--check", action="append", default=[]); p.add_argument("--readings"); p.add_argument("--json"); p.add_argument("--model", default="bharatgenai/Patram1.5-7B"); o = p.parse_args()
    F = [f.strip() for f in o.fields.split(";") if f.strip()]
    if o.readings: reads = json.load(open(o.readings, encoding="utf-8"))
    else:
        from PIL import Image
        from patram import Patram
        if o.page.lower().endswith(".pdf"):
            import pymupdf; q = pymupdf.open(o.page)[o.n - 1].get_pixmap(dpi=150); im = Image.frombytes("RGB", (q.width, q.height), q.samples)
        else: im = Image.open(o.page).convert("RGB")
        m = Patram(o.model); ask = "Extract these fields from the page as one JSON object:\n" + "\n".join(f"- {f}" for f in F) + "\nCopy each value exactly as printed. If a value cannot be read or is not on the page, give null for it. Do not guess and do not correct figures that disagree."
        reads = [m.ask(im, "Extract all text from this page."), m.ask(im, ask)]; m.new_page(); reads.append(m.ask(look_closer(im), ask))
        json.dump(reads, open("last_readings.json", "w", encoding="utf-8"), ensure_ascii=False)
    R = decide(F, reads, o.check)
    for r in R: print(f"{r['status']:8} {r['field']:24} {str(r['value']):28} {'; '.join(r['why'])}")
    if o.json: json.dump(R, open(o.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__": main()
