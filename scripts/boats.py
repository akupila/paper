"""Boats of each city: the sightseeing boats of the Seine, the Staten Island Ferry, New York's harbour ferries and water taxis, Tokyo's lantern boats, Dubai's abras and dhows, Helsinki's archipelago ferries. +x is forward, z = 0 the waterline.
Called from build_landmarks.py; src/boats.ts sails them. To look at them: $BLENDER --background --python scripts/boats.py -- <city> out.png"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helsinki import *
from trains import words
MO, FR, WS, AR, JP = 'Montserrat-Heavy.ttf', 'Fredoka-Heavy.ttf', 'WorkSans-Heavy.ttf', 'Archivo.ttf', 'NotoSansJP-Heavy.ttf'
WH = mat((.64, .64, .62), .4); BK = mat((.02, .02, .022), .5); ST = mat((.45, .46, .47), .35, METAL); GL = mat((.03, .035, .04), .06, GLASS); DECK_ = mat((.24, .17, .10), .7); lit = lambda c, k=1.: mat(tuple(v*k for v in c), .5, SIGN); WARM = (1, .66, .34)
def hull(o, L, W, z0, z1, m, bow=.28, stern=.92, sheer=.0, rub=None, n=9):
    """Outline from the side of the bow round the stern; the bow is pointed, `sheer` lifts it."""
    def half(t): return W/2*(1-max(0, (t-(1-bow))/bow)**2.2)*(1 if t > .06 else stern+(1-stern)*t/.06)
    T = [i/20 for i in range(21)]; top = [[(-L/2+L*t, s*max(.02, half(t)), z1+sheer*max(0, t-.5)**2*4) for t in T] for s in (-1, 1)]; low = [[(-L/2+L*t*(.985 if t > .5 else 1), s*max(.02, half(min(1, t*1.02))*.86), z0) for t in T] for s in (-1, 1)]
    for k, s in enumerate((-1, 1)):
        for i in range(20): a, b, c, d = low[k][i], low[k][i+1], top[k][i+1], top[k][i]; o.poly([a, b, c, d] if s < 0 else [d, c, b, a], m)
        if rub:
            for i in range(20): a, b = top[k][i], top[k][i+1]; o.poly([(a[0], a[1]*1.012, a[2]-.35), (b[0], b[1]*1.012, b[2]-.35), (b[0], b[1]*1.012, b[2]), (a[0], a[1]*1.012, a[2])][::1 if s < 0 else -1], rub)
    for i in range(20): o.poly([top[0][i], top[0][i+1], top[1][i+1], top[1][i]], DECK_)
    o.poly([low[1][0], low[0][0], top[0][0], top[1][0]], m); return half
def windows(o, x0, x1, y, z0, z1, n, m=None, gap=.18, k=.55, seed=1, dark=.0):
    r = random.Random(seed); w = (x1-x0)/n
    for i in range(n):
        for s in (-1, 1): a, b = sorted((s*(y-.02), s*(y+.015))); g = GL if r.random() < dark else m or lit(WARM, k*r.uniform(.45, 1.15)); o.block(x0+i*w+gap/2, x0+(i+1)*w-gap/2, a, b, z0, z1, g, g)
def rails(o, x0, x1, y, z, m=WH, h=1., step=1.6):
    for s in (-1, 1):
        for q in (h, h*.5): o.tube((x0, s*y, z+q), (x1, s*y, z+q), .025, .025, m, 4, False)
        for i in range(int((x1-x0)/step)+1): x = x0+i*step; o.tube((x, s*y, z), (x, s*y, z+h), .025, .025, m, 4, False)
def bulbs(o, P, m=None, d=.12):
    for x, y, z in P: o.block(x-d/2, x+d/2, y-d/2, y+d/2, z, z+d, m or lit((1, .72, .38), 3.2), lit((1, .72, .38), 3.2))
def folk(o, P, seed=3, sit=False):
    r = random.Random(seed)
    for x, y, z in P:
        c = mat(r.choice([(.03, .035, .05), (.42, .05, .05), (.55, .52, .46), (.05, .14, .24), (.45, .34, .08), (.25, .25, .26)]), .85); h = .55 if sit else 1.35; o.prism(ngon(.21, 6, r.random(), (x, y)), z, z+h, c); o.rev([(0, z+h), (.11, z+h+.08), (.12, z+h+.2), (0, z+h+.32)], mat(r.choice([(.55, .33, .23), (.2, .1, .06), (.42, .24, .15)]), .6), 6, (x, y))
def mouche(o):
    L, W = 46, 8.4; hull(o, L, W, -.4, 1.25, WH, .16, .95, .3, mat((.55, .03, .02), .4)); r = random.Random(4); o.block(-20, 13.5, -3.6, 3.6, 1.25, 1.75, WH, WH); windows(o, -20, 13.5, 3.62, 1.75, 3.35, 20, None, .12, .5)
    for i in range(21): x = -20+i*33.5/20; [o.block(x-.06, x+.06, *sorted((s*3.55, s*3.68)), 1.75, 3.4, WH, WH) for s in (-1, 1)]
    o.block(-20.2, 13.7, -3.75, 3.75, 3.38, 3.55, WH, DECK_); o.block(13.5, 13.56, -3.5, 3.5, 1.75, 3.35, lit(WARM, .45), WH); rails(o, -20, 13.5, 3.65, 3.55); o.block(9.5, 12.5, -1.4, 1.4, 3.55, 5.5, WH, WH); o.block(12.5, 12.55, -1.2, 1.2, 4.4, 5.3, GL, GL); windows(o, 9.7, 12.3, 1.42, 4.4, 5.3, 2, GL)
    for i in range(13):
        for j in range(4):
            x, y = -18.5+i*2.05, (-2.7, -1.3, 1.3, 2.7)[j]; o.block(x-.25, x+.25, y-.5, y+.5, 3.95, 4.02, mat((.5, .06, .03), .6), mat((.5, .06, .03), .6)); r.random() < .62 and folk(o, [(x, y+(-.2 if j % 2 else .2), 3.98)], i*7+j, True)
    for i in range(12): [o.block(-19+i*2.7, -18.1+i*2.7, *sorted((s*3.72, s*3.95)), 3.1, 3.36, lit((1, .84, .6), 1.7), BK) for s in (-1, 1)]      # the floodlights that light up the quays
    for s in (-1, 1): words(o, 'PARIS SUR SEINE', MO, .62, lambda u, v: (-3-s*u, s*W/2*1.008, .25+v), mat((.02, .06, .22), .4))
    bulbs(o, [(-20+i*1.5, s*3.7, 4.6) for i in range(20) for s in (-1, 1)], None, .10)
def batobus(o):
    L, W = 34, 6.2; hull(o, L, W, -.4, 1.05, mat((.05, .16, .24), .4), .2, .95, .2, WH); n = 16
    for i in range(n):      # one long vault of glass
        x0, x1 = -13+i*1.6, -13+(i+1)*1.6-.09; A = [math.pi*k/7 for k in range(8)]; P = [(2.75*math.cos(a), 1.05+2.45*math.sin(a)**.75) for a in A]
        for k, (a, b) in enumerate(zip(P, P[1:])): o.poly([(x0, a[0], a[1]), (x1, a[0], a[1]), (x1, b[0], b[1]), (x0, b[0], b[1])][::-1], lit(WARM, .34 if k in (0, 6) else .20) if 0 < k < 6 or i % 5 else GL)
        [o.tube((x1+.04, a[0]*1.01, a[1]), (x1+.04, b[0]*1.01, b[1]), .045, .045, WH, 4, False) for a, b in zip(P, P[1:])]
    o.block(-16.3, -13.2, -2.5, 2.5, 1.05, 2.0, WH, DECK_); rails(o, -16.3, -13.3, 2.5, 1.05); folk(o, [(-15.2, -.8, 1.05), (-14.6, .6, 1.05), (13.6, .4, 1.1)]); [words(o, 'batobus', FR, .55, lambda u, v: (-2-s*u, s*W/2*1.01, .2+v), WH) for s in (-1, 1)]
def siferry(o):
    L, W = 92, 21; OR = mat((.78, .22, .02), .45); hull(o, L, W, -.6, 4.2, OR, .10, .55, 0, mat((.02, .04, .12), .5)); C = mat((.70, .20, .02), .5)
    for k, (h, z, xw) in enumerate(((4.0, 4.2, 40), (3.8, 8.4, 38), (3.6, 12.4, 30))):
        w = W/2-.6-k*.5; o.block(-xw, xw, -w, w, z, z+h, C, WH); windows(o, -xw+2, xw-2, w, z+1.2, z+2.7, 32-k*4, None, .7, .5, k, .12); o.block(-xw-1.5, xw+1.5, -w-.5, w+.5, z+h, z+h+.22, WH, mat((.33, .34, .34), .8))
        for s in (-1, 1): o.block(*sorted((s*xw, s*(xw+.02))), -w+2, w-2, z+1.1, z+2.7, lit(WARM, .5), C)
        rails(o, -xw-1.4, xw+1.4, w+.45, z+h+.2, WH, 1.05, 3)
    for s in (-1, 1): o.block(*sorted((s*24, s*29)), -4, 4, 16.2, 19, WH, WH); o.block(*sorted((s*29, s*29.05)), -3.7, 3.7, 17.4, 18.7, GL, GL); windows(o, *sorted((s*24.4, s*28.6)), 4, 17.4, 18.7, 3, GL)
    for x in (-8, 8): o.rev([(1.5, 16), (1.5, 21.5), (1.35, 21.6)], C, 14, (x, 0)); o.rev([(1.52, 20.4), (1.52, 21.6), (1.1, 21.6)], BK, 14, (x, 0))
    for s in (-1, 1): words(o, 'STATEN ISLAND FERRY', AR, 1.75, lambda u, v: (-s*u, s*(W/2+.03), 1.2+v), WH)
    for x in (-39, 39): folk(o, [(x, y, 4.2) for y in range(-6, 7, 2)], int(x)+50)
    o.tube((0, 0, 16), (0, 0, 25), .15, .08, WH, 6); bulbs(o, [(0, 0, 25), (24, 0, 19.2), (-24, 0, 19.2)], None, .4)
def nyferry(o):
    B = mat((.01, .07, .24), .35); L, W = 26, 8
    for s in (-1, 1): o.at(0, s*2.9, 0); hull(o, L, 2.1, -.4, 1.5, B, .35); o.M = o.stack.pop()
    o.block(-12.6, 9.5, -3.9, 3.9, 1.3, 1.7, WH, DECK_); o.block(-11, 7.5, -3.5, 3.5, 1.7, 4.0, WH, WH); windows(o, -10.5, 7, 3.52, 2.4, 3.5, 11, None, .16, .55); o.poly([(7.5, -3.5, 1.7), (9.3, -3, 1.7), (7.9, -3.1, 4), (7.5, -3.5, 4)], WH); o.poly([(9.3, -3, 1.7), (9.3, 3, 1.7), (7.9, 3.1, 4), (7.9, -3.1, 4)], lit(WARM, .35)); o.poly([(7.5, 3.5, 1.7), (7.5, 3.5, 4), (7.9, 3.1, 4), (9.3, 3, 1.7)], WH)
    rails(o, -11.5, 3, 3.5, 4.05); o.block(3, 6.5, -1.7, 1.7, 4, 6.1, WH, WH); o.block(6.5, 6.55, -1.5, 1.5, 4.9, 5.9, GL, GL); windows(o, 3.4, 6.3, 1.72, 4.9, 5.9, 2, GL); [folk(o, [(-10+i*1.5, y, 4.05)], i+j, True) for i in range(8) for j, y in enumerate((-2.2, 2.2, .4)) if (i*5+j*3) % 4]
    for s in (-1, 1): words(o, 'NYC FERRY', MO, .75, lambda u, v: (-2-s*u, s*3.97, .45+v), WH); o.block(-12, 6.5, *sorted((s*3.5, s*3.54)), 1.75, 2.2, B, B)
    o.tube((4, 0, 6), (4, 0, 8.4), .05, .03, WH, 5); bulbs(o, [(4, 0, 8.4)], None, .2)
def taxi(o):
    Y = mat((.85, .55, .01), .35); L, W = 18, 6; hull(o, L, W, -.35, 1.4, Y, .25, .95, .2); [o.block(-8.5+i*.5, -8+i*.5, *sorted((s*2.99, s*3.03)), .75+.25*((i+j) % 2), 1.0+.25*((i+j) % 2), BK, BK) for s in (-1, 1) for i in range(24) for j in (0,)]
    o.block(-7, 4, -2.4, 2.4, 1.4, 3.6, Y, WH); windows(o, -6.6, 3.8, 2.42, 2.1, 3.2, 8, None, .14, .55); o.block(4, 4.05, -2.2, 2.2, 2.1, 3.2, GL, GL); o.block(1, 3.4, -1.3, 1.3, 3.6, 5.3, Y, WH); o.block(3.4, 3.45, -1.1, 1.1, 4.3, 5.1, GL, GL); rails(o, -7, 1, 2.3, 3.62); folk(o, [(-6+i*1.3, (-1.4, 1.2)[i % 2], 3.62) for i in range(5)], 8); [words(o, 'WATER TAXI', AR, .5, lambda u, v: (-2-s*u, s*2.44, 1.5+v), BK) for s in (-1, 1)]; bulbs(o, [(2, 0, 5.4)], None, .2)
def tug(o):
    R_ = mat((.30, .03, .02), .5); L, W = 26, 8.4; hull(o, L, W, -.6, 2.0, BK, .34, .8, 1.3, R_); o.block(-3, 7, -2.8, 2.8, 2, 4.6, R_, WH); windows(o, -2.4, 6.5, 2.82, 3, 4, 5, None, .7, .5); o.block(1.5, 6, -2.2, 2.2, 4.6, 7.2, WH, R_); o.block(6, 6.05, -2, 2, 5.7, 6.9, lit(WARM, .3), WH); windows(o, 1.8, 5.8, 2.22, 5.7, 6.9, 3, GL); o.rev([(.9, 4.6), (.9, 8), (.8, 8.1)], BK, 12, (-1.4, 0)); o.tube((3, 0, 7.2), (3, 0, 12), .1, .05, WH, 6); bulbs(o, [(3, 0, 9+i) for i in range(3)], None, .22)
    [o.rev([(.42, .9), (.42, 1.5), (.2, 1.6)], BK, 8, (-9+i*2.4, s*4.25)) for i in range(7) for s in (-1, 1)]
def yakata(o):
    """A roofed party boat with paper windows and rows of red lanterns."""
    D = mat((.09, .035, .02), .5); L, W = 21, 4.8; hull(o, L, W, -.35, .95, D, .3, .85, .6, mat((.45, .03, .02), .4)); o.block(-8, 5.5, -2.1, 2.1, .95, 1.35, D, D); windows(o, -8, 5.5, 2.12, 1.35, 2.45, 14, lit((1, .74, .44), .62), .10); R2 = mat((.05, .075, .10), .5); o.poly([(-8.8, -2.75, 2.5), (6.3, -2.75, 2.5), (6.0, 0, 3.4), (-8.5, 0, 3.4)], R2); o.poly([(6.3, 2.75, 2.5), (-8.8, 2.75, 2.5), (-8.5, 0, 3.4), (6.0, 0, 3.4)], R2); [o.poly([(x, -2.75, 2.5), (x+(.3 if x < 0 else -.3), 0, 3.4), (x, 2.75, 2.5)][::1 if x < 0 else -1], D) for x in (-8.8, 6.3)]
    LAN = lit((1, .10, .03), .85)
    for i in range(15): [o.rev([(.05, 2.02), (.15, 2.08), (.17, 2.24), (.15, 2.40), (.05, 2.46)], LAN, 7, (-8.4+i*1.03, s*2.72)) for s in (-1, 1)]
    for y in (-1.6, -.5, .5, 1.6): o.rev([(.05, 2.0), (.15, 2.08), (.17, 2.24), (.15, 2.40), (.05, 2.46)], LAN, 7, (6.5, y))
def waterbus(o):
    L, W = 30, 7.4; hull(o, L, W, -.4, 1.4, WH, .22, .95, .3, mat((.02, .16, .40), .4)); o.block(-13, 7, -3.3, 3.3, 1.4, 3.9, WH, WH); windows(o, -12.6, 6.6, 3.32, 1.9, 3.5, 13, None, .14, .55); o.block(7, 7.05, -3, 3, 1.9, 3.5, lit(WARM, .4), WH); rails(o, -13, 3, 3.2, 3.95); o.block(2.5, 6, -1.8, 1.8, 3.9, 6, WH, WH); o.block(6, 6.05, -1.6, 1.6, 4.8, 5.8, GL, GL); folk(o, [(-12+i*1.2, (-2.2, .3, 2.1)[i % 3], 3.95) for i in range(11)], 5); [words(o, '水上バス', JP, .8, lambda u, v: (-4-s*u, s*3.735, .35+v), mat((.02, .12, .35), .4)) for s in (-1, 1)]; bulbs(o, [(4, 0, 6.1)], None, .2)
def abra(o):
    D = mat((.24, .12, .05), .6); L, W = 11, 3.2; hull(o, L, W, -.3, .8, D, .35, .75, .7); [o.tube((x, s*1.25, .8), (x, s*1.25, 2.6), .05, .05, D, 5) for x in (-3.6, -1, 1.6) for s in (-1, 1)]; o.block(-4.2, 2.2, -1.6, 1.6, 2.6, 2.75, mat((.55, .48, .36), .8), mat((.55, .48, .36), .8)); o.block(-3.6, 1.6, -.35, .35, .8, 1.25, D, D); folk(o, [(-3.2+i*.8, s*.55, .85) for i in range(6) for s in (-1, 1) if (i+s) % 3], 9, True); bulbs(o, [(-4+i*.8, s*1.6, 2.5) for i in range(8) for s in (-1, 1)], None, .1)
def dhow(o):
    """A wooden dhow for dinner cruises, outlined in lights."""
    D = mat((.20, .09, .035), .55); L, W = 32, 8; hull(o, L, W, -.5, 2.3, D, .42, .72, 2.4, mat((.55, .42, .22), .5)); o.block(-13, 5, -3.5, 3.5, 2.3, 4.7, D, DECK_); windows(o, -12.6, 4.6, 3.52, 2.9, 4.3, 13, None, .2, .6); [o.tube((-12.5+i*3.4, s*3.4, 4.7), (-12.5+i*3.4, s*3.4, 7), .07, .07, D, 5) for i in range(6) for s in (-1, 1)]; o.block(-13.3, 5.3, -3.9, 3.9, 7, 7.2, D, D); o.tube((7, 0, 2.5), (6, 0, 13), .16, .08, D, 7); o.tube((-9, 0, 8.6), (11, 0, 12.8), .09, .05, D, 6)
    folk(o, [(-12+i*1.4, y, 4.75) for i in range(12) for y in (-2.3, 0, 2.3) if (i*3+int(y)) % 3], 2, True); G = lit((1, .62, .25), 3.4); bulbs(o, [(-13+i*.75, s*3.9, z) for i in range(25) for s in (-1, 1) for z in (4.62, 7.0)], G, .12); bulbs(o, [(7+(9-7)*0-.1*i, 0, 3+i*.7) for i in range(14)], G, .14); bulbs(o, [(-9+i, 0, 8.6+i*.21) for i in range(20)], lit((.3, .6, 1), 1.5), .13)
def suokki(o):
    G = mat((.02, .10, .22), .4); L, W = 33, 8.6; hull(o, L, W, -.5, 1.9, G, .16, .7, 0, WH); o.block(-11, 11, -3.7, 3.7, 1.9, 4.5, WH, WH); windows(o, -10.5, 10.5, 3.72, 2.6, 3.9, 11, None, .4, .55); rails(o, -11, 11, 3.6, 4.55); o.block(-2.6, 2.6, -2.2, 2.2, 4.5, 7, WH, WH); [o.block(*sorted((s*2.6, s*2.65)), -2, 2, 5.6, 6.7, GL, GL) for s in (-1, 1)]; windows(o, -2.3, 2.3, 2.22, 5.6, 6.7, 3, GL); o.rev([(.6, 4.5), (.6, 7.4), (.5, 7.5)], mat((.75, .5, .02), .5), 12, (-5, 0)); folk(o, [(-9+i*1.5, (-2.4, 1.1, 2.6)[i % 3], 4.55) for i in range(13)], 6); [words(o, 'SUOMENLINNA', MO, .8, lambda u, v: (-s*u, s*4.33, .5+v), WH) for s in (-1, 1)]; o.tube((0, 0, 7), (0, 0, 10), .06, .04, WH, 5); bulbs(o, [(0, 0, 10)], None, .22)
def harbour(o):
    L, W = 22, 5.6; hull(o, L, W, -.4, 1.35, WH, .3, .9, .5, mat((.02, .12, .30), .4)); o.block(-8, 4.5, -2.3, 2.3, 1.35, 3.5, WH, WH); windows(o, -7.6, 4.2, 2.32, 1.95, 3.0, 9, None, .2, .55); o.block(1.2, 4, -1.4, 1.4, 3.5, 5.3, WH, WH); o.block(4, 4.05, -1.2, 1.2, 4.2, 5.1, GL, GL); rails(o, -8, 1.2, 2.2, 3.55); folk(o, [(-7.2+i*1.1, (-1.4, .2, 1.4)[i % 3], 3.55) for i in range(8)], 12); o.block(-7.5, .8, -2.2, 2.2, 5.0, 5.06, mat((.5, .48, .42), .9), mat((.5, .48, .42), .9)); [o.tube((x, s*2.1, 3.5), (x, s*2.1, 5), .03, .03, WH, 4) for x in (-7.4, -3.3, .7) for s in (-1, 1)]; bulbs(o, [(-7.4+i*.9, s*2.2, 4.88) for i in range(10) for s in (-1, 1)], None, .1)
def motor(o): L, W = 8.6, 2.9; hull(o, L, W, -.25, .95, WH, .42, .92, .35, mat((.02, .06, .18), .4)); o.block(-.6, 1.9, -1.0, 1.0, .95, 1.75, WH, WH); o.poly([(1.9, -1, 1.2), (1.9, 1, 1.2), (1.2, .85, 2.0), (1.2, -.85, 2.0)], GL); folk(o, [(-1.2, .3, .9), (-2.4, -.5, .7), (-3, .6, .7)], 7, True); bulbs(o, [(.4, 0, 1.8)], None, .12)
FLEET = dict(nyc=(siferry, nyferry, taxi, tug), tokyo=(yakata, waterbus), paris=(mouche, batobus), dubai=(abra, dhow), helsinki=(suokki, harbour, motor))
def build(city):
    for f in FLEET[city]: o = K(); f(o); o.finish('boat_'+f.__name__)
if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--')+1:]; y = 0
    for c in FLEET:
        if a[0] not in ('all', c): continue
        build(c)
        for f in FLEET[c]: ob = bpy.data.objects['boat_'+f.__name__]; w = ob.dimensions.x*.62+6; ob.rotation_euler = (0, 0, -.5); ob.location = (y+w/2, 0, 0); y += w
    for m in bpy.data.materials:
        if 'k' in m:
            k = m['k']; m.use_nodes = True; b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value = (*[min(1, v) for v in k[:3]], 1); b.inputs['Roughness'].default_value = max(.2, k[3])
            if int(k[4]) == SIGN: b.inputs['Emission Color'].default_value = (*k[:3], 1); b.inputs['Emission Strength'].default_value = 1
    for o in list(bpy.data.objects):
        if o.type in ('LIGHT', 'CAMERA') or o.name == 'Cube': bpy.data.objects.remove(o)
    sc = bpy.context.scene; sun = bpy.data.lights.new('s', 'SUN'); sun.energy = 3; s = bpy.data.objects.new('s', sun); s.rotation_euler = (.8, .1, .5); sc.collection.objects.link(s); w_ = bpy.data.worlds.new('w'); sc.world = w_; w_.use_nodes = True; bg = next((n for n in w_.node_tree.nodes if n.type == 'BACKGROUND'), None)
    if bg: bg.inputs[1].default_value = 1; bg.inputs[0].default_value = (.5, .55, .6, 1)
    cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.ortho_scale = y+4; c = bpy.data.objects.new('c', cam); c.location = (y/2, -140, 62); c.rotation_euler = (math.radians(68), 0, 0); sc.collection.objects.link(c); sc.camera = c; cam.clip_end = 1000
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 24; sc.cycles.use_denoising = True; sc.render.resolution_x = 2400; sc.render.resolution_y = 560 if a[0] == 'all' else 700; sc.render.filepath = os.path.abspath(a[1]); bpy.ops.render.render(write_still=True)
