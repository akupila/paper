"""People and what they sit at: walkers, guests, cafe tables, parasols, awnings, stop shelters; poles and wires of the tram. Called from build_models.py.
Clothes with the code CLOTH take their colour from the game. The fraction of a limb's code says how it swings: +-.3 legs, +-.2 arms (src/props.ts)."""
from helsinki import K, mat, MATTE, SIGN, GLASS, METAL, math, random
CLOTH = 7; tau = math.tau
TONE = [(.55, .33, .23), (.42, .235, .15), (.20, .10, .06), (.60, .39, .29)]; SKIN = [mat(c, .55) for c in TONE]; HAIR = [mat(c, .6) for c in ((.03, .02, .015), (.16, .085, .035), (.38, .25, .10), (.10, .10, .10))]
LEGS = [(.022, .032, .065), (.018, .018, .02), (.24, .20, .14), (.05, .05, .055)]; SHOE = (.02, .017, .015)
def oval(o, secs, m, n):
    """A body through ellipses [(z, half depth, half width, x)], closed at both ends."""
    V = [[o.v((x+a*math.cos(tau*i/n), b*math.sin(tau*i/n), z)) for i in range(n)] for z, a, b, x in secs]; k = o.slot(m)
    for A, B in zip(V, V[1:]):
        for i in range(n): f = o.bm.faces.new((A[i], A[(i+1) % n], B[(i+1) % n], B[i])); f.material_index = k; f.smooth = True
    for c in (V[0][::-1], V[-1]): o.bm.faces.new(c).material_index = k
def head(o, i, x, z, long, n):
    s = SKIN[i % 4]; h = HAIR[(i*3+1) % 4]; o.tube((x-.01, 0, z-.18), (x, 0, z-.06), .05, .048, s, n, False)
    oval(o, [(z-.115, .045, .036, x+.02), (z-.05, .085, .068, x+.008), (z+.03, .095, .074, x), (z+.09, .075, .060, x-.01), (z+.12, .03, .025, x-.015)] if n > 5 else [(z-.11, .05, .04, x+.01), (z, .095, .075, x), (z+.12, .04, .035, x-.01)], s, n)
    oval(o, [(z-(.24 if long else .05), .045, .085 if long else .06, x-.07), (z+.02, .075, .086, x-.045), (z+.09, .088, .078, x-.022), (z+.137, .045, .04, x-.02)], h, n)
def walker(i, lo):
    o = K(); n = 5 if lo else 8; cl = lambda w=0: mat((.8, .8, .8), .85, CLOTH+w); lg = lambda w: mat(LEGS[i], .85, MATTE+w); sk = lambda w: mat(TONE[i], .55, MATTE+w); coat, skirt = i == 3, i == 1
    for s in (-1, 1):
        w = .3*s; y = s*.088; shin = lg(w); o.tube((0, y, .92), (.012, y, .50), .082, .060, lg(w), n, False); o.tube((.012, y, .50), (-.01, y, .07), .056, .040, shin, n, False); o.block(-.09, .16, y-.045, y+.045, 0, .085, mat(SHOE, .5, MATTE+w))
        w = -.2*s; o.tube((-.005, s*.195, 1.41), (-.025, s*.245, 1.14), .054, .044, cl(w), n); o.tube((-.025, s*.245, 1.14), (.075, s*.24, .93), .042, .032, cl(w), n, False); o.tube((.075, s*.24, .93), (.10, s*.235, .85), .035, .025, sk(w), n)
    hem = [(.52, .15, .215, 0), (.90, .125, .175, 0)] if coat else [(.84, .105, .165, 0)]
    if skirt: oval(o, [(.50, .175, .215, 0), (.75, .15, .195, 0), (.98, .105, .150, 0)], mat((.09, .02, .03), .85), n)
    oval(o, [*hem, (1.03, .10, .150, 0), (1.22, .118, .172, .004), (1.38, .112, .195, 0), (1.46, .070, .125, -.005), (1.50, .045, .055, -.005)], cl(), n); head(o, i, 0, 1.625, i == 1, n)
    if i == 2: o.block(-.27, -.10, -.14, .14, 1.02, 1.44, mat((.03, .04, .05), .8))
    if i == 0 and not lo: o.tube((.09, .28, .86), (.09, .28, .60), .012, .012, mat(SHOE, .6), 4, False); o.block(-.04, .22, .25, .31, .42, .64, mat((.12, .06, .03), .6))
    o.finish(f'walk{i}'+('lo' if lo else ''))
