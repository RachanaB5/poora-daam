"""A small stand in for the Playground's formula language, so the rules can be tested here without credits."""
import re


def b(fn):  # apply over lists the way the Playground does
    def g(*a):
        n = next((len(x) for x in a if isinstance(x, list)), None)
        if n is None: return fn(*a)
        return [fn(*[x[i] if isinstance(x, list) else x for x in a]) for i in range(n)]
    return g


def bad(x): return x is None
num = lambda fn: b(lambda x, y: None if bad(x) or bad(y) else fn(x, y))
flat = lambda a: [y for x in a for y in (x if isinstance(x, list) else [x]) if y is not None]
F = dict(
    has=lambda t, *w: b(lambda s: s is not None and any(k and str(k).lower() in str(s).lower() for k in w))(t),
    count=lambda *a: len(flat(a)), howmany=lambda *a: sum(1 for x in flat(a) if x), sum=lambda *a: sum(flat(a)),
    max=lambda *a: max(flat(a), default=None), min=lambda *a: min(flat(a), default=None), abs=b(lambda x: None if x is None else abs(x)),
    pick=lambda v, m: [x for x, k in zip(v, m) if k], first=lambda v: next((x for x in v if x is not None), None),
    len=b(lambda s: len(str(s or ""))), upper=b(lambda s: None if s is None else str(s).upper()))
F.update(round=b(lambda x, d=0: None if x is None else float(f"{x + (1e-9 if x > 0 else -1e-9):.{int(d)}f}")),
         any=lambda *a: any(flat(a)), all=lambda *a: all(flat(a)))
F["mid"] = b(lambda s, i, n: None if s is None else str(s)[int(i) - 1:int(i) - 1 + int(n)])
F["not"] = b(lambda x: not x)
F["if"] = lambda c, x, y: x if c else y
TOK = re.compile(r'\s*("(?:[^"])*"|\d+\.\d+|\d+|[A-Za-z_]\w*(?:\[(?:\*|\d+)\]|\.\w+)*|&&|\|\||[<>=!]=|[-+*/()<>,])')
PREC = [("||",), ("&&",), ("==", "!="), ("<", ">", "<=", ">="), ("+", "-"), ("*", "/")]
OPS = {"||": b(lambda x, y: bool(x) or bool(y)), "&&": b(lambda x, y: bool(x) and bool(y)), "==": b(lambda x, y: x == y), "!=": b(lambda x, y: x != y),
       "<": num(lambda x, y: x < y), ">": num(lambda x, y: x > y), "<=": num(lambda x, y: x <= y), ">=": num(lambda x, y: x >= y),
       "+": num(lambda x, y: x + y), "-": num(lambda x, y: x - y), "*": num(lambda x, y: x * y), "/": num(lambda x, y: x / y)}


def look(path, env):
    m = re.match(r"(\w+)\.(\w+)(?:\[(\*|\d+)\](?:\.(\w+))?)?$", path)
    if not m: return {"true": True, "false": False}[path]
    v = env[m[1]].get(m[2])
    if m[3] is None: return v
    v = v or []
    if m[3] == "*": return [r.get(m[4]) for r in v]
    i = int(m[3]); return v[i].get(m[4]) if i < len(v) else None


def run(src, env):
    t, pos = [], 0
    src = src.strip()
    while pos < len(src):
        m = TOK.match(src, pos)
        if not m: raise SyntaxError(src[pos:pos + 40])
        t.append(m[1]); pos = m.end()
    i = 0

    def level(n):
        nonlocal i
        if n == len(PREC): return atom()
        x = level(n + 1)
        while i < len(t) and t[i] in PREC[n]:
            o = t[i]; i += 1; x = OPS[o](x, level(n + 1))
        return x

    def atom():
        nonlocal i
        k = t[i]; i += 1
        if k == "(": x = level(0); i += 1; return x
        if k == "-": return OPS["-"](0, atom())
        if k[0] == '"': return k[1:-1]
        if k[0].isdigit(): return float(k)
        if i < len(t) and t[i] == "(":
            i += 1; a = []
            while t[i] != ")":
                a.append(level(0))
                if t[i] == ",": i += 1
            i += 1; return F[k](*a)
        return look(k, env)
    return level(0)
