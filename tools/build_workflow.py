"""Writes workflow/poora-daam.json, the file you import into the Patram Playground,
and workflow/baseline.json, the one question version it is compared with."""
import json, os

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Cuts the farmer can be charged: work done before the sale.
ALLOWED = '"unload","weigh","hamali","ಇಳಿಸು","ತೂಕ","ಹಮಾಲಿ","तुलाई","हमाली"'
# Cuts the farmer can never be charged. Karnataka APMC Act 1966, sections 78, 79, 79A and 80.
BANNED = ('"commission","dalali","adat","aadat","arhat","brokerage","market fee","market cess","mandi fee","mandi tax",'
          '"dharmada","charity","temple","donation","sample","muddat","ದಲಾಲಿ","ಕಮಿಷನ್","ಧರ್ಮ","दलाली","आढ़त","धर्मादा"')

f = lambda key, kind, hint: dict(key=key, kind=kind, hint=hint)
ONERR = {"mode": "continue", "retries": 5}


def extract(id, title, after, fields, tables=None, when=None):
    b = dict(id=id, title=title, after=after, type="extract", doc="d1", pages={"mode": "all", "list": ""}, fields=fields)
    if tables: b["tables"] = tables
    return {**b, "onError": ONERR, "when": when}


n = [0]


def rule(label, sev="flag", field="", calc="", op="present", value="", other="", key=""):
    n[0] += 1
    r = dict(id=f"r{n[0]:02d}", label=label, field=field, op=op, value=value, value2="", other=other, severity=sev)
    if calc: r["calc"] = calc
    if key: r["key"] = key
    return r


def check(id, title, after, rules, when=None):
    return dict(id=id, title=title, after=after, type="check", rules=rules, when=when)


def review(id, title, after, instruction, when):
    return dict(id=id, title=title, after=after, type="review", instruction=instruction, editable=True, ports=True, when=when)


WEIGH = extract("w", "Read the weighing slip", ["d1"], [
    f("title", "str", "the title printed at the top of the weighing slip. Null if no page is a weighing slip"),
    f("lot", "code", "the lot number on the weighing slip"),
    f("farmer", "str", "the farmer's name on the weighing slip"),
    f("total", "num", "on the weighing slip, the total weight of all bags in kg, before empty bags are taken off"),
    f("tare", "num", "on the weighing slip, the total weight of the empty bags in kg. For 8 x 0.5 kg = 4.0 kg the answer is 4.0"),
    f("net", "num", "on the weighing slip, the net weight in kg"),
    f("changed", "bool", "true only if a value on the weighing slip is struck out or written over by hand"),
], [dict(key="bags", columns=[f("no", "num", "bag number"), f("kg", "num", "weight of this one bag in kg")])])

AUCTION = extract("a", "Read the auction slip", ["d1"], [
    f("title", "str", "the title printed at the top of the auction slip, the page that lists the bids. Null if no page is an auction slip"),
    f("lot", "code", "the lot number on the auction slip"),
    f("farmer", "str", "the farmer's name on the auction slip"),
    f("rate", "num", "the final rate on the auction slip, number only"),
    f("unit", "str", "what the final rate on the auction slip is for: quintal or kg"),
    f("changed", "bool", "true only if a value on the auction slip is struck out or written over by hand"),
], [dict(key="bids", columns=[f("bidder", "str", "bidder on the auction slip"), f("rate", "num", "the bid in rupees")])])

PAY = extract("p", "Read the payment slip", ["d1"], [
    f("title", "str", "the title printed at the top of the payment slip, the page that shows what the farmer was paid for the crop. Null if there is no such page. A shop bill is not one"),
    f("lot", "code", "the lot number on the payment slip"),
    f("farmer", "str", "the farmer's name on the payment slip"),
    f("weight", "num", "the net weight on the payment slip, number only"),
    f("weight_unit", "str", "the unit printed after that weight: kg or quintal"),
    f("rate", "num", "the rate on the payment slip, number only"),
    f("rate_unit", "str", "what the rate on the payment slip is for: quintal or kg"),
    f("amount", "num", "the amount on the payment slip, before cuts"),
    f("total_cuts", "num", "total cuts on the payment slip"),
    f("net_paid", "num", "net paid to farmer. Null if the number is covered, smudged or cannot be read"),
    f("changed", "bool", "true only if a value on the payment slip is struck out or written over by hand"),
], [dict(key="cuts", columns=[f("name", "str", "the name of this cut as printed. Leave out the total row"), f("rs", "num", "rupees for this cut")])])

have = lambda x: f"count({x})>0"
BAGS = f"if({have('w.bags[*].kg')},sum(w.bags[*].kg),w.total)"
ODD = f"howmany(not(has(p.cuts[*].name,{ALLOWED}))&&not(has(p.cuts[*].name,{BANNED})))"