def rider(i, lo):
    """Somebody on a bicycle. Both legs hang straight down from the hip here; src/props.ts bends them to the pedals: +-.3 thighs, +-.2 shins. The last one brings dinner."""
    o = K(); n = 5 if lo else 8; box = i == 3; cl = mat((.03, .03, .034), .8) if box else mat((.8, .8, .8), .85, CLOTH); lg = lambda w: mat(LEGS[(0, 3, 1, 1)[i]], .85, MATTE+w); BK = mat((.018, .018, .02), .5); m = mat(((.03, .035, .04), (.30, .05, .04), (.05, .14, .12), (.10, .10, .11))[i], .35)
    for x in (-.53, .53):
        k = 7 if lo else 14; P = [(x+.33*math.cos(tau*j/k), 0, .345+.33*math.sin(tau*j/k)) for j in range(k)]
        for a, b in zip(P, P[1:]+P[:1]): o.tube(a, b, .019, .019, BK, 3 if lo else 4, False)
    for a, b in (((-.53, .345), (-.12, .30)), ((-.12, .30), (.38, .80)), ((-.12, .30), (-.25, .90)), ((.53, .345), (.36, 1.0)), ((-.22, .78), (.37, .84)), ((-.53, .345), (-.22, .78))): o.tube((a[0], 0, a[1]), (b[0], 0, b[1]), .019, .019, m, 4 if lo else 6, False)
    o.block(-.38, -.10, -.075, .075, .90, .95, BK); o.tube((.36, -.27, 1.02), (.36, .27, 1.02), .014, .014, BK, 4, False); o.block(-.16, -.08, -.10, .10, .28, .32, BK)
    for s in (-1, 1):
        y = s*.095; o.tube((-.20, y, 1.0), (-.20, y, .55), .085, .062, lg(.3*s), n); o.tube((-.20, y, .57), (-.20, y, .13), .058, .040, lg(.2*s), n); o.block(-.28, -.03, y-.042, y+.042, .03, .12, mat(SHOE, .5, MATTE+.2*s))
        o.tube((.085, s*.195, 1.44), (.19, s*.265, 1.20), .054, .044, cl, n); o.tube((.19, s*.265, 1.20), (.36, s*.235, 1.05), .042, .030, cl, n); o.tube((.35, s*.235, 1.055), (.42, s*.225, 1.03), .034, .026, SKIN[i % 4], 5)
    oval(o, [(.92, .13, .165, -.22), (1.02, .125, .165, -.19), (1.16, .115, .160, -.11), (1.32, .120, .185, .01), (1.44, .095, .180, .075), (1.50, .060, .085, .10)], cl, n); head(o, i, .17, 1.665, i == 1, n)
    if i != 0: oval(o, [(1.715, .125, .100, .150), (1.775, .105, .085, .145), (1.815, .045, .035, .140)], mat(((.6, .6, .6), (.62, .62, .60), (.03, .03, .035), (.03, .03, .035))[i], .35), n)
    if box: o.block(-.50, -.10, -.22, .22, 1.10, 1.54, mat((.8, .8, .8), .7, CLOTH))
    if i == 1 and not lo: o.block(.44, .72, -.16, .16, .80, 1.02, mat((.24, .14, .06), .8))
    o.finish(f'rider{i}'+('lo' if lo else ''))
