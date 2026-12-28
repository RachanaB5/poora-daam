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
    """What Patram would return if it read every slip of this case correctly."""
    p, k = printed(c), c["look"]
    env = dict(
        w=dict(title="Weighing slip", lot=c["lot"], farmer=c["farmer"], total=p["w_gross"], tare=p["w_tare"], net=p["w_net"], changed=k.get("struck") == "rate",
               bid_title="Auction slip", bid_lot=c["lot"], bid_farmer=c["farmer"], rate=c["rate"], rate_unit="quintal"),
        p=dict(title="Payment slip", lot=p["p_lot"], farmer=p["p_farmer"], weight=p["p_weight"], weight_unit="kg", rate=p["p_rate"], rate_unit="quintal",
               amount=p["p_gross"], total_cuts=p["p_cuts"], net_paid=None if k.get("blot") else p["p_net"], changed=False))
    bags = [dict(kind="bag", name=str(i + 1), num=x) for i, x in enumerate(c["bags"])]
    bids = [dict(kind="bid", name=n, num=r + (30 if k.get("struck") and r == c["rate"] else 0)) for n, r in c["bids"]]
    cuts = [dict(kind="text", name=n, num=a) for n, a in c["cuts"]]
    if k.get("pay_unit") == "quintal": env["p"].update(weight=p["p_weight"] / 100, weight_unit="quintal")
    if k.get("rate_unit") == "kg": env["p"].update(rate=p["p_rate"] / 100, rate_unit="kg")
    if k.get("drop") == "a": bids = []; env["w"].update(bid_title=None, bid_lot=None, bid_farmer=None, rate=None, rate_unit=None)
    if k.get("wrong"): cuts = []; env["p"] = {x: None for x in env["p"]}
    noise = [dict(kind="text", name=x, num=None) for x in ("Date", "Lot no.", "Farmer", "Commission agent", "Rate")] + [dict(kind="text", name="Net weight", num=p["p_weight"]), dict(kind="cut", name="Total cuts", num=p["p_cuts"])]
    env["t"] = dict(rows=bags + bids + (noise if cuts else []) + cuts)  # Patram sometimes lists extra rows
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
    first = check(BLOCKS["c1"], env)
    if env["c1"]["ok"] != "yes": assert first == "review"; return LOOK, None
    assert first == "approve", first
    if check(BLOCKS["c2"], env) != "approve": return LOOK, None
    env["s"] = second["s"] if env["c2"]["again"] == "paid" else dict(net_paid=None, amount=None, total_cuts=None)
    env["b"] = second["b"] if env["c2"]["again"] == "bags" else dict(rows=[])
    check(BLOCKS["c3"], env)
    return env["c3"]["answer"], env["c3"]["short"]


second_of = lambda env: dict(s={k: env["p"][k] for k in ("net_paid", "amount", "total_cuts")}, b=dict(rows=[dict(kg=x["num"]) for x in env["t"]["rows"] if x["kind"] == "bag"]))


if __name__ == "__main__":
    wrong = 0
    for c in MAIN + DEV:
        r = reading(c); got, gap = decide(r, second_of(r)); due = owed(c)[2]
        if got != c["expect"] or (got == SHORT and abs(gap - due) > 0.05): wrong += 1; print("WRONG", c["id"], got, gap, "expected", c["expect"], due)
    print("perfect reading:", len(MAIN + DEV) - wrong, "of", len(MAIN + DEV), "right")
    empty = dict(s=dict(net_paid=None, amount=None, total_cuts=None), b=dict(rows=[]))
    for c in MAIN:
        if c["id"] in ("P16", "P18") and decide(reading(c), empty)[0] != LOOK: wrong += 1; print("WRONG: an empty second reading must go to a person", c["id"])
    accused, tries, where = 0, 0, {}
    for c in MAIN:
        if c["expect"] != FULL: continue
        base = reading(c)
        spots = [("w", k) for k in ("total", "tare", "net", "rate")] + [("p", k) for k in ("weight", "rate", "amount", "total_cuts", "net_paid")]
        spots += [("t", "rows", i, "num") for i, x in enumerate(base["t"]["rows"]) if x["num"] and x["name"] not in ("Net weight", "Total cuts")]
        for s in spots:
            for f in (lambda x: x + 10, lambda x: x - 10, lambda x: x * 10, lambda x: x * 1.09):
                e = copy.deepcopy(base); t = e[s[0]]
                if len(s) > 2: t = t[s[1]][s[2]]; key = s[3]
                else: key = s[1]
                t[key] = f(t[key]); tries += 1
                if decide(e, second_of(base))[0] == SHORT: accused += 1; n = ".".join(map(str, (s[0], s[1]))); where[n] = where.get(n, 0) + 1
    print(f"one misread number in a clean case: {tries} tries, {accused} would wrongly say short paid", where)
    sys.exit(bool(wrong))
