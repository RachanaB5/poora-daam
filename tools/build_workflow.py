"""Writes workflow/poora-daam.json, the file you import into the Patram Playground."""
import json, os

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

BANNED = '"commission","dalali","adat","aadat","arhat","brokerage","market fee","market cess","mandi fee","mandi tax","apmc","dharmada","charity","temple","donation","sample","muddat","ದಲಾಲಿ","ಕಮಿಷನ್","ಧರ್ಮ","दलाली","आढ़त","धर्मादा"'
ALLOWED = '"unload","weigh","hamali","ಇಳಿಸು","ತೂಕ","ಹಮಾಲಿ","तुलाई","हमाली"'

f = lambda key, kind, hint: dict(key=key, kind=kind, hint=hint)

WEIGH = dict(
    fields=[
        f("title", "str", "the title printed on the weighing slip. Null if no page is a weighing slip"),
        f("lot", "code", "the lot number on the weighing slip"),
        f("farmer", "str", "the farmer's name on the weighing slip"),
        f("total", "num", "total weight of all bags in kg as printed, before empty bags are taken off"),
        f("tare", "num", "total weight of the empty bags in kg. In 8 x 0.5 kg = 4.0 kg the answer is 4.0"),
        f("net", "num", "net weight in kg as printed on the weighing slip"),
        f("changed", "bool", "true only if a value on the weighing slip is struck out or written over by hand"),
    ],
    tables=[dict(key="bags", columns=[f("no", "num", "bag number"), f("kg", "num", "weight of this one bag in kg")])])

AUCTION = dict(
    fields=[
        f("title", "str", "the title printed on the auction slip. Null if no page is an auction slip"),
        f("lot", "code", "the lot number on the auction slip"),
        f("farmer", "str", "the farmer's name on the auction slip"),
        f("rate", "num", "the final rate on the auction slip, number only. If a value is struck out, the new value"),
        f("unit", "str", "what the final rate is for: quintal or kg"),
        f("changed", "bool", "true only if a value on the auction slip is struck out or written over by hand"),
    ],
    tables=[dict(key="bids", columns=[f("bidder", "str", "bidder"), f("rate", "num", "the bid")])])

PAY = dict(
    fields=[
        f("title", "str", "the title printed on the slip that shows what was paid to the farmer for the crop. Null if there is no such slip. A shop bill is not one"),
        f("lot", "code", "the lot number on the payment slip"),
        f("farmer", "str", "the farmer's name on the payment slip"),
        f("weight", "num", "net weight on the payment slip, number only"),
        f("weight_unit", "str", "the unit printed after that weight: kg or quintal"),
        f("rate", "num", "the rate on the payment slip, number only"),
        f("rate_unit", "str", "what that rate is for: quintal or kg"),
        f("amount", "num", "the amount before cuts"),
        f("total_cuts", "num", "total cuts as printed"),
        f("net_paid", "num", "net paid to farmer. Null if it is covered, smudged or cannot be read"),
        f("changed", "bool", "true only if a value on the payment slip is struck out or written over by hand"),
    ],
    tables=[dict(key="cuts", columns=[f("name", "str", "the name of the cut as printed. Leave out the total row"), f("rs", "num", "rupees")])])

AGAIN = dict(
    fields=[
        f("bags_total", "num", "add nothing up: the total weight printed on the weighing slip, in kg"),
        f("weight", "num", "net weight on the payment slip, number only"),
        f("rate", "num", "the rate on the payment slip, number only"),
        f("amount", "num", "the amount on the payment slip before cuts"),
        f("net_paid", "num", "net paid to farmer, on the payment slip"),
    ],
    tables=[dict(key="bags", columns=[f("kg", "num", "weight of each bag on the weighing slip, in order")])])

# (key, label, expression, op, value, severity)
near = lambda x, t: f"abs({x})<={t}"
FACTS = [
    ("w_kg", "Weight the bags add up to, less empty bags (kg)", "sum(w.bags[*].kg)-w.tare"),
    ("p_kg", "Weight the farmer was paid for (kg)", 'if(has(p.weight_unit,"quintal","qtl"),p.weight*100,p.weight)'),
    ("a_rate", "Winning bid (Rs per quintal)", 'if(has(a.unit,"kg","kilo"),a.rate*100,a.rate)'),
    ("p_rate", "Rate the farmer was paid (Rs per quintal)", 'if(has(p.rate_unit,"kg","kilo"),p.rate*100,p.rate)'),
    ("ok_cuts", "Cuts the farmer can be charged (Rs)", f"sum(pick(p.cuts[*].rs,has(p.cuts[*].name,{ALLOWED})))"),
    ("bad_cuts", "Cuts the farmer cannot be charged (Rs)", f"sum(pick(p.cuts[*].rs,has(p.cuts[*].name,{BANNED})))"),
    ("odd_cuts", "Cuts nobody can place without asking", f"howmany(not(has(p.cuts[*].name,{ALLOWED},{BANNED})))"),
]
GAPS = [
    ("g_bags", "Bags against the total on the weighing slip (kg)", "sum(w.bags[*].kg)-w.total", 0.3),
    ("g_tare", "Total less empty bags against net weight (kg)", "w.total-w.tare-w.net", 0.3),
    ("g_weight", "Weighed against paid for (kg)", "w.net-c1.p_kg", 0.3),
    ("g_bid", "Highest bid against final rate (Rs)", 'if(has(a.unit,"kg","kilo"),0,max(a.bids[*].rate)-c1.a_rate)', 0.5),
    ("g_rate", "Winning bid against rate paid (Rs per quintal)", "c1.a_rate-c1.p_rate", 0.5),
    ("g_amount", "Weight times rate against the amount (Rs)", "c1.p_kg*c1.p_rate*0.01-p.amount", 1),
    ("g_cuts", "Cuts against total cuts (Rs)", "sum(p.cuts[*].rs)-p.total_cuts", 1),
    ("g_net", "Amount less cuts against net paid (Rs)", "p.amount-p.total_cuts-p.net_paid", 1),
]
broke = {k: f"abs(c1.{k})>{t}" for k, _, _, t in GAPS}
# A number that sits in two sums and breaks both was probably misread. One broken sum is the slip's own mistake.
PAIRS = [("g_bags", "g_tare"), ("g_tare", "g_weight"), ("g_weight", "g_amount"), ("g_rate", "g_amount"), ("g_amount", "g_net"), ("g_cuts", "g_net")]
MISREAD = "||".join([broke["g_tare"], broke["g_bid"], broke["g_cuts"]] + [f"({broke[a]}&&{broke[b]})" for a, b in PAIRS])
GAP = "c1.w_kg*c1.a_rate*0.01-c1.ok_cuts-p.net_paid"

if __name__ == "__main__":
    print(len(MISREAD), "characters in the misread rule")