def jet():
    """A narrow-body airliner, 40 m long, wheels up. The fin takes the airline's colour."""
    o = K(); W = mat((.72, .73, .75), .3); G = mat((.40, .41, .43), .35); C = mat((.8, .8, .8), .35, CLOTH); D = mat((.03, .03, .035), .4); LIT = mat((.50, .42, .30), .5, SIGN); n = 14
    R = [(20, .15, -.55), (19.3, .8, -.45), (18, 1.4, -.25), (16, 1.85, -.06), (13.5, 2.0, 0), (-7, 2.0, 0), (-12, 1.65, .32), (-16, .95, .85), (-19.5, .25, 1.35)]; V = [[o.v((x, r*math.cos(tau*i/n), z+r*math.sin(tau*i/n))) for i in range(n)] for x, r, z in R]; k = o.slot(W)
    for A, B in zip(V, V[1:]):
        for i in range(n): f = o.bm.faces.new((A[i], A[(i+1) % n], B[(i+1) % n], B[i])); f.material_index = k; f.smooth = True
    def fin(P, t, m, up=(0, 0, 1)):      # a flat plate with a little body
        a = [tuple(p[j]+up[j]*t/2 for j in range(3)) for p in P]; b = [tuple(p[j]-up[j]*t/2 for j in range(3)) for p in P]; o.poly(a, m); o.poly(b[::-1], m); [o.poly([a[i], b[i], b[(i+1) % len(P)], a[(i+1) % len(P)]], m) for i in range(len(P))]
    for s in (-1, 1):
        fin([(3.6, s*1.6, -1.1), (-3.4, s*1.6, -1.1), (-3.6, s*6, -.8), (-6.1, s*17, .3), (-4.6, s*17, .3)], .35, G); fin([(-4.6, s*17, .3), (-6.1, s*17, .3), (-6.9, s*17.5, 2.4), (-6.2, s*17.5, 2.4)], .12, C, (0, 1, 0)); fin([(-14.6, s*.6, 1.1), (-17.6, s*.6, 1.1), (-19, s*6.2, 1.7), (-17.6, s*6.2, 1.7)], .2, G)
        o.tube((3.6, s*5.6, -2.3), (-.6, s*5.6, -2.2), 1.12, .8, W, 12, False); o.tube((3.2, s*5.6, -2.3), (3.25, s*5.6, -2.3), .98, .98, D, 12); o.tube((-.6, s*5.6, -2.2), (-1.6, s*5.6, -2.15), .5, .28, D, 8); fin([(2.2, s*5.6, -1.4), (-1.4, s*5.6, -1.4), (-2.6, s*5.6, -.8), (1, s*5.6, -.8)], .3, G, (0, 1, 0))
        o.poly([(15, s*1.985, .42), (-11, s*1.985, .42), (-11, s*1.965, .66), (15, s*1.965, .66)], LIT); o.poly([(18.5, s*.75, .55), (17.3, s*1.25, .75), (17.0, s*1.1, 1.05), (18, s*.6, .85)], D)
    fin([(-12.6, 0, 1.7), (-18.4, 0, 1.7), (-20.2, 0, 7.6), (-18.2, 0, 7.6)], .3, C, (0, 1, 0)); o.finish('jet')
def sitter(i, lo):
    """Sits on a chair at the origin with the table 62 cm ahead."""
    o = K(); n = 5 if lo else 8; cl = mat((.8, .8, .8), .85, CLOTH); lg = mat(LEGS[i], .85); sk = SKIN[i % 4]; back = (-.06, .02, -.10, 0)[i]; X = lambda z: back*(z-.5)/.6
    for s in (-1, 1):
        kx = .40+.03*((i+s) % 3); o.tube((0, s*.09, .55), (kx, s*.11, .53), .085, .062, lg, n); o.tube((kx, s*.11, .53), (kx+.03*((i*2+s) % 3-1)*2, s*.10, .07), .058, .040, lg, n, False); o.block(kx-.08, kx+.17, s*.10-.045, s*.10+.045, 0, .085, mat(SHOE, .5))
        sh = (X(1.0), s*.195, 1.0); el = (X(1.0)+.10, s*.265, .77); up = i == 2 and s == 1; ha = (.36, s*.12, .77) if not up else (.17, s*.07, 1.06); o.tube(sh, el, .054, .044, cl, n); o.tube(el, ha, .042, .030, cl, n); o.tube(ha, (ha[0]+.07, ha[1]*.8, ha[2]+(.03 if not up else .05)), .034, .024, sk, 5 if not lo else 4)
    oval(o, [(.44, .13, .175, 0), (.62, .11, .160, X(.62)), (.82, .118, .172, X(.82)), (.98, .112, .195, X(.98)), (1.06, .070, .125, X(1.06)), (1.10, .045, .055, X(1.1))], cl, n); head(o, i, X(1.2)+.02, 1.225, i in (1, 3), n); o.finish(f'sit{i}'+('lo' if lo else ''))
