"""Helsinki in December: the lights over Aleksanterinkatu, the spruce and the market on Senate Square, and ploughed snow for the kerbs. Called from build_landmarks.py.
Map axes: x east, y north. Shown in winter only (`only` in cities.json); src/weather.ts has the same street and square for the light they give."""
from helsinki import *
from blendkit import LIGHTS
BULB = mat((2.4, 1.36, .56), .5, SIGN); STAR = mat((2.6, 1.75, .95), .5, SIGN); FIR = mat((.020, .050, .024), .9); WIRE = mat((.03, .03, .03), .6); REDP = mat((.30, .035, .025), .75); WOODY = mat((.20, .115, .06), .8); SNOW = mat((.80, .84, .90), .9); COUNTER = mat((1.5, .82, .34), .5, SIGN); GOODS = [mat(c, .7) for c in ((.45, .06, .04), (.50, .36, .12), (.10, .20, .10), (.55, .50, .42))]; RED = mat((1.7, .10, .06), .5, SIGN)
A, B = Vector((-204, -459.8)), Vector((262, -437.0)); TREE = (352.8, -356.0); SQUARE = (355, -399)
def bulb(o, p, r, m=BULB): x, y, z = p; q = [(x+r, y, z), (x, y+r, z), (x-r, y, z), (x, y-r, z)]; [o.poly([q[i], q[(i+1) % 4], (x, y, z+s*r)][::s], m) for i in range(4) for s in (1, -1)]
def halo(kind, p): LIGHTS.setdefault(kind, []).extend((round(p[0], 2), round(p[2], 2), round(-p[1], 2)))
def star(o, c, r, u):
    """Eight-pointed star of light in the plane of `u` and the vertical."""
    P = [(c[0]+u.x*k*math.cos(a), c[1]+u.y*k*math.cos(a), c[2]+k*math.sin(a)) for k, a in ((r*(1 if i % 4 == 0 else .72 if i % 2 == 0 else .30), math.pi/2+tau*i/16) for i in range(16))]
    for p, q in zip(P, P[1:]+P[:1]): o.tube(p, q, .035, .035, STAR, 4)
    for i in range(0, 16, 2): o.tube(c, P[i], .02, .02, STAR, 3)
