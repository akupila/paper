"""Plant with running fans for the roofs of New York: a condensing unit with two fans, and a cooling tower with one large one. The blades are separate models that the game turns.
Where the fans sit is mirrored in src/wash.ts, which works out the air they throw up."""
from helsinki import *
def lid(o, P, z0, z1, holes, r, side, top, n=20):
    """Four walls and a top with round openings in it, one or two next to each other along x."""
    for a, b in zip(P, P[1:]+P[:1]): o.poly([(*a, z0), (*b, z0), (*b, z1), (*a, z1)], side)
    x0, x1, y0, y1 = P[0][0], P[1][0], P[0][1], P[2][1]; w = (x1-x0)/len(holes)
    for k, (cx, cy) in enumerate(holes):
        l, h = x0+k*w, x0+(k+1)*w
        def edge(a):
            c, s = math.cos(a), math.sin(a); t = min(((h if c > 0 else l)-cx)/c if abs(c) > 1e-6 else 99, ((y1 if s > 0 else y0)-cy)/s if abs(s) > 1e-6 else 99); return (cx+c*t, cy+s*t, z1)
        A = sorted({tau*i/n for i in range(n)} | {math.atan2(y-cy, x-cx) % tau for x in (l, h) for y in (y0, y1)}); A.append(A[0]+tau)
        for a, b in zip(A, A[1:]): o.poly([(cx+r*math.cos(a), cy+r*math.sin(a), z1), edge(a), edge(b), (cx+r*math.cos(b), cy+r*math.sin(b), z1)], top)
