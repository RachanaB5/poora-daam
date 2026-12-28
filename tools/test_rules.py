"""Tests the checking rules here, with no credits.

1. A perfect reading of every case must give the expected answer.
2. One wrong number in the reading must never turn into a false accusation.
"""
import copy, sys
from build_workflow import WORKFLOW
from calc import run, look
from cases import MAIN, DEV, FULL, SHORT, LOOK, printed, owed

BLOCKS = {x["id"]: x for x in WORKFLOW["blocks"]}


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


def check(block, env):
    """Runs one check step of the workflow file. approve, review or reject."""
    out, worst = env.setdefault(block["id"], {}), "approve"
    for r in block["rules"]:
        v = run(r["calc"], env) if r.get("calc") else look(r["field"], env)
        if r.get("key"): out[r["key"]] = v
        o = look(r["other"], env) if r["other"] else r["value"]
        ok = {"present": lambda: v is not None and v != "", "same_as": lambda: str(v) == str(o), "name_match": lambda: words(v) == words(o),
              "equals": lambda: str(v).lower() == str(o).lower(), "at_most": lambda: v is not None and float(v) <= float(o)}[r["op"]]()
        if not ok: worst = "reject" if r["severity"] == "fail" or worst == "reject" else "review"
    out["outcome"] = worst
    return worst


def decide(env, second=None):
    """second is what the second reading returns. By default it reads the slip correctly."""
    env = copy.deepcopy(env)
    if check(BLOCKS["c1"], env) != "approve": return LOOK, None
    if check(BLOCKS["c2"], env) != "approve": return LOOK, None
    env["s"] = copy.deepcopy(second) if env["c2"]["again"] == "yes" else dict(net_paid=None, amount=None, bags=[])
    check(BLOCKS["c3"], env)
    return env["c3"]["answer"], env["c3"]["short"]


second_of = lambda env: dict(net_paid=env["p"]["net_paid"], amount=env["p"]["amount"], bags=[dict(kg=x["kg"]) for x in env["w"]["bags"] or []])


if __name__ == "__main__":
    wrong = 0
    for c in MAIN + DEV:
        r = reading(c); got, gap = decide(r, second_of(r)); due = owed(c)[2]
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
                if decide(e, second_of(base))[0] == SHORT: accused += 1; n = ".".join(map(str, (s[0], s[1]))); where[n] = where.get(n, 0) + 1
    print(f"one misread number in a clean case: {tries} tries, {accused} would wrongly say short paid", where)
    sys.exit(bool(wrong))