def joulu():
    o = K(); d = (B-A).normalized(); n = Vector((-d.y, d.x)); L = (B-A).length; N = round(L/22); R = o.R
    for k in range(N+1):
        c = A+d*(L*k/N); W = 9.4; sag = 1.5; z0 = 10.6; at = lambda t: (c.x+n.x*W*t, c.y+n.y*W*t, z0-sag*(1-t*t)); T = [i/18*2-1 for i in range(19)]
        for a, b in zip(T, T[1:]): o.tube(at(a), at(b), .15, .15, FIR, 5, False)
        for i in range(120): t = R.uniform(-1, 1); p = Vector(at(t)); g = Vector((R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(-1, .7))).normalized()*.34; w = Vector((g.y, -g.x, .02)).normalized()*.07; o.poly([p-w, p+w, p+g], FIR)
        for i in range(52): p = at((i+.5)/26-1); bulb(o, (p[0], p[1], p[2]-.17), .055)
        for t, drop in ((-.72, 1.3), (-.48, 2.0), (-.24, 1.4), (.24, 1.4), (.48, 2.0), (.72, 1.3)):       # strings of bulbs hanging down, like a curtain
            p = at(t); o.tube((p[0], p[1], p[2]-drop), p, .012, .012, WIRE, 3, False); [bulb(o, (p[0], p[1], p[2]-.25-i*.2), .045) for i in range(int(drop/.2))]; bulb(o, (p[0], p[1], p[2]-drop-.1), .13, STAR); halo('string', (p[0], p[1], p[2]-drop*.6))
        m = at(0); star(o, (m[0], m[1], m[2]-1.35), 1.15, n); halo('string', (m[0], m[1], m[2]-1.35)); [halo('string', at(t)) for t in (-.9, .9)]
        if k % 2 == 0: halo('glowpool', (c.x, c.y, .16))
    # the spruce
    X, Y = TREE; H = 19.0; o.tube((X, Y, 0), (X, Y, 3.2), .34, .28, WOODY, 10); o.tube((X, Y, 3), (X, Y, H-.4), .27, .03, WOODY, 7, False); o.rev([(2.4, 0), (2.4, .55), (0, .6)], SNOW, 20, (X, Y))
    for i in range(46):
        f = i/45; z = 2.0+(H-2.4)*f**.92; r = 4.6*(1-f)**.86+.22; m = max(6, int(r*5.4))
        for j in range(m):
            a = tau*(j+R.random()*.6)/m+i*2.4; q = r*R.uniform(.82, 1.06); w = min(.62, .22+q*.13); u = Vector((math.cos(a), math.sin(a), 0)); s = Vector((-u.y, u.x, 0)); b = Vector((X, Y, z+.35)); t = Vector((X, Y, z-.10*q-.12))+u*q; h = (b+t)/2+Vector((0, 0, .10))
            for k in (-1, 1): o.poly([b, h+s*w*k-Vector((0, 0, .16)), t] if k > 0 else [b, t, h+s*w*k-Vector((0, 0, .16))], FIR); 
            if R.random() < .42: e = Vector((0, 0, .06)); o.poly([b+e, h+s*w*.55-Vector((0, 0, .05))+e, t+e], SNOW)
            if j % 2 == 0: bulb(o, tuple(t+Vector((0, 0, .07))), .07)
    [halo('string', (X+(4.6*(1-f)**.86+.3)*math.cos(f*61), Y+(4.6*(1-f)**.86+.3)*math.sin(f*61), 2+(H-2.4)*f)) for f in (i/52 for i in range(52))]; star(o, (X, Y, H+.7), 1.0, Vector((1, 0))); star(o, (X, Y, H+.7), 1.0, Vector((0, 1))); halo('string', (X, Y, H+.7)); halo('glowpool', (X, Y, .2)); halo('glowpool', (X+3, Y-6, .2))
    # Tuomaan Markkinat: rings of red huts around the emperor
    for r, m, off in ((17.5, 16, 0), (29.5, 28, .5)):
        for i in range(m):
            a = tau*(i+off)/m; x, y = SQUARE[0]+r*math.cos(a), SQUARE[1]+r*math.sin(a)
            if abs(math.sin(a)) > .985 or abs(math.cos(a)) > .992: continue        # ways through
            with o.at(x, y, .16, a+math.pi/2+(math.pi if r > 20 else 0)):      # counters face the lane between the rings
                o.block(-1.5, 1.5, .2, 1.2, 0, 2.25, REDP); o.block(-1.5, -1.4, -1.0, .2, 0, 2.25, REDP); o.block(1.4, 1.5, -1.0, .2, 0, 2.25, REDP); o.block(-1.45, 1.45, -1.0, -.92, 0, 1.02, REDP); o.block(-1.55, 1.55, -1.25, -.7, 1.02, 1.08, WOODY); o.poly([(-1.38, .17, 1.05), (1.38, .17, 1.05), (1.38, .17, 2.15), (-1.38, .17, 2.15)], COUNTER)
                for j in range(9): u = -1.3+j*.3; h = R.uniform(.1, .32); o.block(u, u+.22, -1.1, -.85, 1.08, 1.08+h, R.choice(GOODS))
                for s in (-1, 1): o.poly([(-1.8, s*1.65, 2.02), (1.8, s*1.65, 2.02), (1.8, 0, 3.15), (-1.8, 0, 3.15)][::s], WOODY); o.poly([(-1.84, s*1.72, 2.17), (1.84, s*1.72, 2.17), (1.84, 0, 3.36), (-1.84, 0, 3.36)][::s], SNOW); o.poly([(-1.84, s*1.72, 2.02), (1.84, s*1.72, 2.02), (1.84, s*1.72, 2.17), (-1.84, s*1.72, 2.17)][::s], SNOW)
                for s in (-1, 1): o.poly([(s*1.8, -1.65, 2.02), (s*1.8, 1.65, 2.02), (s*1.8, 0, 3.15)], REDP); [o.poly([(s*1.84, t*1.72, 2.0), (s*1.84, 0, 3.15), (s*1.84, 0, 3.36), (s*1.84, t*1.72, 2.17)], SNOW) for t in (-1, 1)]
                for j in range(13): bulb(o, (-1.8+j*.3, -1.75, 1.98), .045)
                q = o.M @ Vector((0, -1.5, 2.1)); halo('string', q)
        for i in range(m if r > 20 else 0):       # bulbs from hut to hut
            a0, a1 = tau*(i+off)/m, tau*(i+off+1)/m; p, q = [(SQUARE[0]+(r-1)*math.cos(a), SQUARE[1]+(r-1)*math.sin(a), 3.5) for a in (a0, a1)]
            for j in range(12): t = (j+.5)/12; bulb(o, tuple(u+(v-u)*t-(0 if k < 2 else 1.6*t*(1-t)) for k, (u, v) in enumerate(zip(p, q))), .05)
    for i in range(10): a = tau*i/10; halo('glowpool', (SQUARE[0]+23*math.cos(a), SQUARE[1]+23*math.sin(a), .2))
    o.finish('joulu')
def banks():
    """Snow ploughed up against the kerb: lengths of 4 m that overlap, x along the street."""
    for v in range(3):
        for lo in (False, True):
            o = K(); r = random.Random(40+v); nx, ny = (4, 3) if lo else (16, 7); S = mat((.74, .775, .83), .95); G = mat((.46, .45, .44), .95); bump = [r.uniform(.72, 1.25) for _ in range(9)]
            def hgt(i, j):
                x, t = i/nx, j/ny*2-1; k = x*8; b = bump[int(k)]+(bump[min(8, int(k)+1)]-bump[int(k)])*(k % 1); e = min(1, min(x, 1-x)*5.5)**.7; y = t*.62*(.86+.2*math.sin(x*9+v*2))*(.55+.45*e); return ((x-.5)*4.5, y+.07*math.sin(x*5+v), max(0, 1-abs(t)**1.7)*.46*b*e-.02+(0 if lo or abs(t) > .9 else r.uniform(-.03, .035)))
            V = [[hgt(i, j) for j in range(ny+1)] for i in range(nx+1)]
            for i in range(nx):
                for j in range(ny): o.poly([V[i][j], V[i+1][j], V[i+1][j+1], V[i][j+1]], G if not lo and (j in (0, ny-1) or r.random() < .06) else S, True)
            o.finish(f'bank{v}'+('lo' if lo else ''))
