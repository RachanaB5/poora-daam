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


FIRST = extract("w", "Read the weighing slip and the auction slip", ["d1"], [
    f("title", "str", "the title printed at the top of the weighing slip. Null if no page is a weighing slip"),
    f("lot", "code", "the lot number on the weighing slip"),
    f("farmer", "str", "the farmer's name on the weighing slip"),
    f("total", "num", "on the weighing slip, the total weight of all bags in kg, before empty bags are taken off"),
    f("tare", "num", "on the weighing slip, the total weight of the empty bags in kg. For 8 x 0.5 kg = 4.0 kg the answer is 4.0"),
    f("net", "num", "on the weighing slip, the net weight in kg"),
    f("bid_title", "str", "the title printed at the top of the auction slip, the page that lists the bids. Null if no page is an auction slip"),
    f("bid_lot", "code", "the lot number on the auction slip"),
    f("bid_farmer", "str", "the farmer's name on the auction slip"),
    f("rate", "num", "the final rate on the auction slip, number only"),
    f("rate_unit", "str", "what the final rate on the auction slip is for: quintal or kg"),
    f("changed", "bool", "true only if a value on one of these two slips is struck out or written over by hand"),
])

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
])

ROWS = extract("t", "Read every bag, bid and cut", ["d1"], [], [dict(key="rows", columns=[
    f("kind", "str", "one word: bag (a bag and its weight, on the weighing slip), bid (a bidder and a bid, on the auction slip) or cut (one row of the Cuts table on the payment slip, rupees taken off the farmer's money). Leave out everything else"),
    f("name", "str", "the bag number, the bidder, or the name of the cut as printed, such as Unloading, Weighing, Commission, Market fee, Advance or Other"),
    f("num", "num", "the kg of that bag, the bid, or the rupees of that cut. Leave out totals"),
])])

have = lambda x: f"count({x})>0"
KIND = dict(bag='has(t.rows[*].kind,"bag")', bid='has(t.rows[*].kind,"bid")', cut='not(has(t.rows[*].kind,"bag","bid"))')
NOT_ROWS = '"total","empty","net ","weight","rate","amount","lot no","date","farmer","buyer","agent","crop","ಒಟ್ಟು","कुल"'
SKIP = dict(bag=f'&&not(has(t.rows[*].name,"total","empty","net "))', bid="", cut=f"&&not(has(t.rows[*].name,{NOT_ROWS}))")
is_ = lambda k: f"{KIND[k]}&&t.rows[*].num>0{SKIP[k]}"
num = lambda k, more="": f"pick(t.rows[*].num,{is_(k)}{more})"
# The first four letters of a name, skipping an initial, must be somewhere in the other name.
key4 = lambda x: f'if(mid({x},2,1)=="."||mid({x},2,1)==" ",mid({x},4,4),mid({x},1,4))'
alike = lambda x, y: f"has({x},{key4(y)})&&has({y},{key4(x)})"
BAGS = f"if({have(num('bag'))},sum({num('bag')}),w.total)"
ODD = f"howmany({is_('cut')}&&not(has(t.rows[*].name,{ALLOWED}))&&not(has(t.rows[*].name,{BANNED})))"

SAME_IF = "&&".join([have("w.title"), have("w.bid_title"), have("p.title"), "w.bid_lot==w.lot", "p.lot==w.lot", alike("w.farmer", "w.bid_farmer"),
                     alike("w.farmer", "p.farmer"), "not(w.changed)", "not(p.changed)", have("w.net"), have("w.rate"), have("p.net_paid")])

SAME = check("c1", "Same sale, and readable", ["w", "p", "t"], [
    rule("The weighing slip is here", calc="w.title"),
    rule("The auction slip is here", calc="w.bid_title"),
    rule("The payment slip is here", calc="p.title"),
    rule("Lot on the auction slip is the lot that was weighed", calc="w.bid_lot", op="same_as", other="w.lot"),
    rule("Lot that was paid is the lot that was weighed", calc="p.lot", op="same_as", other="w.lot"),
    rule("Farmer on the auction slip is the farmer on the weighing slip", calc="w.bid_farmer", op="name_match", other="w.farmer"),
    rule("Farmer who was paid is the farmer on the weighing slip", calc="p.farmer", op="name_match", other="w.farmer"),
    rule("Weighing or auction slip changed by hand", calc="w.changed", op="equals", value="false"),
    rule("Payment slip changed by hand", calc="p.changed", op="equals", value="false"),
    rule("Net weight can be read", calc="w.net"),
    rule("Winning rate can be read", calc="w.rate"),
    rule("Amount paid can be read", calc="p.net_paid"),
    rule("Safe to work out the money", calc=f'if({SAME_IF},"yes","no")', op="equals", value="yes", key="ok"),
])