SAME = check("c1", "Same sale, and readable", ["w", "a", "p"], [
    rule("There is a weighing slip", field="w.title"),
    rule("There is an auction slip", field="a.title"),
    rule("There is a payment slip", field="p.title"),
    rule("The lot on the auction slip is the lot that was weighed", field="a.lot", op="same_as", other="w.lot"),
    rule("The lot that was paid is the lot that was weighed", field="p.lot", op="same_as", other="w.lot"),
    rule("The farmer on the auction slip is the farmer on the weighing slip", field="a.farmer", op="name_match", other="w.farmer"),
    rule("The farmer who was paid is the farmer on the weighing slip", field="p.farmer", op="name_match", other="w.farmer"),
    rule("Nothing on the weighing slip was changed by hand", field="w.changed", op="equals", value="false"),
    rule("Nothing on the auction slip was changed by hand", field="a.changed", op="equals", value="false"),
    rule("Nothing on the payment slip was changed by hand", field="p.changed", op="equals", value="false"),
    rule("The net weight can be read", field="w.net"),
    rule("The winning rate can be read", field="a.rate"),
    rule("The amount paid can be read", field="p.net_paid"),
])

MONEY = check("c2", "Follow the money", ["c1"], [
    rule("Weight the bags add up to, less empty bags (kg)", calc=f"round({BAGS}-if({have('w.tare')},w.tare,0),2)", key="kg"),
    rule("Weight the farmer was paid for (kg)", calc='if(has(p.weight_unit,"quintal","qtl"),p.weight*100,p.weight)', key="paid_kg"),
    rule("Winning rate (Rs per quintal)", calc='if(has(a.unit,"kg","kilo"),a.rate*100,a.rate)', key="rate"),
    rule("Rate the farmer was paid (Rs per quintal)", calc='if(has(p.rate_unit,"kg","kilo"),p.rate*100,p.rate)', key="paid_rate"),
    rule("Cuts the farmer can be charged (Rs)", calc=f"sum(pick(p.cuts[*].rs,has(p.cuts[*].name,{ALLOWED})))", key="fair_cuts"),
    rule("Cuts only the buyer can be charged, or nobody (Rs)", calc=f"sum(pick(p.cuts[*].rs,has(p.cuts[*].name,{BANNED})))", key="bad_cuts"),
    rule("Bags against the total on the weighing slip (kg)", calc=f"round({BAGS}-w.total,2)", key="g_bags"),
    rule("Total less empty bags, against net weight (kg)", calc=f"round(w.total-if({have('w.tare')},w.tare,0)-w.net,2)", key="g_tare"),
    rule("Weighed, against paid for (kg)", calc="round(w.net-c2.paid_kg,2)", key="g_weight"),
    rule("Highest bid, against the winning rate (Rs)", calc=f"if({have('a.bids[*].rate')},max(a.bids[*].rate)-a.rate,0)", key="g_bid"),
    rule("Winning rate, against the rate paid (Rs per quintal)", calc="round(c2.rate-c2.paid_rate,2)", key="g_rate"),
    rule("Weight times rate, against the amount (Rs)", calc="round(c2.paid_kg*c2.paid_rate/100-p.amount,2)", key="g_amount"),
    rule("The cuts, against total cuts (Rs)", calc="round(sum(p.cuts[*].rs)-p.total_cuts,2)", key="g_cuts"),
    rule("Amount less cuts, against net paid (Rs)", calc="round(p.amount-p.total_cuts-p.net_paid,2)", key="g_net"),
    rule("Farmer should have been paid (Rs)", calc="round(c2.kg*c2.rate/100-c2.fair_cuts,2)", key="due"),
    rule("Read the numbers a second time", calc='if(abs(c2.g_bags)>0.3||abs(c2.g_net)>1,"yes","no")', key="again"),
], when={"block": "c1", "field": "outcome", "op": "equals", "value": "approve"})

AGAIN = extract("s", "Second reading, only when a sum is wrong", ["c2"], [
    f("net_paid", "num", "the last amount on the payment slip, what the farmer was paid after cuts"),
    f("amount", "num", "the amount on the payment slip before cuts"),
], [dict(key="bags", columns=[f("bag", "num", "bag number on the weighing slip"), f("kg", "num", "weight in kg next to that bag number")])],
    when={"block": "c2", "field": "again", "op": "equals", "value": "yes"})

