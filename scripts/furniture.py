"""Small things on the pavement, per city: hydrants, bins, benches, post boxes, ways down to the metro, advertising columns, posters, bicycle docks, vending machines, food carts, fire escapes and the sheds New York puts over its pavements.
+x is the side they show to the street, z up. Called from build_landmarks.py; scripts/kerbside.py says where they stand, src/props.ts draws them.
To look at them: $BLENDER --background --python scripts/furniture.py -- <city> out.png"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helsinki import *
from trains import words
JP, MO, FR, WS, AR, PL = 'NotoSansJP-Heavy.ttf', 'Montserrat-Heavy.ttf', 'Fredoka-Heavy.ttf', 'WorkSans-Heavy.ttf', 'Archivo.ttf', 'PlayfairDisplaySC-Black.ttf'
BK = mat((.02, .02, .022), .5); ST = mat((.42, .43, .44), .35, METAL); WH = mat((.66, .66, .64), .5); WOOD = mat((.26, .15, .07), .7); CONC = mat((.40, .39, .37), .9); lit = lambda c, k=1.: mat(tuple(v*k for v in c), .5, SIGN)
def sign(o, text, font, h, x, y, z, m, stretch=1.): words(o, text, font, h, lambda u, v: (x, y+u, z+v), m, stretch)      # reads from +x
def back(o, text, font, h, x, y, z, m): words(o, text, font, h, lambda u, v: (x, y-u, z+v), m)
def ring(o, x, y, z, r, m, t=.02, n=10):
    P = [(x+r*math.cos(tau*i/n), y, z+r*math.sin(tau*i/n)) for i in range(n)]
    for a, b in zip(P, P[1:]+P[:1]): o.tube(a, b, t, t, m, 4, False)
def bike(o, m, y, lo):
    a, b, z = -.52, .52, .33
    for x in (a, b): ring(o, x, y, z, .31, BK, .022, 6 if lo else 11)
    for p, q in (((a, z), (-.12, .30)), ((-.12, .30), (.40, .78)), ((-.12, .30), (-.24, .84)), ((b, z), (.38, .92)), ((-.2, .72), (.40, .80))): o.tube((p[0], y, p[1]), (q[0], y, q[1]), .032, .032, m, 4 if lo else 6, False)
    o.block(-.36, -.12, y-.07, y+.07, .84, .90, BK, BK); o.tube((.36, y-.25, .98), (.36, y+.25, .98), .015, .015, BK, 4, False); o.block(.44, .72, y-.14, y+.14, .78, .98, m, BK); o.block(-.78, -.26, y-.05, y+.05, .66, .68, m, m)
def hydrant(o, city):
    m, c = {'nyc': (mat((.03, .03, .032), .45), mat((.45, .46, .46), .4)), 'paris': (mat((.42, .02, .015), .4),)*2}.get(city, (mat((.45, .03, .02), .4), mat((.6, .55, .1), .4)))
    o.rev([(.17, 0), (.17, .05), (.11, .08), (.10, .50), (.14, .53), (.14, .58)], m, 12); o.rev([(.13, .58), (.11, .68), (.05, .75), (.03, .80), (0, .80)], c, 12)
    for s in (-1, 1): o.tube((0, 0, .42), (0, s*.19, .42), .055, .055, c, 8)
    o.tube((0, 0, .38), (.2, 0, .38), .075, .075, c, 8)
def bin(o, city):
    if city == 'nyc':
        g = mat((.02, .10, .05), .6, METAL)
        for i in range(20): a = tau*i/20; o.block(*sorted((.27*math.cos(a)-.012, .27*math.cos(a)+.012)), .27*math.sin(a)-.012, .27*math.sin(a)+.012, .03, .86, g)
        for z in (.05, .3, .58, .84): o.rev([(.285, z), (.285, z+.035)], g, 16)
        o.rev([(.24, .06), (.25, .74), (.1, .78), (0, .76)], mat((.05, .05, .055), .8), 10)
    elif city == 'paris':
        g = mat((.10, .16, .13), .5); o.tube((0, 0, 0), (0, 0, 1.15), .04, .035, g, 8); o.rev([(.25, 1.0), (.27, 1.0), (.27, 1.05), (.25, 1.05)], g, 14); o.rev([(.24, 1.0), (.23, .55), (.15, .35), (0, .33)], mat((.30, .42, .34), .35), 12)
    else:
        g = {'helsinki': mat((.05, .13, .09), .5), 'dubai': mat((.50, .50, .50), .3, METAL)}.get(city, mat((.25, .26, .27), .5)); o.rev([(.2, .08), (.24, .12), (.24, .85), (.2, .98), (.08, 1.02), (0, 1.02)], g, 14); o.tube((0, 0, 0), (0, 0, .1), .06, .06, BK, 6); o.block(.16, .25, -.12, .12, .7, .84, BK, BK)
def bench(o, city):
    w, f = {'paris': (mat((.03, .11, .06), .5), mat((.02, .06, .035), .5)), 'nyc': (WOOD, CONC), 'tokyo': (WOOD, ST), 'dubai': (mat((.34, .2, .1), .6), ST), 'helsinki': (mat((.03, .10, .06), .5), BK)}[city]
    for y in (-.75, .75): o.block(-.24, .22, y-.04, y+.04, 0, .42, f, f); o.block(-.28, -.22, y-.04, y+.04, .42, .86, f, f)
    for i in range(4): x = -.2+i*.12; o.block(x, x+.09, -.95, .95, .42, .46, w, w)
    for i in range(3): z = .54+i*.12; o.block(-.27, -.235, -.95, .95, z, z+.09, w, w)
    if city == 'paris':      # the double benches of the boulevards
        for i in range(4): x = -.42-i*.12; o.block(x, x+.09, -.95, .95, .42, .46, w, w)
        for y in (-.75, .75): o.block(-.78, -.28, y-.04, y+.04, 0, .42, f, f)
def postbox(o, city):
    if city == 'nyc':
        b = mat((.012, .045, .20), .4); [o.block(x-.03, x+.03, y-.03, y+.03, 0, .22, b, b) for x in (-.22, .22) for y in (-.22, .22)]; n = 8; P = [(-.27, .2), (.27, .2), (.27, 1.02)]+[(.27*math.cos(math.pi*i/n), 1.02+.24*math.sin(math.pi*i/n)) for i in range(1, n)]+[(-.27, 1.02)]
        for s in (-1, 1): q = [(x, s*.27, z) for x, z in P]; o.poly(q if s < 0 else q[::-1], b)
        for a, c in zip(P, P[1:]+P[:1]): o.poly([(a[0], -.27, a[1]), (a[0], .27, a[1]), (c[0], .27, c[1]), (c[0], -.27, c[1])], b)
        sign(o, 'U.S. MAIL', AR, .07, .276, 0, .8, WH); o.block(.24, .30, -.2, .2, 1.0, 1.05, ST, ST)
    elif city == 'tokyo': r = mat((.50, .012, .01), .35); o.block(-.2, .2, -.22, .22, .45, 1.32, r, r); o.block(-.12, .12, -.12, .12, 0, .45, BK, BK); o.block(.2, .22, -.17, .17, 1.08, 1.16, BK, BK); sign(o, '〒', JP, .13, .206, 0, .8, WH)
    elif city == 'paris': y = mat((.78, .50, .01), .4); o.block(-.18, .18, -.3, .3, .55, 1.35, y, y); o.block(-.1, .1, -.2, .2, 0, .55, y, y); o.block(.18, .2, -.24, .24, 1.12, 1.18, BK, BK); sign(o, 'LA POSTE', MO, .075, .186, 0, .92, mat((.012, .04, .2), .4))
    else: y = mat((.80, .24, .01), .4) if city == 'helsinki' else mat((.5, .02, .02), .4); o.block(-.17, .17, -.24, .24, .7, 1.4, y, y); o.tube((0, 0, 0), (0, 0, .7), .04, .04, BK, 6); o.block(.17, .19, -.18, .18, 1.2, 1.26, BK, BK); sign(o, 'POSTI' if city == 'helsinki' else 'POST', MO, .09, .176, 0, .95, WH)
def subway(o, city, lo):
    if city in ('nyc', 'paris', 'tokyo'):      # stairs going down away from +x, with a railing round three sides
        g = {'nyc': mat((.015, .09, .05), .5), 'paris': mat((.05, .16, .10), .45), 'tokyo': mat((.35, .36, .37), .3, METAL)}[city]; W_ = 1.15
        o.poly([(1.4, -W_, .08), (1.4, W_, .08), (-2.4, W_, .08), (-2.4, -W_, .08)], lit((.004, .004, .004)))      # lit surfaces, so that no snow settles down there
        for i in range(8): x = 1.3-i*.32; k = .10*(1-i/8); s = lit((k, k*.86, k*.68)); o.poly([(x, -W_, .09), (x, W_, .09), (x-.26, W_, .09), (x-.26, -W_, .09)], s)
        for s in (-1, 1): o.block(-2.4, 1.4, *sorted((s*W_, s*(W_+.12))), 0, .18, CONC, CONC); o.tube((-2.4, s*(W_+.06), 1.1), (1.4, s*(W_+.06), 1.1), .035, .035, g, 5, False); o.tube((-2.4, s*(W_+.06), .3), (1.4, s*(W_+.06), .3), .02, .02, g, 4, False)
        o.block(-2.52, -2.4, -W_-.12, W_+.12, 0, .18, CONC, CONC); o.tube((-2.46, -W_, 1.1), (-2.46, W_, 1.1), .035, .035, g, 5, False)
        for i in range(0, 20, 3 if lo else 1): x = -2.4+i*.2; [o.tube((x, s*(W_+.06), .18), (x, s*(W_+.06), 1.1), .014, .014, g, 4, False) for s in (-1, 1)]
        for i in range(0, 12, 3 if lo else 1): y = -W_+i*.21; o.tube((-2.46, y, .18), (-2.46, y, 1.1), .014, .014, g, 4, False)
    if city == 'nyc':
        for s in (-1, 1): o.tube((1.4, s*1.21, 0), (1.4, s*1.21, 2.5), .06, .045, g, 8); o.rev([(0, 2.5), (.12, 2.55), (.17, 2.67), (.16, 2.72)], lit((.75, .72, .62), .55), 12, (1.4, s*1.21)); o.rev([(.16, 2.72), (.12, 2.82), (0, 2.86)], lit((.02, .55, .16), .7), 12, (1.4, s*1.21))
        o.block(-2.56, -2.53, -1.0, 1.0, 1.25, 1.62, BK, BK); [o.tube((-2.5, s*.8, 1.1), (-2.5, s*.8, 1.6), .02, .02, BK, 4) for s in (-1, 1)]; back(o, 'Subway', WS, .2, -2.57, .28, 1.35, WH); o.rev([(0, 0), (.13, 0), (.13, .02), (0, .02)], mat((.6, .04, .03), .4), 12)
    elif city == 'paris':      # Guimard's entrance: two stems with red lamps and the name between them
        for s in (-1, 1):
            P = [(1.4, 1.21, 0), (1.4, 1.22, 1.4), (1.42, 1.30, 2.5), (1.55, 1.25, 3.4), (1.85, 1.0, 3.95), (2.05, .82, 3.85)]
            for a, b in zip(P, P[1:]): o.tube((a[0], s*a[1], a[2]), (b[0], s*b[1], b[2]), .09-.01*P.index(a), .08-.01*P.index(a), g, 7)
            o.rev([(0, 3.5), (.10, 3.56), (.13, 3.68), (.08, 3.82), (0, 3.86)], lit((1, .22, .04), .8), 10, (2.05, s*.82))
        o.block(1.38, 1.44, -1.15, 1.15, 2.45, 3.0, mat((.62, .52, .22), .5), g); sign(o, 'MÉTROPOLITAIN', PL, .2, 1.45, 0, 2.63, mat((.03, .12, .07), .5), .92); back(o, 'MÉTROPOLITAIN', PL, .2, 1.37, 0, 2.63, mat((.03, .12, .07), .5))
    elif city == 'tokyo':
        for x in (-2.3, 1.2): [o.tube((x, s*1.1, 0), (x, s*1.1, 2.7), .05, .05, ST, 6) for s in (-1, 1)]
        o.block(-2.6, 1.7, -1.4, 1.4, 2.7, 2.85, ST, ST); o.block(1.7, 1.74, -1.3, 1.3, 2.35, 2.85, lit((.02, .12, .48), .8), BK); sign(o, '地下鉄 Subway', JP, .22, 1.745, 0, 2.5, lit((.9, .9, .9), .8)); o.block(-2.5, 1.5, -.1, .1, 2.66, 2.7, lit((1, .95, .85)), BK)
    elif city == 'helsinki': o.tube((0, 0, 0), (0, 0, 3.4), .06, .05, ST, 8); [o.block(*sorted((s*.06, s*.09)), -.42, .42, 2.7, 3.5, lit((.95, .22, .01), .75), BK) for s in (-1, 1)]; sign(o, 'M', AR, .5, .095, 0, 2.86, lit((.9, .9, .9), .9)); back(o, 'M', AR, .5, -.095, 0, 2.86, lit((.9, .9, .9), .9))
    else: o.tube((0, 0, 0), (0, 0, 4), .08, .06, ST, 8); [o.block(*sorted((s*.06, s*.1)), -.5, .5, 3.0, 4.0, lit((.02, .10, .42), .8), BK) for s in (-1, 1)]; sign(o, 'M', AR, .6, .105, 0, 3.2, lit((.9, .9, .9)))
ART = [((.55, .05, .06), (.85, .75, .5), 'CARMEN'), ((.03, .10, .22), (.8, .82, .85), 'MONET'), ((.75, .55, .06), (.05, .05, .06), 'JAZZ'), ((.06, .22, .16), (.85, .8, .7), 'OPÉRA'), ((.52, .20, .32), (.9, .85, .8), 'CIRQUE'), ((.10, .10, .11), (.85, .2, .1), 'CINÉMA')]
def art(o, at, w, h, k, city, glow=.55):
    """One poster, drawn with at(u, v): a ground, a picture of simple shapes and a word."""
    r = random.Random(k); g, c, t = ART[k % len(ART)]; t = {'helsinki': ['OOPPERA', 'ATENEUM', 'JAZZ', 'KIASMA', 'SIRKUS', 'FINNKINO'], 'nyc': ['CARMEN', 'MoMA', 'JAZZ', 'BROADWAY', 'CIRCUS', 'CINEMA'], 'dubai': ['OPERA', 'EXPO', 'JAZZ', 'DESERT', 'CIRCUS', 'CINEMA'], 'tokyo': ['歌舞伎', '美術展', 'JAZZ', '映画祭', '花火', '相撲']}.get(city, [a[2] for a in ART])[k % 6]
    q = lambda u0, u1, v0, v1, m, e: o.poly([at(u0, v0, e), at(u1, v0, e), at(u1, v1, e), at(u0, v1, e)], m); q(-w/2, w/2, 0, h, lit(g, glow), 0)
    for i in range(3): R_ = r.uniform(.16, .34)*w; cx, cy = r.uniform(-.2, .2)*w, h*r.uniform(.45, .75); n = r.choice((4, 14, 14)); m = lit(tuple(min(.95, v*r.uniform(.6, 1.3)+.03) for v in (c if i % 2 == 0 else [g[1], g[2], g[0]])), glow); o.poly([at(cx+R_*math.cos(tau*j/n+.4), cy+R_*math.sin(tau*j/n+.4), .004+.003*i) for j in range(n)], m)
    words(o, t, JP if not t.isascii() and city == 'tokyo' else MO, h*.085, lambda u, v: at(u, h*.12+v, .012), lit(c, glow))
def column(o, city, lo):
    g = mat((.025, .085, .05), .45) if city == 'paris' else mat((.30, .31, .31), .5); R_ = .62; o.rev([(.74, 0), (.74, .18), (R_, .3), (R_, 3.0), (.78, 3.1), (.78, 3.28)], g, 20)
    if city == 'paris': o.rev([(.74, 3.28), (.68, 3.5), (.42, 3.85), (.14, 4.05), (.10, 4.2), (.05, 4.42), (0, 4.5)], g, 20)
    else: o.rev([(.70, 3.28), (.5, 3.4), (0, 3.45)], g, 20)
    for k in range(4):
        a0 = tau*k/4
        def at(u, v, e): a = a0+u/(R_+.02); r = R_+.02+e; return (r*math.cos(a), r*math.sin(a), .62+v)
        # a curved poster: slices for the ground, the picture on top
        for i in range(5): u0, u1 = -.42+.168*i, -.42+.168*(i+1); o.poly([at(u0, 0, 0), at(u1, 0, 0), at(u1, 2.1, 0), at(u0, 2.1, 0)], lit(ART[(k+1) % 6][0], .4))
        if not lo: art(o, lambda u, v, e: at(u, v, e+.016), .78, 2.05, k+1, city, .4)
def poster(o, city, lo):
    f = mat((.10, .11, .115), .35, METAL); o.block(-.11, .11, -.68, .68, .55, 2.55, f, f); o.block(-.08, .08, -.25, .25, 0, .55, f, f)
    for s in (-1, 1): art(o, lambda u, v, e, s=s: (s*(.114+e), s*u, .66+v), 1.18, 1.76, 2 if s > 0 else 4, city, .75)
BIKE = dict(nyc=((.012, .10, .42), 'citi bike'), paris=((.10, .42, .20), 'vélib'), tokyo=((.62, .03, .04), 'docomo'), helsinki=((.85, .62, .01), 'city bike'), dubai=((.04, .30, .62), 'careem'))
def docks(o, city, lo):
    c, t = BIKE[city]; m = mat(c, .35); r = random.Random(3)
    for i in range(8):
        y = -2.8+i*.8; o.block(.62, .78, y-.07, y+.07, 0, .78, ST, m)
        if r.random() < .75: bike(o, m if city != 'paris' or i % 3 else mat((.02, .28, .50), .35), y, lo)
    o.block(.55, .85, -3.2, 3.2, 0, .035, mat((.12, .12, .125), .6), mat((.12, .12, .125), .6)); o.block(.6, .85, -3.75, -3.35, 0, 1.9, m, m); o.block(.85, .86, -3.7, -3.4, 1.1, 1.5, lit((.5, .6, .7), .6), BK); sign(o, t, FR, .075, .862, -3.55, 1.66, WH)
def vending(o, city, lo):
    r = random.Random(9)
    for i, c in enumerate(((.52, .015, .015), (.02, .09, .38), (.62, .63, .63))[:3 if city == 'tokyo' else 1]):
        y = -1.1+i*1.08; m = mat(c, .3); o.block(-.36, .36, y-.5, y+.5, .06, 1.85, m, m); o.block(.361, .372, y-.42, y+.42, .82, 1.72, lit((.82, .88, .95), .42), BK); o.block(.36, .375, y-.42, y+.30, .28, .5, BK, BK); o.block(.36, .38, y+.33, y+.45, .5, .78, lit((.3, .55, .8), .3), BK)
        if lo: continue
        for a in range(3):
            for b in range(8):
                col = r.choice([(.6, .05, .04), (.05, .25, .1), (.75, .6, .1), (.1, .2, .5), (.35, .18, .06), (.7, .7, .7), (.75, .35, .05)]); u, z = y-.37+b*.106, .9+a*.28; o.block(.372, .40, u-.034, u+.034, z, z+.17, lit(col, .5), BK); o.block(.372, .38, u-.03, u+.03, z-.05, z-.02, lit((.1, .7, .3) if r.random() < .8 else (.8, .1, .05), .5), BK)
def cart(o, city, lo):
    """A steel cart with hot food under two umbrellas."""
    o.block(-.55, .55, -1.15, 1.15, .42, 1.05, ST, ST); o.block(-.5, .5, -1.1, 1.1, 1.05, 1.09, ST, ST); [o.tube((-.25, y, .3), (-.25+.5, y, .3), .3, .3, BK, 12) for y in (-.7, .7)]; o.block(.55, .57, -1.1, 1.1, .5, .98, mat((.70, .46, .02), .5), ST); sign(o, 'HOT DOGS · GYRO · HALAL', AR, .10, .575, 0, .72, mat((.5, .02, .02), .5)); o.block(-.2, .45, -.95, .3, 1.09, 1.42, mat((.06, .065, .07), .1, GLASS), ST)
    for y, (c1, c2) in ((-.55, ((.62, .42, .02), (.03, .10, .35))), (.75, ((.55, .03, .03), (.65, .63, .58)))):
        o.tube((-.1, y, 1.05), (-.1, y, 2.55), .02, .02, ST, 6)
        for i in range(8): a, b = tau*i/8, tau*(i+1)/8; m = mat(c1 if i % 2 else c2, .8); R_ = 1.05; o.poly([(-.1, y, 2.62), (-.1+R_*math.cos(a), y+R_*math.sin(a), 2.22), (-.1+R_*math.cos(b), y+R_*math.sin(b), 2.22)], m); o.poly([(-.1+R_*math.cos(a), y+R_*math.sin(a), 2.22), (-.1+R_*math.cos(a), y+R_*math.sin(a), 2.08), (-.1+R_*math.cos(b), y+R_*math.sin(b), 2.08), (-.1+R_*math.cos(b), y+R_*math.sin(b), 2.22)], m)
    for y in (-.8, 0, .8): o.block(-.05, .05, y-.05, y+.05, 1.98, 2.08, lit((1, .75, .4), 1.2), BK)
    [o.block(.35, .5, -.9+i*.14, -.82+i*.14, 1.42, 1.60, mat(((.6, .04, .03), (.75, .5, .03), (.5, .5, .5))[i % 3], .4), BK) for i in range(6)]
def foodtruck(o, city, lo):
    m = mat((.05, .32, .34), .35); y1 = 1.15; o.block(-3.2, 2.0, -y1, y1, .5, 3.0, m, WH); o.block(2.0, 3.0, -1.05, 1.05, .5, 1.5, m, m); o.block(2.0, 2.5, -1.05, 1.05, 1.5, 2.6, GLS, m); o.block(-2.4, .9, -y1-.01, -y1+.02, 1.35, 2.35, lit((1, .72, .40), .55), BK); o.block(-2.5, 1.0, -y1-.35, -y1, 1.28, 1.34, ST, ST)
    o.poly([(-2.5, -y1, 2.75), (1.0, -y1, 2.75), (1.0, -y1-1.1, 2.45), (-2.5, -y1-1.1, 2.45)], mat((.72, .24, .03), .8)); o.block(-2.2, -1.9, -y1-.02, -y1, 1.4, 2.0, BK, BK); words(o, 'TACOS EL SOL', FR, .3, lambda u, v: (-.75+u, -y1-.012, .82+v), mat((.80, .60, .1), .5)); words(o, 'TACOS EL SOL', FR, .5, lambda u, v: (-.75-u, y1+.012, 1.6+v), mat((.80, .60, .1), .5))
    for x in (2.1, -2.1): [o.tube((x, s*.85, .38), (x, s*1.12, .38), .38, .38, BK, 14) for s in (-1, 1)]
    o.block(-1.8, -.4, -.4, .3, 3.0, 3.3, ST, ST)
def escape(o, city, lo):
    """One storey of an iron fire escape, 3.5 m high, on a wall at x = 0."""
    I = mat((.035, .034, .036), .6, METAL); w, d = 1.75, 1.05; t = .02
    for i in range(3 if lo else 9): x = .06+(d-.08)*i/(2 if lo else 8); o.block(x-.025, x+.025, -w, w, -.03, 0, I, I)
    for y in (-w, w): o.block(0, d, y-.025, y+.025, -.07, 0, I, I); o.tube((0, y, -.75), (d, y, -.05), .02, .02, I, 4, False); o.tube((0, y, .95), (d, y, .95), .02, .02, I, 4, False); o.tube((d, y, 0), (d, y, .95), .022, .022, I, 4, False)
    o.block(d-.03, d, -w, w, -.07, 0, I, I); [o.tube((d, -w, z), (d, w, z), .018, .018, I, 4, False) for z in (.5, .95)]
    for i in range(0, 16, 5 if lo else 1): y = -w+(2*w)*i/15; o.tube((d, y, 0), (d, y, .95), .010, .010, I, 4, False)
    for x in (.45, .95): o.tube((x, -1.45, 0), (x, 1.15, 3.5), .025, .025, I, 4, False); (None if lo else o.tube((x, -1.45, .85), (x, 1.15, 4.35-.85), .012, .012, I, 4, False))
    for i in range(1, 13, 3 if lo else 1): f = i/13; o.block(.45, .95, -1.45+2.6*f-.09, -1.45+2.6*f+.09, 3.5*f-.012, 3.5*f+.012, I, I)
def shed(o, city, lo):
    """Six metres of the wooden roof that covers the pavement while a house is being mended."""
    G = mat((.03, .13, .085), .7); T = mat((.33, .24, .13), .85); P = mat((.24, .25, .26), .4, METAL); d = 2.7
    for y in (-3, 0): [o.tube((x, y+.1, 0), (x, y+.1, 2.75), .035, .035, P, 5, False) for x in (.15, d-.15)]; o.tube((.15, y+.1, 1.6), (d-.15, y+.1, 2.7), .02, .02, P, 4, False)
    o.block(0, d, -3, 3, 2.75, 2.9, T, T); o.block(0, d, -3, 3, 2.74, 2.75, T, T); o.block(d-.06, d, -3, 3, 2.9, 3.85, G, G); [o.block(d, d+.02, -3+i*1.5-.03, -3+i*1.5+.03, 2.75, 3.85, G, G) for i in range(5)]
    for y in (-1.5, 1.5): o.block(d/2-.6, d/2+.6, y-.05, y+.05, 2.66, 2.72, lit((1, .93, .82), 1.1), BK); o.poly([(d/2-.6, y-.05, 2.655), (d/2-.6, y+.05, 2.655), (d/2+.6, y+.05, 2.655), (d/2+.6, y-.05, 2.655)], lit((1, .93, .82), 1.1))
KIT = dict(nyc='hydrant bin bench postbox subway docks cart foodtruck escape shed poster', tokyo='bench postbox subway docks vending poster', paris='bin bench postbox subway column poster docks', dubai='hydrant bin bench docks poster', helsinki='bin bench postbox subway column poster docks')
FAR = ('subway', 'column', 'poster', 'docks', 'vending', 'cart', 'escape', 'shed', 'foodtruck'); PLAIN = dict(poster=1, cart=1, foodtruck=1)
def build(city, lod=(0, 1)):
    for k in KIT[city].split():
        f = globals()[k]; n = f.__code__.co_argcount
        for lo in lod:
            if lo and (k not in FAR or k in PLAIN): continue
            o = K(); f(*((o, city, lo) if n == 3 else (o, city))); o.finish(k+('lo' if lo else ''))
if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--')+1:]; build(a[0], (0,)); names = KIT[a[0]].split(); x = 0
    for k in names:
        ob = bpy.data.objects[k]; w = max(ob.dimensions.x, ob.dimensions.y)+.9; ob.rotation_euler = (0, 0, -math.pi/2+.45); ob.location = (x+w/2, 0, 0); x += w
    for m in bpy.data.materials:
        if 'k' in m:
            k = m['k']; m.use_nodes = True; b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value = (*k[:3], 1); b.inputs['Roughness'].default_value = max(.2, k[3])
            if int(k[4]) == SIGN: b.inputs['Emission Color'].default_value = (*k[:3], 1); b.inputs['Emission Strength'].default_value = 1
    for o in list(bpy.data.objects):
        if o.type in ('LIGHT', 'CAMERA') or o.name == 'Cube': bpy.data.objects.remove(o)
    sc = bpy.context.scene; sun = bpy.data.lights.new('s', 'SUN'); sun.energy = 3; s = bpy.data.objects.new('s', sun); s.rotation_euler = (.8, .1, .5); sc.collection.objects.link(s); w_ = bpy.data.worlds.new('w'); sc.world = w_; w_.use_nodes = True; bg = next((n for n in w_.node_tree.nodes if n.type == 'BACKGROUND'), None)
    if bg: bg.inputs[1].default_value = 1; bg.inputs[0].default_value = (.5, .55, .6, 1)
    cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.ortho_scale = x+.5; c = bpy.data.objects.new('c', cam); c.location = (x/2, -40, 13); c.rotation_euler = (math.radians(74), 0, 0); sc.collection.objects.link(c); sc.camera = c
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 24; sc.cycles.use_denoising = True; sc.render.resolution_x = 2000; sc.render.resolution_y = int(2000*6.5/x); sc.render.filepath = os.path.abspath(a[1]); bpy.ops.render.render(write_still=True)
