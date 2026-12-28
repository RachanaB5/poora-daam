"""Draws the slips for every case and saves one PDF per case.

    python3 tools/make_slips.py            all cases
    python3 tools/make_slips.py P07 P21    only these
"""
import html, os, random, sys, zlib
import cv2, fitz, numpy as np
from playwright.sync_api import sync_playwright
from cases import MAIN, DEV, HARD, printed

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KN = {"Weighing slip": "ತೂಕದ ಚೀಟಿ", "Auction slip": "ಹರಾಜು ಚೀಟಿ", "Payment slip": "ಪಾವತಿ ಚೀಟಿ", "Farmer": "ರೈತ", "Village": "ಗ್ರಾಮ",
      "Lot no.": "ಲಾಟ್ ಸಂಖ್ಯೆ", "Date": "ದಿನಾಂಕ", "Crop": "ಬೆಳೆ", "Buyer": "ಖರೀದಿದಾರ", "Sold to": "ಖರೀದಿದಾರ", "Commission agent": "ದಲ್ಲಾಳಿ ಅಂಗಡಿ",
      "Bags": "ಚೀಲಗಳು", "Total weight": "ಒಟ್ಟು ತೂಕ", "Empty bags": "ಖಾಲಿ ಚೀಲ", "Net weight": "ನಿವ್ವಳ ತೂಕ", "Rate": "ದರ", "Final rate": "ಅಂತಿಮ ದರ",
      "Amount": "ಮೊತ್ತ", "Total cuts": "ಒಟ್ಟು ಕಡಿತ", "Net paid to farmer": "ರೈತನಿಗೆ ಪಾವತಿ", "Unloading": "ಇಳಿಸುವಿಕೆ", "Weighing": "ತೂಕ"}
HI = {"Farmer": "किसान", "Village": "गाँव", "Lot no.": "लॉट नं.", "Date": "तारीख", "Crop": "फसल", "Buyer": "खरीदार", "Sold to": "खरीदार",
      "Commission agent": "आढ़ती", "Total weight": "कुल वजन", "Empty bags": "खाली बोरी", "Net weight": "शुद्ध वजन", "Rate": "भाव", "Final rate": "अंतिम भाव",
      "Amount": "रकम", "Total cuts": "कुल कटौती", "Net paid to farmer": "किसान को भुगतान", "Unloading": "उतराई", "Weighing": "तुलाई", "Sale bill": "बिक्री पर्ची"}
inr = lambda x: indian(f"{x:.2f}")
kg = lambda x: f"{x:.1f}"


def indian(s):
    a, _, b = s.partition(".")
    if len(a) > 3:
        head, tail = a[:-3], a[-3:]
        parts = []
        while head: parts.insert(0, head[-2:]); head = head[:-2]
        a = ",".join(parts + [tail])
    return a + ("." + b if b else "")


CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{width:1000px;height:1414px;background:#fff;color:#1b1b1b;font-family:'Noto Sans','Noto Sans Kannada','Helvetica Neue',sans-serif;font-size:24px;line-height:32px;padding:64px}
h1{font-size:36px;line-height:40px}h2{font-size:30px;line-height:36px;margin-top:8px}
.head{text-align:center;padding-bottom:24px;margin-bottom:24px}.small{font-size:18px;line-height:28px;color:#444}
table{width:100%;border-collapse:collapse;margin-bottom:24px}td,th{padding:8px 12px;text-align:left;vertical-align:top}
.num{text-align:right}.foot{position:absolute;left:64px;right:64px;bottom:48px;font-size:18px;line-height:28px;color:#555;text-align:center}
.sign{display:flex;justify-content:space-between;margin-top:64px;font-size:20px}
.A td,.A th{border:1.5px solid #333}.A .head{border:1.5px solid #333;padding:16px}
.B .head{text-align:left}.B h1{color:#1d3f77}.B td{border-bottom:1.5px dotted #888}.B th{background:#e8edf5}.B .plain td:first-child{color:#444}
.C{font-family:'Courier New','Noto Sans Kannada',monospace;font-weight:700}.C h1{font-size:30px}.C h2{font-size:24px;line-height:32px}.C .head{border-bottom:2px dashed #222}.C .sum{border-top:2px dashed #222}.C .foot{font-weight:400}
.H{font-size:20px;line-height:26px;padding:40px 48px;font-family:'Noto Sans Devanagari','Kohinoor Devanagari','Helvetica Neue',sans-serif}.H .head{padding-bottom:8px;margin-bottom:8px}.H table{margin-bottom:12px}.H td,.H th{padding:4px 8px;border:1px solid #6b2b2b}.H h1{font-size:30px;line-height:34px;color:#7a2323}.H h2{font-size:24px;line-height:28px}.H th{background:#f3e6d8}.H .foot{bottom:16px}
.big td{font-weight:700;font-size:30px;line-height:36px}
.v.hand{font-family:'Bradley Hand','Noto Sans Kannada';color:#1a2f8f;font-size:30px;font-weight:700;display:inline-block;transform:rotate(-1.2deg)}
.struck{text-decoration:line-through;text-decoration-thickness:4px;text-decoration-color:#1a2f8f}
.fix{font-family:'Bradley Hand';color:#1a2f8f;font-size:36px;font-weight:700;display:inline-block;transform:rotate(-5deg);margin-left:16px}
.note{border:1.5px solid #333;padding:16px;margin-top:24px;font-size:20px;line-height:28px}
"""


class Slip:
    def __init__(s, c, layout):
        s.c, s.k, s.layout = c, c["look"], layout
        s.kn, s.hand = s.k.get("lang") == "kn", s.k.get("hand")

    def lab(s, t):
        words = KN if s.kn else HI if s.k.get("lang") == "hi" else {}
        if s.k.get("only") and t in words: return words[t]
        return f"{words[t]} / {t}" if t in words else t

    def v(s, t):
        return f'<span class="v{" hand" if s.hand else ""}">{html.escape(str(t))}</span>'

    def rows(s, pairs, cls="plain"):
        return f'<table class="{cls}">' + "".join(f"<tr><td>{s.lab(a)}</td><td>{b if str(b).startswith('<') else s.v(b)}</td></tr>" for a, b in pairs) + "</table>"

    def page(s, title, no, body, extra=""):
        return f"""<!doctype html><meta charset=utf-8><style>{CSS}</style><body class="{s.layout}"><div class=head><h1>Nandihalli Market Yard</h1>
        <h2>{s.lab(title)}</h2><div class=small>Slip no. {no}</div></div>{body}{extra}<div class=foot>Specimen made for testing. Not a real sale.</div>"""

    def weighing(s):
        c, p = s.c, printed(s.c)
        b = s.rows([("Date", c["date"]), ("Lot no.", c["lot"]), ("Farmer", c["farmer"]), ("Village", c["village"]), ("Crop", c["crop"])])
        cells, n = "", p["n"]
        half = (n + 1) // 2
        for i in range(half):
            j = i + half
            first = s.v(kg(c["bags"][i]))
            if s.k.get("struck") == "bag" and i == 1:
                first = f'<span class="struck">{kg(c["bags"][i] + 3)}</span><span class="fix">{kg(c["bags"][i])}</span>'
            cells += f"<tr><td>{i+1}</td><td class=num>{first}</td>" + (f"<td>{j+1}</td><td class=num>{s.v(kg(c['bags'][j]))}</td></tr>" if j < n else "<td></td><td></td></tr>")
        b += f"<table><tr><th>Bag</th><th class=num>kg</th><th>Bag</th><th class=num>kg</th></tr>{cells}</table>"
        b += s.rows([("Bags", n), ("Total weight", kg(p["w_gross"]) + " kg"), ("Empty bags", f"{n} x {c['tare']:g} kg = {kg(p['w_tare'])} kg"),
                     ("Net weight", kg(p["w_net"]) + " kg")], "sum plain")
        return s.page("Weighing slip", "W" + c["lot"][2:] + c["date"][:2], b, "<div class=sign><span>Weighman</span><span>Farmer</span></div>")

    def auction(s):
        c = s.c
        rate = f"Rs {indian(str(c['rate']))} per quintal"
        if s.k.get("struck") == "rate":
            rate = f'<span class="struck">Rs {indian(str(c["rate"] + 30))}</span><span class="fix">{c["rate"]}</span> per quintal'
        b = s.rows([("Date", c["date"]), ("Lot no.", c["lot"]), ("Farmer", c["farmer"]), ("Crop", c["crop"]), ("Bags", len(c["bags"]))])
        b += "<table><tr><th>Bidder</th><th class=num>Bid, Rs per quintal</th></tr>" + "".join(
            f"<tr><td>{s.v(n)}</td><td class=num>{s.v(indian(str(r + (30 if s.k.get('struck') and r == c['rate'] else 0))))}</td></tr>" for n, r in c["bids"]) + "</table>"
        b += s.rows([("Sold to", c["buyer"]), ("Final rate", rate), ("Commission agent", c["agent"])], "sum plain")
        return s.page("Auction slip", "H" + c["lot"][2:] + c["date"][:2], b, "<div class=sign><span>Auction clerk</span><span>Buyer</span></div>")

    def payment(s):
        c, p = s.c, printed(s.c)
        w = f"{p['p_weight']/100:.3f} quintal" if s.k.get("pay_unit") == "quintal" else kg(p["p_weight"]) + " kg"
        r = f"Rs {p['p_rate']/100:.2f} per kg" if s.k.get("rate_unit") == "kg" else f"Rs {indian(str(p['p_rate']))} per quintal"
        b = s.rows([("Date", c["date"]), ("Lot no.", p["p_lot"]), ("Farmer", p["p_farmer"]), ("Buyer", c["buyer"]), ("Commission agent", c["agent"]), ("Crop", c["crop"])])
        b += s.rows([("Net weight", w), ("Rate", r), ("Amount", "Rs " + inr(p["p_gross"]))], "sum plain")
        b += f"<table><tr><th>{'ಕಡಿತ / ' if s.kn else ''}Cuts</th><th class=num>Rs</th></tr>" + "".join(
            f"<tr><td>{s.v(s.lab(n)) if s.hand else html.escape(s.lab(n))}</td><td class=num>{s.v(inr(a))}</td></tr>" for n, a in c["cuts"])
        b += f"<tr><td>{s.lab('Total cuts')}</td><td class=num>{s.v(inr(p['p_cuts']))}</td></tr></table>"
        b += f"<table class=big><tr><td>{s.lab('Net paid to farmer')}</td><td class=num id=net>{s.v('Rs ' + inr(p['p_net']))}</td></tr></table>"
        note = f"<div class=note>{html.escape(s.k['note'])}</div>" if s.k.get("note") else ""
        return s.page("Payment slip", "P" + c["lot"][2:] + c["date"][:2], b, note + "<div class=sign><span>Paid by</span><span>Farmer</span></div>")

    def one_page(s):
        """The whole sale on one sheet, in a format of its own."""
        c, p = s.c, printed(s.c)
        b = "<table class=two><tr>" + "".join(f"<td><b>{s.lab(a)}</b><br>{html.escape(str(v))}</td>" for a, v in (("Lot no.", c["lot"]), ("Date", c["date"]), ("Farmer", c["farmer"]))) + "</tr><tr>" + "".join(
            f"<td><b>{s.lab(a)}</b><br>{html.escape(str(v))}</td>" for a, v in (("Village", c["village"]), ("Crop", c["crop"]), ("Commission agent", c["agent"]))) + "</tr></table>"
        b += "<table><tr><th>बोरी / Bag</th>" + "".join(f"<th class=num>{i+1}</th>" for i in range(p["n"])) + "</tr><tr><td>किलो / kg</td>" + "".join(f"<td class=num>{kg(x)}</td>" for x in c["bags"]) + "</tr></table>"
        b += s.rows([("Total weight", kg(p["w_gross"]) + " kg"), ("Empty bags", kg(p["w_tare"]) + " kg"), ("Net weight", kg(p["w_net"]) + " kg")])
        b += "<table><tr><th>बोली / Bids</th><th class=num>Rs per quintal</th></tr>" + "".join(f"<tr><td>{html.escape(n)}</td><td class=num>{indian(str(r))}</td></tr>" for n, r in c["bids"]) + "</table>"
        b += s.rows([("Sold to", c["buyer"]), ("Rate", f"Rs {indian(str(p['p_rate']))} per quintal"), ("Amount", "Rs " + inr(p["p_gross"]))])
        b += "<table><tr><th>कटौती / Cuts</th><th class=num>Rs</th></tr>" + "".join(f"<tr><td>{s.lab(n)}</td><td class=num>{inr(a)}</td></tr>" for n, a in c["cuts"])
        b += f"<tr><td>{s.lab('Total cuts')}</td><td class=num>{inr(p['p_cuts'])}</td></tr></table>"
        b += f"<table class=big><tr><td>{s.lab('Net paid to farmer')}</td><td class=num>Rs {inr(p['p_net'])}</td></tr></table>"
        return s.page("Sale bill", "B" + c["lot"][2:] + c["date"][:2], b)

    def seed_bill(s):
        c = s.c
        b = s.rows([("Date", c["date"]), ("Customer", c["farmer"]), ("Village", c["village"])])
        b += "<table><tr><th>Item</th><th class=num>Qty</th><th class=num>Rs</th></tr><tr><td>Sunflower seed, 2 kg pack</td><td class=num>3</td><td class=num>2,310.00</td></tr><tr><td>Neem cake, 40 kg</td><td class=num>1</td><td class=num>1,185.00</td></tr></table>"
        b += "<table class=big><tr><td>Bill total</td><td class=num>Rs 3,495.00</td></tr></table>"
        return s.page("Seed and input bill", "SB 0417", b).replace("Nandihalli Market Yard", "Krishi Seva Kendra")


def scan(img, mode, seed):
    rng = np.random.default_rng(seed)
    h, w = img.shape[:2]
    x = img.astype(np.float32)
    if mode == "photo":
        m = np.float32([[rng.uniform(45, 70), rng.uniform(60, 90)], [w - rng.uniform(10, 30), rng.uniform(20, 40)],
                        [w - rng.uniform(60, 90), h - rng.uniform(20, 40)], [rng.uniform(15, 30), h - rng.uniform(70, 100)]])
        M = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), m)
        x = cv2.warpPerspective(x, M, (w, h), borderValue=(92, 108, 120))
        gx = np.linspace(1.0, 0.66, w)[None, :, None]; x *= gx
        x = cv2.GaussianBlur(x, (0, 0), 0.9) + rng.normal(0, 5, x.shape)
        x[..., 0] *= 0.9
    elif mode == "dark":
        x = cv2.warpAffine(x, cv2.getRotationMatrix2D((w / 2, h / 2), 2.4, 0.95), (w, h), borderValue=(40, 48, 56))
        gy = np.linspace(0.62, 0.34, h)[:, None, None]; x = x * gy + rng.normal(0, 7, x.shape); x[..., 0] *= 0.8
        x = cv2.GaussianBlur(x, (0, 0), 1.0)
    elif mode == "chat":
        x = cv2.warpAffine(x, cv2.getRotationMatrix2D((w / 2, h / 2), -1.8, 0.97), (w, h), borderValue=(150, 160, 165))
        sm = cv2.resize(np.clip(x, 0, 255).astype(np.uint8), (620, int(620 * h / w)), interpolation=cv2.INTER_AREA)
        _, j = cv2.imencode(".jpg", sm, [cv2.IMWRITE_JPEG_QUALITY, 28]); sm = cv2.imdecode(j, cv2.IMREAD_COLOR)
        return sm
    elif mode == "copy":
        g = cv2.cvtColor(np.clip(x, 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32)
        g = 118 + g * 0.52
        g = cv2.GaussianBlur(g, (0, 0), 1.0) + rng.normal(0, 9, g.shape)
        for _ in range(3): g[:, int(rng.uniform(60, w - 60))] -= 45
        x = np.repeat(g[..., None], 3, 2)
    else:
        a = rng.uniform(-0.7, 0.7)
        M = cv2.getRotationMatrix2D((w / 2, h / 2), a, 1)
        x = cv2.warpAffine(x, M, (w, h), borderValue=(250, 250, 250)) * 0.985 + rng.normal(0, 2.2, x.shape)
    return np.clip(x, 0, 255).astype(np.uint8)


def blot(img, box, seed):
    rng = np.random.default_rng(seed)
    x, y, w, h = box
    for _ in range(26):
        cx, cy = rng.normal(x + w * .55, w * .2), rng.normal(y + h / 2, h * .16)
        cv2.ellipse(img, (int(cx), int(cy)), (int(rng.uniform(22, 52)), int(rng.uniform(16, 34))), rng.uniform(0, 180), 0, 360, (58, 34, 24), -1, cv2.LINE_AA)
    return img


def build(c, page, outdir):
    k = c["look"]; s = Slip(c, k.get("layout", "A"))
    names = ["o"] if k.get("onepage") else [x for x in k.get("order", "wap") if x not in k.get("drop", "")]
    seed = zlib.crc32(c["id"].encode())
    doc = fitz.open()
    for i, n in enumerate(names):
        h = {"o": s.one_page, "w": s.weighing, "a": s.auction, "p": s.seed_bill if k.get("wrong") else s.payment}[n]()
        page.set_content(h)
        img = cv2.imdecode(np.frombuffer(page.screenshot(), np.uint8), cv2.IMREAD_COLOR)
        if n == "p" and k.get("blot") == "net":
            b = page.locator("#net .v").bounding_box(); z = img.shape[1] / 1000
            img = blot(img, [b[t] * z for t in ("x", "y", "width", "height")], seed)
        img = scan(img, k.get("scan"), seed + i)
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 78])
        pg = doc.new_page(width=595, height=842); pg.insert_image(pg.rect, stream=buf.tobytes())
    doc.set_metadata({"title": f"Specimen slips {c['id']}"})
    path = os.path.join(outdir, f"{c['id']}.pdf"); doc.save(path, deflate=True)
    return path


if __name__ == "__main__":
    want = set(sys.argv[1:])
    with sync_playwright() as p:
        b = p.chromium.launch(); page = b.new_page(viewport=dict(width=1000, height=1414), device_scale_factor=1.24)
        for group, d in ((MAIN, "cases/slips"), (DEV, "cases/dev"), (HARD, "cases/hard")):
            out = os.path.join(HERE, d); os.makedirs(out, exist_ok=True)
            for c in group:
                if not want or c["id"] in want: build(c, page, out)
        b.close()
