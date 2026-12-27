"""City transport: Helsinki's two kinds of tram, the Dubai Metro, and one bus per city in its own colours. Called from helsinki.py, build_landmarks.py and build_models.py.
Vehicles point along +x and stand at z = 0. `stock` in trains.py makes a version with white lamps (`_h`), one with red ones (`_t`) and a simple twin of each."""
from trains import *
TGREEN = mat((.010, .125, .040), .3); TYEL = mat((.70, .33, .022), .35); TWHITE = mat((.72, .73, .72), .3); TGREY = mat((.20, .205, .21), .4); SILVER = mat((.50, .51, .52), .35); BLUE = mat((.02, .22, .56), .3); ORANGE = mat((.95, .45, .05), .4, SIGN)

def span(L, a, b, doors, dw):
    """Doors, and windows that fill the whole length between them."""
    out = [(d-dw/2, d+dw/2, 'd') for d in doors]; edge = [a, *[e for d in sorted(doors) for e in (d-dw/2-.09, d+dw/2+.09)], b]
    for x0, x1 in zip(edge[::2], edge[1::2]):
        n = max(1, round((x1-x0)/1.4)); w = (x1-x0-.09*(n-1))/n
        if x1-x0 > .5: out += [(x0+i*(w+.09), x0+i*(w+.09)+w, 'w') for i in range(n)]
    return sorted(out)
ROOMY = [mat(c, .3, SIGN) for c in ((.046, .035, .021), (.039, .030, .018), (.054, .041, .024))]       # lit saloons, all windows alike
def tram(name, L, La, Lb, livery, face):
    """A low-floor tram: narrow, close to the street, windows almost all the way round and its machinery on the roof."""
    H = [(1.12, .14), (1.18, .40), (1.20, .72), (1.20, 1.02), (1.20, 2.28), (1.19, 2.52), (1.17, 2.74), (1.08, 2.98), (.84, 3.20), (.44, 3.30), (.02, 3.32)]
    def side(cab):
        def f(x, j, q):
            if q and q[2] == 'd' and 1 <= j <= 4: return INK if j == 1 or j == 4 else ROOMY[1] if j == 3 else GLASS_
            if cab and 1 <= j <= 4 and x > La/2-2.2: return (GLASS_ if j == 3 and x < La/2-.9 else livery(x, j, True))
            return livery(x, j, False)
        return f
    def bend(u, x, y, z): t = max(0, (z-1.0)/2.3); return (x-u*(1.05*t**1.25+.22*max(0, (.7-z)/.6)**2), y*(1-.20*u**2.6), z-.07*u*u*(z > 2.9))
    def top(o, lo): o.block(-La/2+.5, La/2-2.3, -.92, .92, 3.05, 3.56, SILVER); None if lo else [o.block(-La/2+.8+i*1.3, -La/2+1.7+i*1.3, -.7, .7, 3.56, 3.62, ROOF) for i in range(int((La-3.4)/1.3))]
    def mid(o, lo): o.block(-Lb/2+.4, Lb/2-.4, -.92, .92, 3.05, 3.50, SILVER); None if lo else panto(o, 0, 3.45, reach=5.62)
    lay = lambda l, a, b, d: span(l, a, b, d, 1.3)
    stock(name+'A', La, H, True, lay(La, -La/2+.35, La/2-2.3, (-La/2+2.6,) if La < 9 else (-La/2+2.4, La/2-3.2)), (3,), side(True), 1.5, bend, face, top, (-La*.24, La*.20), gang=1.02, lit=ROOMY)
    stock(name+'B', Lb, H, False, lay(Lb, -Lb/2+.35, Lb/2-.35, (0,) if Lb < 8 else (-1.9, 1.9)), (3,), side(False), extra=mid, bogies=(-Lb*.12, Lb*.12) if Lb < 8 else (-Lb*.26, Lb*.26), gang=1.02, lit=ROOMY)
def trams():
    # Artic, 27.6 m in three bodies: green below, a yellow band above the windows
    C = [SKIRT, TGREEN, TGREEN, INK, INK, TYEL, SILVER, SILVER, ROOF, ROOF]
    def face(f, j, L_): a = abs(f); return INK if j == 0 else TGREEN if j == 1 else (L_ if a > .5 else INK) if j == 2 else (GLASS_ if a < .75 else INK) if j in (3, 4) else (ORANGE if a < .4 else INK) if j == 5 else SILVER
    tram('artic', 27.6, 9.4, 8.8, lambda x, j, cab: C[j], face)
    # the longer ones since 2024, 34.5 m in five bodies: white ends, dark glass, a thin yellow line
    D = [SKIRT, TGREEN, TGREEN, INK, INK, INK, TYEL, TGREY, TGREY, ROOF]
    def face2(f, j, L_): a = abs(f); return TWHITE if j in (0, 1) else (L_ if a > .5 else TGREY) if j == 2 else (GLASS_ if a < .75 else INK) if j in (3, 4) else (ORANGE if a < .4 else INK) if j == 5 else TGREY
    tram('x54', 34.5, 8.1, 6.1, lambda x, j, cab: TWHITE if cab and j < 7 else D[j], face2)