def cafe(four, lo):
    o = K(); IRON = mat((.04, .04, .043), .45); TOP = mat((.50, .47, .42), .35); CL = mat((.8, .8, .8), .7, CLOTH); WICK = mat((1.0, .60, .24), .5, SIGN); GL = mat((.05, .055, .06), .05, GLASS); POR = mat((.75, .74, .72), .3)
    o.tube((0, 0, .71), (0, 0, .735), .37, .37, TOP, 8 if lo else 18); o.tube((0, 0, 0), (0, 0, .71), .03, .03, IRON, 4 if lo else 6, False); o.tube((0, 0, 0), (0, 0, .03), .22, .20, IRON, 6 if lo else 12)
    o.tube((.02, .05, .735), (.02, .05, .81), .032, .032, WICK, 6)
    if not lo:
        for a in (.6, 2.9, 4.3): o.tube((.20*math.cos(a), .20*math.sin(a), .735), (.20*math.cos(a), .20*math.sin(a), .87), .025, .034, GL, 6)
        for a in (0, math.pi): o.tube((.24*math.cos(a), .24*math.sin(a), .735), (.24*math.cos(a), .24*math.sin(a), .75), .09, .11, POR, 10)
    for k in range(4 if four else 2):
        a = (0, math.pi, math.pi/2, -math.pi/2)[k]
        with o.at(.62*math.cos(a), .62*math.sin(a), 0, a+math.pi):      # seat at the origin, looking at the table
            o.block(-.21, .20, -.21, .21, .43, .465, CL)
            if lo: o.block(-.23, -.19, -.2, .2, .5, .88, CL); continue
            for x in (-.19, .18):
                for y in (-.18, .18): o.tube((x*1.1, y*1.1, 0), (x, y, .44), .013, .013, IRON, 4, False)
            for y in (-.19, .19): o.tube((-.19, y, .46), (-.25, y, .86), .013, .013, IRON, 4, False)
            for z in (.62, .74, .86): o.block(-.25+.02*(.86-z), -.235+.02*(.86-z), -.2, .2, z-.045, z+.03, CL)
    o.finish(('cafe4' if four else 'cafe2')+('lo' if lo else ''))
def shade():
    IRON = mat((.10, .10, .105), .5); CL = mat((.8, .8, .8), .85, CLOTH); BULB = mat((1.0, .62, .27), .5, SIGN)
    o = K(); o.tube((0, 0, 0), (0, 0, 2.75), .028, .024, IRON, 6, False); o.tube((0, 0, 0), (0, 0, .08), .30, .26, IRON, 10); n = 8; R = [o.v((1.55*math.cos(tau*i/n), 1.55*math.sin(tau*i/n), 2.18)) for i in range(n)]; Q = [o.v((1.55*math.cos(tau*i/n), 1.55*math.sin(tau*i/n), 2.02)) for i in range(n)]; t = o.v((0, 0, 2.72)); k = o.slot(CL)
    for i in range(n): o.bm.faces.new((R[i], R[(i+1) % n], t)).material_index = k; o.bm.faces.new((Q[i], Q[(i+1) % n], R[(i+1) % n], R[i])).material_index = k
    for i in range(0, n, 2): a = tau*i/n; o.tube((.05*math.cos(a), .05*math.sin(a), 2.25), (1.1*math.cos(a), 1.1*math.sin(a), 2.32), .010, .010, IRON, 3, False); o.tube((.62*math.cos(a), .62*math.sin(a), 2.17), (.62*math.cos(a), .62*math.sin(a), 2.27), .045, .045, BULB, 6)
    o.finish('parasol')
    o = K()                        # awning: fixed to a wall behind it, x out into the street, 3 m of shopfront
    o.poly([(0, -1.5, 3.15), (1.7, -1.5, 2.55), (1.7, 1.5, 2.55), (0, 1.5, 3.15)], CL); o.poly([(1.7, -1.5, 2.55), (1.7, -1.5, 2.33), (1.7, 1.5, 2.33), (1.7, 1.5, 2.55)], CL)
    for y in (-1.45, 1.45): o.tube((0, y, 2.45), (1.65, y, 2.53), .016, .016, IRON, 4, False)
    for y in (-.75, .75): o.tube((.55, y, 2.72), (.55, y, 2.83), .05, .05, BULB, 6)
    o.finish('awning')
