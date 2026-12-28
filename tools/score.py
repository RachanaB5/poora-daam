"""Compares what the Playground answered with the answers fixed before the run.

Reads results/decisions.txt, results/baseline_answers.txt and the readings, writes
results/results.csv and results/hard.csv, and prints the summary.
"""
import csv, os, re
from cases import MAIN, HARD, FULL, SHORT, LOOK, printed, owed

R = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")
rows = lambda f: {l.split("|")[0]: l.rstrip("\n").split("|")[1:] for l in open(os.path.join(R, f), encoding="utf8") if l.strip()}
near = lambda a, b: abs(float(a) - float(b)) < 0.02


def table(cases, got, base, out):
    n = dict(right=0, amount=0, base=0, base_amount=0, accused=0, base_accused=0, cleared=0, base_cleared=0)
    with open(os.path.join(R, out), "w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["case", "what is tested", "expected", "expected shortfall", "got", "got shortfall", "right", "what it found"] + (["one question", "one question shortfall", "one question right"] if base else []))
        for c in cases:
            i, e = c["id"], c["expect"]
            due = owed(c)[2] if e == SHORT else 0
            a, s, why = got[i]
            ok = a == e and (e != SHORT or near(s, due))
            n["right"] += ok; n["amount"] += e == SHORT and near(s, due)
            n["accused"] += a == SHORT and e != SHORT; n["cleared"] += a == FULL and e != FULL
            line = [i, c["title"], e, f"{due:.2f}" if e == SHORT else "", a, f"{float(s):.2f}" if a == SHORT else "", "yes" if ok else "no", why]
            if base:
                x, y = base[i]
                n["base"] += x == e; n["base_amount"] += e == SHORT and x == SHORT and near(y, due)
                n["base_accused"] += x == SHORT and e != SHORT; n["base_cleared"] += x == FULL and e != FULL
                line += [x, y, "yes" if x == e and (e != SHORT or near(y, due)) else "decision only" if x == e else "no"]
            w.writerow(line)
    return n


def fields(cases, got):
    """How many printed numbers did Patram read right?"""
    ok = all_ = 0; wrong = []
    for c in cases:
        if c["id"] not in got: continue
        g, p, look = got[c["id"]], printed(c), c["look"]
        num = lambda s: [float(x) if x and x != "null" else None for x in s.split(",")] if s else []
        kgs = lambda s: float(s.split("/")[0]) * (100 if s.endswith("quintal") else 1)
        per = lambda s: float(s.split("/")[0]) * (100 if s.endswith("kg") else 1)
        want = list(zip(("total", "empty bags", "net weight"), num(g[2]), (p["w_gross"], p["w_tare"], p["w_net"])))
        want += [("bag", a, b) for a, b in zip(sorted(num(g[13])), sorted(c["bags"]))] + ([("bag count", len(num(g[13])), p["n"])] if len(num(g[13])) != p["n"] else [])
        if "a" not in look.get("drop", ""): want.append(("winning rate", per(g[5]), p["a_rate"]))
        if not look.get("wrong"):
            want += [("paid weight", kgs(g[9]), p["p_weight"]), ("paid rate", per(g[10]), p["p_rate"])]
            a, t, m = num(g[11])
            want += [("amount", a, p["p_gross"]), ("total cuts", t, p["p_cuts"])] + ([] if look.get("blot") else [("net paid", m, p["p_net"])])
            cuts = [float(v) for v in re.findall(r":([\d.]+)(?:,|$)", g[15])]
            want += [("cut", x if x in cuts else None, x) for _, x in c["cuts"]]
        for k, a, b in want:
            all_ += 1
            if a is not None and near(a, b): ok += 1
            else: wrong.append((c["id"], k, a, b))
    return ok, all_, wrong


if __name__ == "__main__":
    got, base = rows("decisions.txt"), rows("baseline_answers.txt")
    m, h = table(MAIN, got, base, "results.csv"), table(HARD, got, None, "hard.csv")
    short = sum(c["expect"] == SHORT for c in MAIN)
    print(f"30 cases: {m['right']} right, {m['amount']} of {short} shortfalls right to the paisa, {m['accused']} wrongly accused, {m['cleared']} wrongly cleared")
    print(f"one question: {m['base']} right decisions, {m['base_amount']} of {short} shortfalls right, {m['base_accused']} wrongly accused, {m['base_cleared']} wrongly cleared")
    print(f"harder set: {h['right']} of {len(HARD)} right, {h['accused']} wrongly accused, {h['cleared']} wrongly cleared")
    print("numbers read, 30 cases: %d of %d %s" % fields(MAIN, rows("run1_readings.txt")))
    print("numbers read, harder set: %d of %d %s" % fields(HARD, rows("hard_readings.txt")))