def build():
    GV = mat((.40, .41, .42), .55, METAL); PT = mat((.46, .455, .43), .7); DK = mat((.025, .026, .028), .8); GR = mat((.13, .135, .14), .5, METAL); BL = mat((.17, .175, .18), .45); RUST = mat((.20, .12, .08), .9)
    # condensing unit: coils behind louvres, two fans on top. 2.5 x 1.25 m, fan rims at 1.52 m
    for name, near in (('cond', True), ('condlo', False)):
        o = K(); o.block(-1.25, 1.25, -.62, .62, .18, .84, PT, GV); lid(o, [(-1.25, -.62), (1.25, -.62), (1.25, .62), (-1.25, .62)], .84, 1.34, [(-.62, 0), (.62, 0)], .455, PT, GV)
        for x in (-1.0, 1.0): o.block(x-.08, x+.08, -.66, .66, 0, .18, GR)
        for s in (-1, 1):
            for i in range(9 if near else 0): z = .32+i*.105; o.poly([(-1.16, s*.625, z), (1.16, s*.625, z), (1.16, s*.66, z-.045), (-1.16, s*.66, z-.045)], DK); o.poly([(s*1.255, -.54, z), (s*1.255, .54, z), (s*1.29, .54, z-.045), (s*1.29, -.54, z-.045)], DK)
        for x in (-.62, .62):
            n = 24 if near else 10
            o.rev([(.47, 1.34), (.44, 1.52), (.42, 1.52), (.42, 1.36)], GV, n, (x, 0)); o.rev([(.42, 1.40), (.001, .85)], DK, n, (x, 0))
            if near:
                for r in (.14, .23, .32): o.rev([(r, 1.535), (r+.008, 1.543), (r+.016, 1.535)], GR, 20, (x, 0))
                for i in range(6): a = tau*i/6; o.tube((x+.10*math.cos(a), .10*math.sin(a), 1.535), (x+.43*math.cos(a), .43*math.sin(a), 1.525), .006, .006, GR, 4, False)
        if near: o.tube((1.25, .3, .5), (1.75, .3, .5), .035, .035, RUST, 6); o.tube((1.75, .3, .5), (1.75, .3, -.1), .035, .035, RUST, 6); o.block(-1.0, -.4, -.64, -.62, .5, .95, GR)
        o.finish(name)
    # packaged unit with one fan: 2 x 1.6 m, rim at 1.62 m
    for name, near in (('unit', True), ('unitlo', False)):
        o = K(); o.block(-1.0, 1.0, -.8, .8, .16, .9, PT, GV); lid(o, [(-1.0, -.8), (1.0, -.8), (1.0, .8), (-1.0, .8)], .9, 1.42, [(0, 0)], .64, PT, GV); n = 28 if near else 10; o.rev([(.68, 1.42), (.64, 1.62), (.61, 1.62), (.61, 1.42)], GV, n); o.rev([(.61, 1.46), (.001, .92)], DK, n)
        for x in (-.8, .8): o.block(x-.08, x+.08, -.84, .84, 0, .16, GR)
        if near:
            for s in (-1, 1):
                for i in range(10): z = .30+i*.105; o.poly([(-.92, s*.805, z), (.92, s*.805, z), (.92, s*.84, z-.045), (-.92, s*.84, z-.045)], DK)
            for r in (.2, .34, .48): o.rev([(r, 1.635), (r+.008, 1.643), (r+.016, 1.635)], GR, 24)
            for i in range(8): a = tau*i/8; o.tube((.14*math.cos(a), .14*math.sin(a), 1.635), (.625*math.cos(a), .625*math.sin(a), 1.625), .007, .007, GR, 4, False)
            o.block(1.0, 1.08, -.45, .25, .4, 1.2, GR); o.tube((-1.0, .4, .5), (-1.45, .4, .5), .04, .04, RUST, 6); o.tube((-1.45, .4, .5), (-1.45, .4, -.1), .04, .04, RUST, 6)
        o.finish(name)
    # cooling tower: 3.4 m square on steel legs, louvred sides with the water behind them, a 2.5 m fan in its stack
    for name, near in (('tower', True), ('towerlo', False)):
        o = K(); o.block(-1.7, 1.7, -1.7, 1.7, .9, 1.35, GV); o.block(-1.62, 1.62, -1.62, 1.62, 1.35, 2.5, DK); lid(o, [(-1.72, -1.72), (1.72, -1.72), (1.72, 1.72), (-1.72, 1.72)], 2.5, 3.3, [(0, 0)], 1.5, PT, GV)
        for x in (-1.5, 0, 1.5):
            for y in (-1.5, 1.5): o.block(x-.07, x+.07, y-.07, y+.07, 0, .9, GR)
        for k in range(4 if near else 0):
            with o.at(0, 0, 0, k*math.pi/2):
                for i in range(8): z = 1.48+i*.135; o.poly([(-1.6, -1.63, z+.06), (1.6, -1.63, z+.06), (1.6, -1.76, z-.05), (-1.6, -1.76, z-.05)], PT)
                for x in (-1.66, 1.66): o.block(x-.05, x+.05, -1.76, -1.6, 1.3, 2.55, GV)
        n = 36 if near else 12; o.rev([(1.55, 3.3), (1.36, 3.55), (1.32, 3.9), (1.40, 4.05), (1.36, 4.05), (1.27, 3.9), (1.27, 3.35)], GV, n); o.rev([(1.27, 3.5), (.001, 1.9)], DK, n)
        if near:
            for s in (-1, 1): o.tube((s*.05, -1.3, 3.62), (s*.05, 1.3, 3.62), .035, .035, GR, 6)
            for i in range(9): o.tube((1.80, -.22, 1.0+i*.29), (1.80, .22, 1.0+i*.29), .016, .016, GR, 5)
            for y in (-.22, .22): o.tube((1.80, y, 0), (1.80, y, 4.3), .022, .022, GR, 6)
            o.tube((-1.7, -.9, 1.1), (-2.3, -.9, 1.1), .11, .11, RUST, 9); o.tube((-2.3, -.9, 1.1), (-2.3, -.9, -.1), .11, .11, RUST, 9)
        o.finish(name)
    # blades of unit radius: pitched, a little wider towards the tip, around a hub
    for name, blades, hub, wide, pitch in (('blades', 5, .24, .40, .50), ('blades4', 6, .16, .27, .34)):
        o = K(); o.rev([(.001, .07), (hub*.8, .06), (hub, .02), (hub, -.08)], GR, 14)
        for i in range(blades):
            a = tau*i/blades; r = Vector((math.cos(a), math.sin(a), 0)); t = Vector((-r.y, r.x, 0)); P = []
            for u in (0, .25, .5, .75, 1):
                R_ = hub*.9+(.97-hub*.9)*u; w = wide*(.62+.38*u)*(1 if u < 1 else .82); th = pitch*(1.25-.5*u); c, s = math.cos(th), math.sin(th); P.append([r*R_+t*(q*w*c)+Vector((0, 0, q*w*s+.05*(1-4*q*q))) for q in (-.5, 0, .5)])
            for A, B in zip(P, P[1:]):
                for j in (0, 1): o.poly([A[j], A[j+1], B[j+1], B[j]], BL, True)
        o.finish(name)