def stops():
    ST = mat((.10, .105, .11), .45); GL = mat((.05, .055, .06), .06, GLASS); AD = mat((.52, .56, .60), .5, SIGN); WD = mat((.30, .17, .08), .6)
    o = K(); o.block(-2.1, 2.1, -.95, .55, 2.35, 2.45, ST)        # back towards -y, open towards the road (+y)
    for x in (-2.0, -.67, .67, 2.0): o.block(x-.03, x+.03, -.86, -.80, .0, 2.35, ST)
    for x in (-1.335, 0, 1.335): o.block(x-.62, x+.62, -.84, -.825, .18, 2.2, GL)
    o.block(-2.05, -1.93, -.8, .35, .1, 2.3, ST); o.block(-2.07, -2.05, -.7, .25, .35, 2.1, AD); o.block(-1.93, -1.91, -.7, .25, .35, 2.1, AD); o.block(-1.2, 1.2, -.70, -.32, .42, .47, WD)
    for x in (-1.0, 1.0): o.block(x-.03, x+.03, -.6, -.42, 0, .42, ST)
    o.block(-1.2, 1.2, -.15, -.05, 2.32, 2.36, mat((.95, .85, .66), .5, SIGN)); o.tube((2.6, .35, 0), (2.6, .35, 2.9), .035, .035, ST, 6, False); o.block(2.35, 2.85, .33, .37, 2.35, 2.85, mat((.03, .12, .35), .4)); o.finish('shelter')
    o = K(); o.tube((0, 0, 0), (0, 0, 1), .085, .065, mat((.13, .135, .14), .5), 8); o.finish('pole')            # both stretched to size in the game
    o = K(); W = mat((.035, .033, .03), .5); [o.poly([(0, a, b), (1, a, b), (1, -a, -b), (0, -a, -b)], W) for a, b in ((.016, 0), (0, .016))]; o.finish('wire')
def build():
    for lo in (False, True):
        for i in range(4): walker(i, lo); sitter(i, lo); rider(i, lo)
        cafe(False, lo); cafe(True, lo)
    shade(); stops(); picnic(); jet()