T = dict(g_bags=0.3, g_tare=0.3, g_weight=0.3, g_bid=0.5, g_rate=0.5, g_amount=1, g_cuts=1, g_net=1)
br = lambda k: f"abs(c2.{k})>{T[k]}"
# Every number sits in two sums. If it breaks both, Patram probably misread it. If it breaks one, the slip itself is wrong.
PAIRS = [("g_weight", "g_amount"), ("g_rate", "g_amount"), ("g_amount", "g_net")]
DOUBT = "||".join([br("g_tare"), br("g_bid"), br("g_cuts")] + [f"({br(a)}&&{br(b)})" for a, b in PAIRS])
DIFFER = 'c2.again=="yes"&&(abs(s.net_paid-p.net_paid)>1||abs(sum(s.bags[*].kg)-sum(w.bags[*].kg))>0.3)'
SURE = "howmany(c3.doubt,c3.differ)==0&&c3.odd==0"

ANSWER = check("c3", "The answer", ["c2", "s"], [
    rule("Does a number break two sums (a likely misread)", calc=DOUBT, op="equals", value="false", key="doubt"),
    rule("Does the second reading differ from the first", calc=DIFFER, op="equals", value="false", key="differ"),
    rule("Cuts that need a voucher or an explanation", calc=ODD, op="at_most", value="0", key="odd"),
    rule("Lost because the bags were added up wrongly (Rs)", calc="round(c2.g_bags*c2.rate/100,2)", key="l_bags"),
    rule("Lost because less weight was paid for (Rs)", calc="round(c2.g_weight*c2.rate/100,2)", key="l_weight"),
    rule("Lost because a lower rate was paid (Rs)", calc="round(c2.g_rate*c2.paid_kg/100,2)", key="l_rate"),
    rule("Lost because weight times rate is wrong (Rs)", calc="c2.g_amount", key="l_amount"),
    rule("Lost to cuts the farmer cannot be charged (Rs)", calc="c2.bad_cuts", key="l_cuts"),
    rule("Lost because the last subtraction is wrong (Rs)", calc="c2.g_net", key="l_net"),
    rule("Farmer was not paid too much (Rs)", calc="round(p.net_paid-c2.due,2)", op="at_most", value="1", key="over"),
    rule("Answer", calc=f'if({SURE}&&c3.over<=1,if(c2.due-p.net_paid>1,"SHORT PAID","PAID IN FULL"),"LOOK AGAIN")', key="answer"),
    rule("Short paid by (Rs)", sev="fail", calc='if(c3.answer=="SHORT PAID",round(c2.due-p.net_paid,2),0)', op="at_most", value="1", key="short"),
], when={"block": "c1", "field": "outcome", "op": "equals", "value": "approve"})

CLAIM = review("r1", "Claim the missing money", ["c3"],
               "The farmer was short paid. Check the lines marked Lost against the slips, then take this page and the three slips to the market committee. Approve once the claim is made.",
               {"block": "c3", "field": "answer", "op": "equals", "value": "SHORT PAID"})

WORKFLOW = dict(id="wf_poora_daam", name="Poora Daam: was the farmer paid in full?", version=2, real=[
    "Check a voucher when an advance was taken back",
    "Get the market committee's own list of allowed cuts, which can differ by market",
    "Match the net paid with the farmer's bank entry",
], blocks=[
    dict(id="d1", title="The farmer's three slips", after=[], type="document",
         expected="one file with a weighing slip, an auction slip and a payment slip for one sale of a crop, in any order",
         verify=False, onMismatch="stop", sample=None, fileName=None, batch=True, onError={"mode": "stop", "retries": 5}),
    WEIGH, AUCTION, PAY, SAME, MONEY, AGAIN, ANSWER, CLAIM])

BASELINE = dict(id="wf_poora_base", name="Baseline: one question", version=2, real=[], blocks=[
    {**WORKFLOW["blocks"][0]},
    extract("q", "One question", ["d1"], [
        f("answer", "str", "Compare the weighing slip, the auction slip and the payment slip. Was the farmer paid correctly? Answer PAID IN FULL, SHORT PAID, or LOOK AGAIN if a person has to look. "
          "The farmer can be charged only for unloading and weighing. Commission, market fee, charity and samples cannot be charged to the farmer"),
        f("short", "num", "how many rupees the farmer was short paid. 0 if paid in full"),
        f("why", "str", "the reason in one short sentence")]),
    check("k", "Answer", ["q"], [rule("Answer", field="q.answer"), rule("Short paid by (Rs)", field="q.short")])])

if __name__ == "__main__":
    for name, wf in (("poora-daam", WORKFLOW), ("baseline", BASELINE)):
        p = os.path.join(HERE, "workflow", name + ".json"); os.makedirs(os.path.dirname(p), exist_ok=True)
        json.dump(wf, open(p, "w"), ensure_ascii=False, indent=1); print(p.split("/")[-1], os.path.getsize(p), "bytes")
