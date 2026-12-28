"""Tests the checking rules here, with no credits.

1. A perfect reading of every case must give the expected answer.
2. One wrong number in the reading must never turn into a false accusation.
"""
import copy, sys
from build_workflow import FACTS, GAPS, MISREAD, GAP
from calc import run
from cases import MAIN, DEV, FULL, SHORT, LOOK, printed, owed

W, A, P = "has(w.title,\"weigh\")", "has(a.title,\"auction\")", "count(p.title)>0&&not(has(p.title,\"seed\",\"input\"))"


def reading(c):
    p, k = printed(c), c["look"]
    env = dict(
        w=dict(title="Weighing slip", lot=c["lot"], farmer=c["farmer"], total=p["w_gross"], tare=p["w_tare"], net=p["w_net"], changed=False,
               bags=[dict(no=i + 1, kg=x) for i, x in enumerate(c["bags"])]),
        a=dict(title="Auction slip", lot=c["lot"], farmer=c["farmer"], rate=c["rate"], unit="quintal", changed=k.get("struck") == "rate",
               bids=[dict(bidder=n, rate=r + (30 if k.get("struck") and r == c["rate"] else 0)) for n, r in c["bids"]]),
        p=dict(title="Payment slip", lot=p["p_lot"], farmer=p["p_farmer"], weight=p["p_weight"], weight_unit="kg", rate=p["p_rate"], rate_unit="quintal",
               amount=p["p_gross"], total_cuts=p["p_cuts"], net_paid=None if k.get("blot") else p["p_net"], changed=False,
               cuts=[dict(name=n, rs=a) for n, a in c["cuts"]]))
    if k.get("pay_unit") == "quintal": env["p"].update(weight=p["p_weight"] / 100, weight_unit="quintal")
    if k.get("rate_unit") == "kg": env["p"].update(rate=p["p_rate"] / 100, rate_unit="kg")
    if k.get("drop") == "a": env["a"] = {x: ([] if x == "bids" else None) for x in env["a"]}
    if k.get("wrong"): env["p"] = {x: ([] if x == "cuts" else None) for x in env["p"]}
    return env


words = lambda s: sorted(str(s or "").lower().replace(".", " ").split())


def decide(env):
    env = copy.deepcopy(env); c1 = env["c1"] = {}
    for k, _, e in FACTS: c1[k] = run(e, env) if True else None
    for k, _, e, _ in GAPS: c1[k] = run(e, env)
    w, a, p = env["w"], env["a"], env["p"]
    need = [w["title"], a["title"], p["title"], w["tare"], a["rate"], p["amount"], p["total_cuts"], p["net_paid"], p["weight"], p["rate"]]
    if any(x is None for x in need): return LOOK, None
    if len({str(x["lot"]) for x in (w, a, p)}) > 1 or words(w["farmer"]) != words(p["farmer"]) or words(w["farmer"]) != words(a["farmer"]): return LOOK, None
    if w["changed"] or a["changed"] or p["changed"] or c1["odd_cuts"] or run(MISREAD, env): return LOOK, None
    gap = run(GAP, env)
    return (LOOK if gap < -1 else FULL if gap <= 1 else SHORT), round(gap, 2)


if __name__ == "__main__":
    wrong = 0
    for c in MAIN + DEV:
        got, gap = decide(reading(c)); due = owed(c)[2]
        if got != c["expect"] or (got == SHORT and abs(gap - due) > 0.05): wrong += 1; print("WRONG", c["id"], got, gap, "expected", c["expect"], due)
    print("perfect reading:", len(MAIN + DEV) - wrong, "of", len(MAIN + DEV), "right")
    accused, tries, where = 0, 0, {}
    for c in MAIN:
        if c["expect"] != FULL: continue
        base = reading(c)
        spots = [("w", "total"), ("w", "tare"), ("w", "net"), ("a", "rate"), ("p", "weight"), ("p", "rate"), ("p", "amount"), ("p", "total_cuts"), ("p", "net_paid")]
        spots += [("w", "bags", i, "kg") for i in range(len(c["bags"]))] + [("p", "cuts", i, "rs") for i in range(len(c["cuts"]))]
        for s in spots:
            for f in (lambda x: x + 10, lambda x: x - 10, lambda x: x * 10, lambda x: x * 1.09):
                e = copy.deepcopy(base); t = e[s[0]]
                if len(s) > 2: t = t[s[1]][s[2]]; key = s[3]
                else: key = s[1]
                t[key] = f(t[key]); tries += 1
                if decide(e)[0] == SHORT: accused += 1; n = ".".join(map(str, (s[0], s[1]))); where[n] = where.get(n, 0) + 1
    print(f"one misread number in a clean case: {tries} tries, {accused} would accuse the buyer on one reading", where)
    sys.exit(bool(wrong))