def winter(i, lo):
    """Dressed for ten degrees of frost: a padded coat to the thigh or knee, knitted hat, scarf, mittens and boots."""
    o = K(); n = 5 if lo else 9; cl = lambda w=0: mat((.85, .85, .85), .9, CLOTH+w); lg = lambda w: mat(LEGS[(0, 1, 3, 1)[i]], .9, MATTE+w); KNIT = [mat(c, .95) for c in ((.42, .045, .035), (.62, .58, .50), (.05, .09, .20), (.30, .20, .04))]; hat, wrap = KNIT[i], KNIT[(i+1) % 4]; BOOT = (.045, .032, .024); hem = (.80, .52, .74, .60)[i]; x0, z = 0, 1.625
    for s in (-1, 1):
        w = .3*s; y = s*.095; o.tube((0, y, .92), (.012, y, .50), .098, .078, lg(w), n, False); o.tube((.012, y, .52), (-.008, y, .26), .072, .062, lg(w), n, False); o.tube((-.008, y, .36), (-.012, y, .06), .078, .066, mat(BOOT, .7, MATTE+w), n); o.block(-.10, .18, y-.055, y+.055, 0, .10, mat(BOOT, .7, MATTE+w))
        w = -.2*s; o.tube((-.005, s*.215, 1.41), (-.03, s*.285, 1.14), .080, .070, cl(w), n); o.tube((-.03, s*.285, 1.14), (.08, s*.275, .92), .068, .055, cl(w), n); o.tube((.08, s*.275, .93), (.115, s*.27, .82), .046, .044, mat((.06, .06, .07) if i % 2 else (.40, .05, .04), .95, MATTE+w), n)
    oval(o, [(hem, .185, .235, 0), (.92, .165, .215, 0), (1.05, .150, .205, 0), (1.22, .165, .220, .004), (1.38, .150, .232, 0), (1.47, .095, .155, -.005), (1.52, .070, .080, -.005)], cl(), n)
    if not lo: [oval(o, [(q, .158 if q > 1 else .176, .214 if q > 1 else .226, 0), (q+.018, .172 if q > 1 else .190, .230 if q > 1 else .240, 0), (q+.036, .158 if q > 1 else .176, .214 if q > 1 else .226, 0)], cl(), n) for q in (.98, 1.12, 1.26)]        # quilting
    head(o, i, 0, z, i in (1, 3), n); oval(o, [(z+.030, .108, .092, -.012), (z+.085, .104, .090, -.015), (z+.150, .062, .055, -.020), (z+.178, .02, .02, -.02)], hat, n)
    if i in (0, 3): oval(o, [(z+.165, .012, .012, -.02), (z+.205, .042, .042, -.02), (z+.245, .012, .012, -.02)], hat, 5 if lo else 7)
    oval(o, [(1.465, .115, .120, .008), (1.515, .118, .118, .012), (1.555, .085, .088, .014)], wrap, n); o.block(.13, .165, .02, .10, 1.10, 1.50, wrap) if not lo else None
    if i == 2: o.block(-.34, -.15, -.15, .15, 1.00, 1.46, mat((.03, .05, .07), .8))
    if i == 1: o.block(-.02, .26, .30, .37, .42, .70, mat((.40, .05, .04), .6)); o.tube((.11, .335, .82), (.11, .335, .70), .012, .012, mat(SHOE, .6), 4, False)
    o.finish(f'walk{i}w'+('lo' if lo else ''))
def picnic():
    """A blanket on the grass with a basket, bottles and something to eat."""
    o = K(); c = mat((.9, .9, .9), .95, CLOTH); d = mat((.45, .45, .45), .95, CLOTH); W = mat((.30, .17, .07), .8)
    for i in range(6):
        for j in range(5): x, y = -.9+i*.3, -.75+j*.3; z = .012+.008*((i*7+j*3) % 3); o.poly([(x, y, z), (x+.3, y, z), (x+.3, y+.3, z), (x, y+.3, z)], c if (i+j) % 2 else d)
    o.block(-.22, .18, .08, .36, .02, .24, W); o.tube((.32, -.1, .02), (.32, -.1, .22), .036, .034, mat((.03, .09, .035), .15), 8); o.tube((.32, -.1, .22), (.32, -.1, .31), .016, .014, mat((.03, .09, .035), .15), 6); o.tube((.02, -.22, .02), (.02, -.22, .045), .13, .15, mat((.7, .69, .66), .4), 12)
    for x, y in ((.15, -.35), (-.35, -.1), (.42, .12)): o.tube((x, y, .02), (x, y, .13), .032, .038, mat((.62, .12, .08), .5), 8)
    for x, y, q in ((-.02, -.22, (.55, .30, .10)), (.06, -.18, (.45, .05, .04)), (.02, -.28, (.55, .42, .08))): o.block(x-.035, x+.035, y-.035, y+.035, .04, .09, mat(q, .7))
    o.finish('picnic')