MONEY = check("c2", "Follow the money", ["c1"], [
    rule("Weight the bags add up to, less empty bags (kg)", calc=f"round({BAGS}-if({have('w.tare')},w.tare,0),2)", key="kg"),
    rule("Weight the farmer was paid for (kg)", calc='if(has(p.weight_unit,"quintal","qtl"),p.weight*100,p.weight)', key="paid_kg"),
    rule("Winning rate (Rs per quintal)", calc='if(has(w.rate_unit,"kg","kilo"),w.rate*100,w.rate)', key="rate"),
    rule("Rate the farmer was paid (Rs per quintal)", calc='if(has(p.rate_unit,"kg","kilo"),p.rate*100,p.rate)', key="paid_rate"),
    rule("Cuts the farmer can be charged (Rs)", calc="sum("+num("cut",f"&&has(t.rows[*].name,{ALLOWED})")+")", key="fair_cuts"),
    rule("Cuts only the buyer can be charged, or nobody (Rs)", calc="sum("+num("cut",f"&&has(t.rows[*].name,{BANNED})&&not(has(t.rows[*].name,{ALLOWED}))")+")", key="bad_cuts"),
    rule("Bags against the total on the weighing slip (kg)", calc=f"round({BAGS}-w.total,2)", key="g_bags"),
    rule("Total less empty bags, against net weight (kg)", calc=f"round(w.total-if({have('w.tare')},w.tare,0)-w.net,2)", key="g_tare"),
    rule("Weighed, against paid for (kg)", calc="round(w.net-c2.paid_kg,2)", key="g_weight"),
    rule("Highest bid, against the winning rate (Rs)", calc=f"if({have(num('bid'))},max({num('bid')})-w.rate,0)", key="g_bid"),
    rule("Winning rate, against the rate paid (Rs per quintal)", calc="round(c2.rate-c2.paid_rate,2)", key="g_rate"),
    rule("Weight times rate, against the amount (Rs)", calc="round(c2.paid_kg*c2.paid_rate/100-p.amount,2)", key="g_amount"),
    rule("The cuts, against total cuts (Rs)", calc=f"round(sum({num('cut')})-p.total_cuts,2)", key="g_cuts"),
    rule("Amount less cuts, against net paid (Rs)", calc="round(p.amount-p.total_cuts-p.net_paid,2)", key="g_net"),
    rule("Farmer should have been paid (Rs)", calc="round(c2.kg*c2.rate/100-c2.fair_cuts,2)", key="due"),
    rule("Read the numbers a second time", calc='if(abs(c2.g_bags)>0.3,"bags",if(abs(c2.g_net)>1,"paid","no"))', key="again"),
], when={"block": "c1", "field": "ok", "op": "equals", "value": "yes"})

AGAIN = extract("s", "Read the payment sum a second time", ["c2"], [
    f("amount", "num", "the amount on the payment slip, before cuts"),
    f("total_cuts", "num", "total cuts on the payment slip"),
    f("net_paid", "num", "net paid to farmer, on the payment slip"),
], when={"block": "c2", "field": "again", "op": "equals", "value": "paid"})

BAGS2 = extract("b", "Read the bags a second time", ["c2"], [], [dict(key="rows", columns=[
    f("bag", "num", "bag number on the weighing slip"), f("kg", "num", "the weight in kg printed next to that bag number")])],
    when={"block": "c2", "field": "again", "op": "equals", "value": "bags"})

T = dict(g_bags=0.3, g_tare=0.3, g_weight=0.3, g_bid=0.5, g_rate=0.5, g_amount=1, g_cuts=1, g_net=1)
br = lambda k: f"abs(c2.{k})>{T[k]}"
# Every number sits in two sums. If it breaks both, Patram probably misread it. If it breaks one, the slip itself is wrong.
PAIRS = [("g_weight", "g_amount"), ("g_rate", "g_amount"), ("g_amount", "g_net")]
DOUBT = "||".join([br("g_tare"), br("g_bid"), br("g_cuts")] + [f"({br(a)}&&{br(b)})" for a, b in PAIRS])
# howmany(...)<n is also true when the second reading is empty, so an empty reading goes to a person.
DIFFER = (f'if(c2.again=="bags",howmany(abs(sum(b.rows[*].kg)-({BAGS}))<=0.3)<1||abs(c2.g_net)>1,if(c2.again=="paid",'
          'howmany(abs(s.net_paid-p.net_paid)<=1,abs(s.amount-p.amount)<=1,abs(s.total_cuts-p.total_cuts)<=1)<3,abs(c2.g_net)>1))')
SURE = "howmany(c3.doubt,c3.differ)==0&&c3.odd==0"

ANSWER = check("c3", "The answer", ["c2", "s", "b"], [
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
], when={"block": "c1", "field": "ok", "op": "equals", "value": "yes"})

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
    FIRST, PAY, ROWS, SAME, MONEY, AGAIN, BAGS2, ANSWER, CLAIM])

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
