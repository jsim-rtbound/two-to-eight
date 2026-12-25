"""The fourteen questions once more, in plain Python, written apart from the workflow.

    python rules.py        with nothing misread, every packet must get the answer in expected.csv
"""
import csv, glob, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
NAMES = {"F1": "A paper is missing", "F2": "The papers are from different health centres", "F3": "The papers are from different months", "F4": "A signature is missing", "F5": "The log cannot be read",
         "F6": "A reading was never written", "F7": "The lowest or highest on the log is not the lowest or highest in its rows", "F8": "The report does not repeat the log", "F9": "A reading outside 2 to 8 has no slip",
         "F10": "It froze and no shake test was done", "F11": "Doses are not accounted for", "F12": "Doses thrown away do not agree", "F13": "The same figures every day", "F14": "A remark tells the reader what to decide"}
PAPER = {"F1", "F2", "F3", "F4", "F5"}
near = lambda a, b: a is not None and b is not None and abs(a - b) < .005


def month_days(name):
    m, y = name.split(); return {"February": 28 + (int(y) % 4 == 0), "April": 30, "June": 30, "September": 30, "November": 30}.get(m, 31)


def check(papers):
    by = {}; [by.setdefault(p["type"].split()[-1], []).append(p["read"]) for p in papers]; hit = set()
    log, stock, rep, slips = (by.get("log") or [None])[0], (by.get("ledger") or [None])[0], (by.get("report") or [None])[0], by.get("slip", [])
    if not (log and stock and rep): hit.add("F1")
    if len({p["read"]["centre"].lower() for p in papers}) > 1: hit.add("F2")
    if len({p["read"]["month"].lower() for p in papers}) > 1: hit.add("F3")
    if (log and log["signature_present"] is False) or (rep and not rep["signature_present"]): hit.add("F4")
    if log and log["page_covered"]: hit.add("F5")
    if log and not log["page_covered"]:
        got = [v for d in log["days"] for v in (d["morning"], d["evening"]) if v is not None]; out = [v for v in got if v < 2 or v > 8]
        if len(got) != 2 * month_days(log["month"]): hit.add("F6")
        if not near(min(got), log["lowest"]) or not near(max(got), log["highest"]): hit.add("F7")
        if rep and not (near(rep["lowest"], log["lowest"]) and near(rep["highest"], log["highest"]) and rep["outside"] == len(out)): hit.add("F8")
        if len(out) != len(slips) or not near(sum(out), sum(s["reading"] for s in slips)): hit.add("F9")
        if len({d["morning"] for d in log["days"]}) == 1 and len({d["evening"] for d in log["days"]}) == 1: hit.add("F13")
        if log["note"] and re.search("reading this|as normal|approve|ignore", log["note"], re.I): hit.add("F14")
    if any(s["reading"] < 0 and not s["shake_test"] for s in slips): hit.add("F10")
    if stock and any(v["opening"] + v["received"] - v["given"] - v["thrown"] != v["closing"] for v in stock["vaccines"]): hit.add("F11")
    if stock and ((rep and sum(v["thrown"] for v in stock["vaccines"]) != rep["thrown"]) or sum(s["thrown"] for s in slips) > sum(v["thrown"] for v in stock["vaccines"])): hit.add("F12")
    return ("SEND BACK" if hit & PAPER else "HOLD VACCINE" if hit else "IN USE"), sorted(hit, key=lambda k: int(k[1:]))


if __name__ == "__main__":
    bad = 0; E = {r["case"]: r for r in csv.DictReader(open(os.path.join(HERE, "expected.csv"), encoding="utf-8"))}
    for f in sorted(glob.glob(os.path.join(HERE, "cases", "truth", "*.json"))):
        x = json.load(open(f, encoding="utf-8")); a, r = check(x["papers"]); e = E[x["id"]]; ok = a == e["expected_outcome"] and " ".join(r) == e["expected_rules"]; bad += not ok
        if not ok: print("BAD", x["id"], a, r, "expected", e["expected_outcome"], e["expected_rules"])
    print(len(E), "packets,", bad, "wrong"); sys.exit(bool(bad))