def metro():
    """Dubai Metro: silver with a blue sweep, five cars, 87 m, nobody at the wheel."""
    H = [(1.22, .30), (1.34, .55), (1.36, 1.00), (1.36, 1.55), (1.36, 2.55), (1.35, 2.85), (1.28, 3.20), (1.05, 3.50), (.6, 3.64), (.02, 3.67)]; C = [SKIRT, SILVER, SILVER, INK, BLUE, BLUE, SILVER, ROOF, ROOF]
    def livery(x, j, q): return (GLASS_ if j == 3 else BLUE) if q and q[2] == 'd' and 1 <= j <= 4 else C[j]
    side = lambda x, j, q: BLUE if x > 5.6 and 1 <= j <= 5 and not (j == 3 and x < 7) else livery(x, j, q)
    def bend(u, x, y, z): t = max(0, (z-1.1)/2.5); return (x-u*(1.5*t**1.3+.3*max(0, (1.0-z)/.7)**2), y*(1-.22*u**2.4), z-.12*u*u*(z > 3))
    def front(f, j, L_): a = abs(f); return SKIRT if j == 0 else SILVER if j == 1 else (L_ if .3 < a < .8 else BLUE) if j == 2 else (GLASS_ if a < .75 else SILVER) if j in (3, 4, 5) else SILVER
    ac = lambda o, lo: [o.block(x-1.6, x+1.6, -.85, .85, 3.5, 3.84, LGREY) for x in ((-4, 3) if not lo else (-.5,))]
    lay = lambda a, b, d: span(17.4, a, b, d, 1.4)
    stock('metroA', 17.4, H, True, lay(-8.4, 5.4, (-5.4, .2, 4.4)), (3,), side, 2.4, bend, front, ac, lit=ROOMY); stock('metroB', 17.4, H, False, lay(-8.4, 8.4, (-5.6, 0, 5.6)), (3,), livery, extra=ac, lit=ROOMY)

BUSES = dict(   # skirt, side below and beside the windows, band above them, front, rear; doors on the left where traffic keeps left
    nyc=((.012, .055, .20), (.012, .055, .20), (.012, .055, .20), (.012, .055, .20), (.62, .40, .03)), paris=((.10, .36, .28), (.10, .36, .28), (.68, .70, .67), (.68, .70, .67), (.10, .36, .28)),
    tokyo=((.20, .42, .06), (.72, .70, .52), (.72, .70, .52), (.72, .70, .52), (.20, .42, .06)), dubai=((.42, .015, .02), (.66, .67, .68), (.42, .015, .02), (.42, .015, .02), (.42, .015, .02)), helsinki=((.005, .16, .47), (.005, .16, .47), (.70, .72, .74), (.005, .16, .47), (.005, .16, .47)))
def bus(city):
    L = 12.2; low, side, band, fr, rear = [mat(c, .3) for c in BUSES[city]]; left_door = city == 'tokyo'
    H = [(1.17, .26), (1.26, .42), (1.275, .78), (1.275, 1.10), (1.275, 2.32), (1.265, 2.60), (1.20, 2.86), (1.02, 3.02), (.5, 3.08), (.02, 3.09)]; C = [SKIRT, low, side, INK, band, band, TWHITE, TWHITE, TWHITE]
    for lo in (False, True):
        o = K(); doors = span(L, -L/2+.5, L/2-.4, (L/2-1.15, .2), 1.25); plain = span(L, -L/2+.5, L/2-1.4, (), 1.25); k = random.Random(city)
        glow = {q: k.choice(ROOMY) for q in doors+plain}; at = lambda lay, x: next((q for q in lay if q[0] <= x < q[1]), None)
        def paint(x, j, left):
            if lo: return DIM if j == 3 and abs(x) < L/2-.6 else rear if x < -L/2+1.6 and 1 <= j <= 5 else C[j]
            q = at(doors if left == left_door else plain, x)
            if q and q[2] == 'd' and 1 <= j <= 3: return GLASS_ if j < 3 else ROOMY[1]
            return glow[q] if q and j == 3 else rear if x < -L/2+1.6 and 1 <= j <= 5 and j != 3 else C[j]
        def bend(u, x, y, z): t = max(0, (z-1.0)/2.0); return (x-u*.42*t**1.6, y*(1-.09*u**2.5), z-.05*u*u*(z > 2.9))
        def front(f, j): a = abs(f); return SKIRT if j == 0 else (HL if a > .5 else fr) if j == 1 else fr if j == 2 else GLASS_ if j == 3 and a < .9 else (ORANGE if a < .5 else INK) if j == 4 else TWHITE if j > 5 else fr
        shell(o, L, H, [] if lo else [e for q in doors+plain for e in q[:2]], paint, .7, bend, front, (-1, -.72, -.36, 0, .36, .72, 1))
        x = -L/2-.02; o.block(x, x+.03, -1.16, 1.16, .45, 2.8, rear); o.block(x-.02, x, -1.0, 1.0, 1.75, 2.5, GLASS_)
        for s in (-1, 1): o.block(x-.04, x, s*1.02-.12, s*1.02+.12, .85, 1.35, TL)
        for wx in (3.45, -2.75):
            for s in (-1, 1): o.tube((wx, s*.98, .49), (wx, s*1.285, .49), .56, .56, INK, 8 if lo else 16); None if lo else o.tube((wx, s*1.0, .49), (wx, s*1.295, .49), .27, .27, LGREY, 10)
        if not lo:
            o.block(-4.6, -1.6, -.85, .85, 3.03, 3.28, TWHITE); o.block(.6, 3.2, -.8, .8, 3.03, 3.22, TWHITE)
            for s in (-1, 1): o.tube((L/2-.1, s*1.2, 2.45), (L/2+.28, s*1.42, 2.3), .025, .025, INK, 4); o.block(L/2+.2, L/2+.3, s*1.42-.11, s*1.42+.11, 1.85, 2.32, INK)
        o.finish('bus'+('lo' if lo else ''))
ALL = [trams]
