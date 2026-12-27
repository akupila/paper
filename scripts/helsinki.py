"""Helsinki: the balloon you start from and the landmarks, to the footprints and heights in OpenStreetMap. Called from build_landmarks.py.
Each model stands with its own axes along Blender's x and y and is put in place and turned in cities.json. Those with a `ring` keep the map's axes: x east, y north.
preview: $BLENDER --background --python scripts/helsinki.py -- preview out cathedral [x,y,z:x,y,z:fov ...]"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blendkit import *
from arc import Fast, figure, fuse, place
from mathutils import noise
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); tau = math.tau
WHITE = mat((.90, .885, .845), .78, CARVED); CREAM = mat((.70, .66, .57), .8, CARVED); GRAN = mat((.30, .285, .27), .85, FLOOD); PINK = mat((.38, .27, .225), .85, FLOOD); GREY = mat((.40, .385, .355), .85, FLOOD); ROCK = mat((.27, .235, .215), .92); STEP = mat((.50, .48, .45), .85); RISER = mat((.31, .30, .285), .9)
COPPER = mat((.255, .40, .335), .58); DARK = mat((.105, .115, .115), .5); ZINC = mat((.30, .32, .33), .5); GOLD = mat((.92, .60, .16), .24, METAL); BRONZE = mat((.10, .13, .11), .5); BRICK = mat((.37, .125, .072), .86, CARVED); BAND = mat((.52, .41, .30), .85, CARVED)
PANE = mat((.03, .036, .042), .06, GLASS); GLOW = mat((.36, .215, .095), .5, SIGN); LAMP = mat((1.0, .70, .40), .5, SIGN); OAK = mat((.16, .085, .045), .6); IRON = mat((.05, .05, .055), .5); WOOD = mat((.42, .235, .105), .65); SNOWY = mat((.80, .80, .78), .5)
_raw = {}
def ring(id, c=(0, 0)):
    """Outline of a map object, as (x, y) metres east and north of `c` (game coordinates, north up)."""
    if not _raw:
        cfg = json.load(open(ROOT+'/cities.json'))['helsinki']; k = 111320*math.cos(math.radians(cfg['lat'])); _raw['f'] = lambda g: ((g['lon']-cfg['lon'])*k, (g['lat']-cfg['lat'])*110950)
        for e in json.load(open(ROOT+'/data/raw/helsinki/core.json'))['elements']: _raw[e['id']] = e
    e = _raw[id]; g = e['geometry'] if 'geometry' in e else [p for m in e['members'] if m['role'] == 'outer' for p in m['geometry']]
    P = [(x-c[0], y-c[1]) for x, y in map(_raw['f'], g)][:-1]; return ccw(P)
def ccw(P): return P if sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(P, P[1:]+P[:1])) > 0 else P[::-1]
def rect(x0, x1, y0, y1): return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
def ngon(r, n, a0=0, c=(0, 0)): return [(c[0]+r*math.cos(a0+tau*i/n), c[1]+r*math.sin(a0+tau*i/n)) for i in range(n)]

class K(Fast):
    """Everything passes through the matrix M, so a part can be drawn once and repeated on every side."""
    def __init__(s): super().__init__(); s.M = Matrix(); s.stack = []; s.R = random.Random(5); s.bm.verts.layers.float.new('dirt')
    def at(s, x=0, y=0, z=0, a=0): s.stack.append(s.M); s.M = s.M @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(a, 4, 'Z'); return s
    def __enter__(s): return s
    def __exit__(s, *a): s.M = s.stack.pop()
    def v(s, p): return s.bm.verts.new(s.M @ Vector(p))
    def poly(s, P, m, smooth=False): f = s.bm.faces.new([s.v(p) for p in P]); f.material_index = s.slot(m); f.smooth = smooth
    def tube(s, a, b, r0, r1, m, n=8, caps=True): s.cyl(s.M @ Vector(a), s.M @ Vector(b), r0, r1, m, n, caps)
    def block(s, x0, x1, y0, y1, z0, z1, m, top=None): s.prism(rect(x0, x1, y0, y1), z0, z1, m, top)
    def prism(s, P, z0, z1, m, top=None, under=False):
        P = ccw(P); n = len(P)
        for i in range(n): a, b = P[i], P[(i+1) % n]; s.poly([(*a, z0), (*b, z0), (*b, z1), (*a, z1)], m)
        s.poly([(*p, z1) for p in P], top or m)
        if under: s.poly([(*p, z0) for p in P[::-1]], m)
    def mould(s, P, prof, m, closed=True):
        """Profile [(out, z)] along a path that keeps the building on its left; corners are mitred."""
        n = len(P); P = [Vector(p) for p in P]; rows = []
        for i, p in enumerate(P):
            N = [Vector(((q-r).y, -(q-r).x)).normalized() for r, q in ((P[i-1] if closed or i else None, p), (p, P[(i+1) % n] if closed or i < n-1 else None)) if r is not None and q is not None]
            w = sum(N, Vector((0, 0))); w = w*len(N)/max(w.length_squared, .4) if len(N) > 1 else N[0]; rows.append([s.v((p.x+w.x*u, p.y+w.y*u, z)) for u, z in prof])
        k = s.slot(m)
        for i in range(n if closed else n-1):
            for j in range(len(prof)-1): s.bm.faces.new((rows[i][j], rows[(i+1) % n][j], rows[(i+1) % n][j+1], rows[i][j+1])).material_index = k
    def rev(s, prof, m, n=32, c=(0, 0), a0=0, a1=tau, matf=None):
        """Turned body. Profile [(r, z)]; edges sharper than about 35 degrees stay crisp."""
        full = a1-a0 > tau-1e-6; run = [prof[0]]; runs = []
        for i in range(1, len(prof)):
            run.append(prof[i])
            if i < len(prof)-1:
                a, b = Vector(prof[i])-Vector(prof[i-1]), Vector(prof[i+1])-Vector(prof[i])
                if a.length > 0 and b.length > 0 and a.angle(b) > .6: runs.append(run); run = [prof[i]]
        runs.append(run); cnt = n if full else n+1
        for r_ in runs:
            V = [[s.v((c[0]+max(r, .001)*math.cos(a0+(a1-a0)*i/n), c[1]+max(r, .001)*math.sin(a0+(a1-a0)*i/n), z)) for i in range(cnt)] for r, z in r_]
            for A, B in zip(V, V[1:]):
                for i in range(n): f = s.bm.faces.new((A[i], A[(i+1) % cnt], B[(i+1) % cnt], B[i])); f.material_index = s.slot(matf(i) if matf else m); f.smooth = n > 10
    def gable(s, x0, x1, y0, y1, z0, z1, roof, end, over=.35):
        """Pitched roof, ridge along y."""
        c = (x0+x1)/2; k = (z1-z0)/(x1-c); a, b, e = x0-over, x1+over, z0-over*k
        for y in (y0, y1): s.poly([(x0, y, z0), (x1, y, z0), (c, y, z1)], end)
        for dz in (0, .16): s.poly([(a, y0-over, e+dz), (c, y0-over, z1+dz), (c, y1+over, z1+dz), (a, y1+over, e+dz)], roof); s.poly([(b, y0-over, e+dz), (c, y0-over, z1+dz), (c, y1+over, z1+dz), (b, y1+over, e+dz)], roof)
        for y in (y0-over, y1+over):
            for x in (a, b): s.poly([(x, y, e), (c, y, z1), (c, y, z1+.16), (x, y, e+.16)], roof)
    def hip(s, x0, x1, y0, y1, z0, z1, m, f=1.):
        w = min(x1-x0, y1-y0)/2*f; q = [(x0+w, y0+w, z1), (x1-w, y0+w, z1), (x1-w, y1-w, z1), (x0+w, y1-w, z1)]; b = [(*p, z0) for p in rect(x0, x1, y0, y1)]
        for i in range(4):
            P = [b[i], b[(i+1) % 4], q[(i+1) % 4], q[i]]; P = [p for j, p in enumerate(P) if (Vector(p)-Vector(P[j-1])).length > 1e-3]; s.poly(P, m)
        if (x1-x0-2*w) > .01 and (y1-y0-2*w) > .01: s.poly(q, m)
    def win(s, a, b, u, z, w, h, arch=False, trim=WHITE, pane=None, t=.16, d=.12, bars=0, sill=True):
        """Window in the wall from a to b (building on the left), u metres along it, with its surround."""
        a, b = Vector(a), Vector(b); e = (b-a).normalized(); n = Vector((e.y, -e.x)); q = a+e*u; pane = pane or (GLOW if s.R.random() < .42 else PANE)
        at = lambda x, y, o: (q.x+e.x*x+n.x*o, q.y+e.y*x+n.y*o, y); r = w/2
        out = [(-r, z), (r, z)]+([(r*math.cos(t_), z+h-r+r*math.sin(t_)) for t_ in (math.pi*i/8 for i in range(9))] if arch else [(r, z+h), (-r, z+h)]); s.poly([at(x, y, .03) for x, y in out], pane)
        if t:
            c = Vector((0, z+h*.45)); big = [(x*(1+t/r), z+h-r+(y-(z+h-r))*(1+t/r)) if arch and y > z+h-r-1e-6 else (x*(1+t/r), y+(t if y > z+.01 else 0)) for x, y in out]; m = len(out); k = s.slot(trim)
            I, O, W = [[s.v(at(x, y, o)) for x, y in P] for P, o in ((out, d), (big, d), (big, 0))]
            for i in range(1, m): j = (i+1) % m; s.bm.faces.new((I[i], O[i], O[j], I[j])).material_index = k; s.bm.faces.new((O[i], W[i], W[j], O[j])).material_index = k
            if sill: P = [(-r-t*1.6, z-.16), (r+t*1.6, z-.16), (r+t*1.6, z), (-r-t*1.6, z)]; s.poly([at(x, y, d+.1) for x, y in P], trim); s.poly([at(-r-t*1.6, z, 0), at(-r-t*1.6, z, d+.1), at(r+t*1.6, z, d+.1), at(r+t*1.6, z, 0)], trim)
        for i in range(bars): x = -r+w*(i+1)/(bars+1); s.poly([at(x-.05, z, .06), at(x+.05, z, .06), at(x+.05, z+h-(r*.35 if arch else 0), .06), at(x-.05, z+h-(r*.35 if arch else 0), .06)], trim)
        if bars:
            for i in range(1, max(2, int(h/1.5))): y = z+h*i/max(2, int(h/1.5)); s.poly([at(-r, y-.045, .06), at(r, y-.045, .06), at(r, y+.045, .06), at(-r, y+.045, .06)], trim)
    def windows(s, P, rows, gap=3.4, m=WHITE, skip=(), first=2.2, **kw):
        """Rows [(z, width, height, arch)] of windows on every side of an outline."""
        n = len(P)
        for i in range(n):
            a, b = Vector(P[i]), Vector(P[(i+1) % n]); L = (b-a).length
            if L < 2.6 or i in skip: continue
            k = max(1, int((L-1.0)/gap))
            for j in range(k):
                for z, w, h, arch in rows: s.win(a, b, L*(j+.5)/k, z, w, h, arch, m, **kw)
    def column(s, x, y, z0, z1, r, m=WHITE, n=16, leaves=True, cap=None):
        H = z1-z0; ch = 2.2*r; cap = cap or m; s.block(x-r*1.35, x+r*1.35, y-r*1.35, y+r*1.35, z0, z0+r*.35, m)
        s.rev([(r*1.3, z0+r*.35), (r*1.36, z0+r*.5), (r*1.3, z0+r*.65), (r*1.08, z0+r*.75), (r*1.16, z0+r*.88), (r*1.02, z0+r*1.02), (r, z0+H*.33), (r*.93, z0+H*.7), (r*.85, z1-ch-r*.1), (r*.95, z1-ch-r*.05), (r*.84, z1-ch)], m, n, (x, y))
        s.rev([(r*.82, z1-ch), (r*.86, z1-ch*.55), (r*1.16, z1-r*.28)], cap, n, (x, y)); s.block(x-r*1.2, x+r*1.2, y-r*1.2, y+r*1.2, z1-r*.28, z1, cap)
        if leaves:
            for row, (k, q0, q1, o) in enumerate(((8, 0, .48, 1.16), (8, .28, .82, 1.34))):
                for i in range(k): t = tau*(i+.5*row)/k; c, e = math.cos(t), math.sin(t); s.tube((x+c*r*.88, y+e*r*.88, z1-ch*(1-q0)), (x+c*r*o, y+e*r*o, z1-ch*(1-q1)), r*.20, r*.12, cap, 4)
    def cross(s, x, y, z, h, m=GOLD, a=0, t=None):
        t = t or h*.045; c, e = math.cos(a), math.sin(a); s.tube((x, y, z), (x, y, z+h), t, t, m, 6); s.tube((x-c*h*.27, y-e*h*.27, z+h*.66), (x+c*h*.27, y+e*h*.27, z+h*.66), t, t, m, 6)
    def onion(s, x, y, z, r, m=GOLD, n=16, cross=None):
        s.rev([(r*.55, z), (r*.62, z+r*.15), (r*.95, z+r*.55), (r, z+r*.85), (r*.90, z+r*1.25), (r*.60, z+r*1.75), (r*.28, z+r*2.2), (r*.08, z+r*2.7), (0, z+r*2.8)], m, n, (x, y)); s.cross(x, y, z+r*2.6, cross or r*2.2)
    def finish(s, name): done(name, s)

ENT = lambda z, h, d: [(0, z), (d*.10, z), (d*.10, z+h*.30), (d*.18, z+h*.32), (d*.06, z+h*.36), (d*.06, z+h*.62), (d*.3, z+h*.68), (d*.85, z+h*.74), (d*.9, z+h*.84), (d, z+h*.92), (d, z+h), (0, z+h+d*.15)]      # architrave, frieze, cornice

def cathedral():
    """Tuomiokirkko on its granite terrace, with the great steps down to Senate Square and the statue of Alexander II in the middle of it. Origin: centre of the dome; Senate Square lies towards -y."""
    o = K(); Z = 7.8
    apostle = lambda c: figure(c, (0, 0, 1.5), 3.1, hands=((-.17, .12, .10), (.20, .10, .06)), feet=((-.06, .05, -.48), (.07, .0, -.48)), robe=1, hold=(1, (.05, 0, 1), .5, .42), seed=3); saints = []
    # terrace, steps and pavilions
    X0, X1 = -33.2, 31.0; lip = [(0, Z-.5), (.25, Z-.4), (.25, Z), (0, Z)]; T = [(-37.8, 37), (-37.8, -39.9), (-56.2, -39.9), (-56.2, -53.3), (X0, -53.3), (X0, -40), (X1, -40), (X1, -53.6), (55.2, -53.6), (55.2, -38.6), (32.6, -38.6), (32.6, -15), (31.5, -15), (31.5, 37)]
    o.prism(T, -.5, Z, GRAN, STEP); o.mould(T[1:6], lip, STEP, False); o.mould(T[6:14]+[T[0], T[1]], lip, STEP, False)
    n = 46; run = 17/n; rise = Z/n
    for i in range(n): y = -40.03-run*(i+1); z = Z-rise*i; o.poly([(X0, y+run, z-rise), (X1, y+run, z-rise), (X1, y+run, z), (X0, y+run, z)], RISER); o.poly([(X0, y, z-rise), (X1, y, z-rise), (X1, y+run, z-rise), (X0, y+run, z-rise)], STEP)
    for x in (X0, X1): o.block(min(x, x-math.copysign(1.2, x)), max(x, x-math.copysign(1.2, x)), -57.6, -53.2, -.3, 1.7, GRAN); [o.tube((x-math.copysign(16*k, x), -40.4, Z+1), (x-math.copysign(16*k, x), -56.8, 1.1), .05, .05, IRON, 6) for k in (1, 1.7)]
    # lower court on the west side, a flight from the street and ten steps up to the church
    W = Z-1.7; o.prism([(-61.8, -39.8), (-37.9, -39.8), (-37.9, 37), (-61.8, 37)], -.5, W, GRAN, STEP); [o.block(-61.8+.33*i-4.6, -61.75, -14.5, 15, W*i/14-W/14, W*i/14, STEP) for i in range(1, 15)]; [o.block(-41.2+.34*i, -37.82, -32, 32, W, W+1.7*(i+1)/10, STEP) for i in range(10)]
    for cx, y0, y1 in ((-61.0, -53.2, -38.0), (59.7, -53.7, -38.0)):
        with o.at(cx, (y0+y1)/2):
            w, d = 4.8, (y1-y0)/2; P = rect(-w, w, -d, d); o.prism(P, -.4, 12.6, WHITE); o.mould(P, [(0, 0), (.3, 0), (.3, 6.0), (.18, 6.3), (0, 6.3)], GRAN); o.mould(P, ENT(11.2, 1.5, .75), WHITE); o.gable(-w-.6, w+.6, -d-.5, d+.5, 12.75, 14.9, COPPER, WHITE, .1); o.windows(P, [(7.6, 1.25, 2.9, False)], 3.0, bars=1); o.windows(P, [(2.2, 1.1, 2.2, False)], 3.0, GRAN, d=.38)
            for u in np.linspace(-w+.45, w-.45, 4): o.block(u-.35, u+.35, -d-.2, -d, 6.3, 11.2, WHITE)
            for u in np.linspace(-d+.45, d-.45, 6): [o.block(min(s_*w, s_*(w+.2)), max(s_*w, s_*(w+.2)), u-.35, u+.35, 6.3, 11.2, WHITE) for s_ in (-1, 1)]
    for x0, x1, y in ((-56, X0, -53.0), (X1, 55, -53.3)):      # railing along the terraces
        k = int((x1-x0)/1.4); [o.tube((x0+(x1-x0)*i/k, y, Z), (x0+(x1-x0)*i/k, y, Z+1), .045, .045, IRON, 5) for i in range(k+1)]; [o.tube((x0, y, Z+h), (x1, y, Z+h), .04, .04, IRON, 5) for h in (.55, 1)]
    with o.at(0, 0, Z):
        for k in range(4):
            with o.at(a=k*math.pi/2):
                A = [(-11.2, -10), (-11.2, -24.6), (11.2, -24.6), (11.2, -10)]; o.block(-11.2, 11.2, -24.6, -8, 0, 21.6, WHITE); path = [(-11.2, -10), (-11.2, -24.6), (11.2, -24.6), (11.2, -10)]
                o.mould(path, [(0, 0), (.55, 0), (.55, .75), (.3, .95), (.3, 1.7), (0, 1.8)], GRAN, False); o.mould(path, ENT(14.3, 2.2, .95), WHITE, False); o.mould(path, [(0, 20.7), (.2, 20.8), (.5, 21.1), (.5, 21.5), (0, 21.6)], WHITE, False); o.gable(-11.2, 11.2, -24.4, -8, 21.6, 24.6, COPPER, WHITE, .4)
                for i, z in enumerate((0, .25, .5)): o.block(-13.4+i*.35, 13.4-i*.35, -31.6+i*.38, -24.6, z-.1, z+.25, STEP)
                for x in (-9.7, -5.82, -1.94, 1.94, 5.82, 9.7): o.column(x, -28.4, .75, 14.3, .74); o.block(x-.62, x+.62, -24.85, -24.6, .75, 14.3, WHITE)
                E = [(-10.7, -24.6), (-10.7, -29.4), (10.7, -29.4), (10.7, -24.6)]; o.block(-10.7, 10.7, -29.4, -24.6, 14.3, 16.5, WHITE); o.mould(E, ENT(14.3, 2.2, .95), WHITE, False)
                o.gable(-11.4, 11.4, -29.7, -13, 16.5, 20.7, COPPER, WHITE, .3)
                for s_ in (-1, 1):       # raking cornice
                    for d0, d1, u in ((-30.15, -29.6, .62), (-29.95, -29.6, 1.0)): o.poly([(s_*11.7, d0, 16.42), (0, d0, 20.86), (0, d0, 20.86-u), (s_*(11.7-u*2.6), d0, 16.42)], WHITE)
                    o.poly([(s_*11.8, -30.15, 16.55), (0, -30.15, 20.98), (0, -29.5, 20.98), (s_*11.8, -29.5, 16.55)], COPPER)
                a, b = (-11.2, -24.6), (11.2, -24.6); o.win(a, b, 11.2, .8, 2.9, 6.6, False, WHITE, OAK, .34, .25)
                for u in (3.44, 7.32, 15.08, 18.96): o.win(a, b, u, 2.6, 1.7, 4.8, False, WHITE, None, .22, .16, 1); o.win(a, b, u, 9.6, 1.7, 2.4, False, WHITE, None, .2, .14, 1)
                o.win(a, b, 11.2, 9.6, 1.7, 2.4, False, WHITE, None, .2, .14, 1)
                for a, b in (((-11.2, -16.6), (-11.2, -24.6)), ((11.2, -24.6), (11.2, -16.6))):
                    for u in (2.4, 5.8): o.win(a, b, u, 2.6, 1.7, 5.2, False, WHITE, None, .22, .16, 1); o.win(a, b, u, 9.6, 1.7, 2.4, False, WHITE, None, .2, .14, 1)
                for x, z in ((-11.2, 16.7), (0, 20.9), (11.2, 16.7)): o.block(x-.75, x+.75, -30.0, -28.6, z-.4, z+.75, WHITE); saints.append(o.M @ Matrix.Translation((x, -29.3, z+.7)) @ Matrix.Rotation(math.pi, 4, 'Z'))
        # square attic under the dome
        q = 11.9; P = rect(-q, q, -q, q); o.prism(P, 14, 27.2, WHITE); o.mould(P, ENT(25.3, 2.0, .8), WHITE); o.hip(-q-.6, q+.6, -q-.6, q+.6, 27.3, 28.4, COPPER, .28)
        for sx in (-1, 1):       # the four smaller towers
            for sy in (-1, 1):
                with o.at(sx*12.9, sy*13.5):
                    P = rect(-3.5, 3.5, -3.5, 3.5); o.prism(P, 0, 25.6, WHITE); o.mould(P, [(0, 0), (.4, 0), (.4, .75), (.2, .95), (.2, 1.7), (0, 1.8)], GRAN); o.mould(P, ENT(14.3, 2.2, .7), WHITE); o.mould(P, ENT(24.2, 1.7, .7), WHITE); o.windows(P, [(3, 1.5, 5.0, False), (9.6, 1.5, 2.4, False), (18, 1.6, 4.4, True)], 9)
                    for x in (-2.9, 2.9):
                        for y in (-2.9, 2.9): o.block(x-.75, x+.75, y-.75, y+.75, 16.5, 24.2, WHITE)
                    o.rev([(3.15, 25.8), (3.15, 26.5), (2.45, 26.5), (2.45, 29.2), (2.95, 29.3), (3.1, 29.7), (3.1, 30.0), (2.8, 30.0)], WHITE, 24)
                    for i in range(8): t = tau*(i+.5)/8; o.tube((2.72*math.cos(t), 2.72*math.sin(t), 26.5), (2.72*math.cos(t), 2.72*math.sin(t), 29.3), .26, .22, WHITE, 8); t = tau*i/8; c, e = math.cos(t), math.sin(t); o.win((2.47*c+e*.6, 2.47*e-c*.6), (2.47*c-e*.6, 2.47*e+c*.6), .6, 26.9, .8, 2.0, True, WHITE, None, 0)
                    o.rev([(2.85*math.cos(t), 30.0+3.7*math.sin(t)) for t in (math.pi/2*i/9 for i in range(9))]+[(.42, 33.75)], COPPER, 24); stars(o, 2.87, 3.72, 30.0, 10, 3, .17); o.onion(0, 0, 33.6, .85, GOLD, 14, 2.4)
        # drum, dome and lantern
        o.rev([(9.3, 28.0), (9.3, 28.6), (8.6, 28.9), (8.6, 31.2), (8.9, 31.4), (8.9, 31.8), (6.95, 31.9), (6.95, 41.6)], WHITE, 48); o.rev([(7.95, 41.4), (8.0, 42.2), (7.85, 42.3), (7.85, 43.0), (8.3, 43.2), (8.75, 43.5), (8.8, 43.9), (7.7, 44.0), (7.7, 45.4), (7.95, 45.5), (7.95, 45.8), (7.2, 45.9)], WHITE, 48); o.rev([(6.9, 41.4), (7.95, 41.4)], WHITE, 48)
        for i in range(12):
            t = tau*(i+.5)/12; c, e = math.cos(t), math.sin(t)
            with o.at(7.45*c, 7.45*e, 0, t): o.column(0, 0, 31.9, 41.4, .52, WHITE, 12)
            t = tau*i/12; c, e = math.cos(t), math.sin(t); o.win((6.97*c+e, 6.97*e-c), (6.97*c-e, 6.97*e+c), 1, 33.4, 1.75, 6.2, True, WHITE, None, .24, .2, 1)
        prof = [(7.25*math.cos(t)**.92 if t < 1.5 else 0, 45.9+7.4*math.sin(t)) for t in (math.pi/2*i/16 for i in range(16))]; o.rev(prof+[(1.55, 53.35)], COPPER, 48); stars(o, 7.29, 7.44, 45.9, 24, 6, .30)
        for i in range(24):
            t = tau*(i+.5)/24
            for (r0, z0), (r1, z1) in zip(prof, prof[1:]): o.tube((r0*math.cos(t), r0*math.sin(t), z0), (r1*math.cos(t), r1*math.sin(t), z1), .07, .07, COPPER, 4, False)
        o.rev([(2.0, 53.0), (2.0, 53.5), (1.0, 53.5), (1.0, 56.0), (1.75, 56.1), (1.8, 56.4), (1.4, 56.6), (1.1, 57.1), (.5, 57.5)], COPPER, 20)
        for i in range(8): t = tau*i/8; o.tube((1.5*math.cos(t), 1.5*math.sin(t), 53.5), (1.5*math.cos(t), 1.5*math.sin(t), 56.1), .15, .13, WHITE, 7)
        o.onion(0, 0, 57.3, 1.05, GOLD, 18, 3.6)
    place(o, fuse('apostle', apostle, .045, rough=.01), 420, saints, .8, tint=ZINC)
    # the Emperor in the middle of Senate Square, with Law, Light, Peace and Work around the pedestal
    with o.at(2, -113):
        for i in range(3): o.block(-4+i*.6, 4-i*.6, -4+i*.6, 4-i*.6, i*.25-.1, i*.25+.25, PINK)
        P = rect(-1.5, 1.5, -1.5, 1.5); o.prism(P, .7, 5.6, PINK); o.mould(P, [(0, .7), (.35, .7), (.35, 1.2), (0, 1.5)], PINK); o.mould(P, [(0, 5.0), (.3, 5.2), (.3, 5.5), (0, 5.7)], PINK)
        zar = lambda c: figure(c, (0, 0, 1.55), 3.2, hands=((-.17, .10, .02), (.22, .18, .20)), feet=((-.07, .04, -.49), (.08, .10, -.49)), cloak=-.6, seed=8); muse = lambda c: figure(c, (0, 0, 1.15), 2.6, hands=((-.18, .14, .12), (.20, .12, .22)), feet=((-.08, .16, -.38), (.10, .14, -.38)), robe=1, seed=9)
        M = o.M; place(o, fuse('zar', zar, .05, rough=.01), 900, [M @ Matrix.Translation((0, 0, 5.7)) @ Matrix.Rotation(math.pi, 4, 'Z')], .8, tint=BRONZE); place(o, fuse('muse', muse, .05, rough=.01), 600, [M @ Matrix.Rotation(k*math.pi/2, 4, 'Z') @ Matrix.Translation((0, 2.2, .75)) for k in range(4)], .8, tint=BRONZE)
    o.finish('cathedral')

def stars(o, r, h, z, n, rows, s):
    """Gilded stars scattered over a dome, as on both cathedrals of the Empire style."""
    for j in range(rows):
        t = .16+1.02*j/rows; k = max(6, round(n*math.cos(t)*.9))
        for i in range(k):
            a = tau*(i+.5*(j % 2))/k; ce, se, ct, st = math.cos(a), math.sin(a), math.cos(t), math.sin(t); p = Vector((r*ct*ce, r*ct*se, z+h*st)); N = Vector((ct*ce/r, ct*se/r, st/h)).normalized(); u = Vector((-se, ce, 0)); w = N.cross(u)
            o.poly([p+N*.04+(u*math.sin(q)+w*math.cos(q))*s*(1 if m % 2 == 0 else .42) for m, q in enumerate(tau*m/10 for m in range(10))], GOLD)

def rock(o, P, h, m=ROCK, seed=1, slope=.35, n=140, top=None):
    """Bare granite outcrop with a level top, from a rough outline."""
    P = [Vector(p) for p in P]; L = [(b-a).length for a, b in zip(P, P[1:]+P[:1])]; T = sum(L); C = sum(P, Vector((0, 0)))/len(P); R = []
    for i in range(n):
        u = T*i/n; j = 0
        while u > L[j]: u -= L[j]; j += 1
        R.append(P[j].lerp(P[(j+1) % len(P)], u/L[j]))
    R = [(R[i-1]+R[i]*2+R[(i+1) % n])/4 for i in range(n)]; rows = []
    for k, f in enumerate((0, .10, .28, .5, .72, .9, 1)):
        V = []
        for i, p in enumerate(R):
            a = (p-C).normalized(); q = Vector((p.x*.13, p.y*.13, f*h*.35+seed*7)); j = noise.noise(q)*2.6+noise.noise(q*3.1)*1.1; z = h*min(1, max(0, f+noise.noise(q*1.7+Vector((9, 0, 0)))*.16*(0 < f < 1))); d = -slope*h*f+j*(1 if f < 1 else .3); V.append(o.v((p.x+a.x*d, p.y+a.y*d, z if k else -.6)))
        rows.append(V)
    s = o.slot(m)
    for A, B in zip(rows, rows[1:]):
        for i in range(n): o.bm.faces.new((A[i], A[(i+1) % n], B[(i+1) % n], B[i])).material_index = s
    o.bm.faces.new(rows[-1]).material_index = o.slot(top or m)

def uspenski():
    """Uspenski cathedral: red brick, copper and thirteen gilded cupolas on the cliff of Katajanokka. Origin: the central tower; the porch looks to -y, the apse to +x."""
    o = K(); Z = 8.0; rock(o, [(-50, -14), (-38, -29), (-12, -31), (10, -32), (29, -28), (30.5, 0), (29, 24), (24, 33), (-10, 32), (-26, 26), (-40, 14), (-52, 4)], Z, seed=2, top=STEP)
    for i in range(26): o.block(-2.0, 3.2, -38.4+i*.36, -38.4+(i+1)*.36, -.3, (i+1)*Z/26, STEP)
    arches = lambda a, b, us, z, w, h: [o.win(a, b, u, z, w, h, True, BAND, None, .22, .16) for u in us]
    def turret(x, y, r, z0, z1, top, oni, n=8, sq=False):
        with o.at(x, y):
            P = ngon(r*(1.18 if sq else 1), 4 if sq else n, math.pi/4 if sq else math.pi/n); o.prism(P, z0, z1, BRICK); o.mould(P, [(0, z1-.9), (.10, z1-.9), (.10, z1-.6), (.28, z1-.3), (.34, z1), (0, z1+.05)], BAND)
            m = len(P)
            for i in range(m):
                a, b = Vector(P[i]), Vector(P[(i+1) % m]); L = (b-a).length; o.win(a, b, L/2, z1-1.0-min(3.2, (z1-z0)*.6), min(.62, L*.42), min(2.6, (z1-z0)*.52), True, BAND, None, .10, .08)
                e = (b-a)/L; nr = Vector((e.y, -e.x)); g = lambda x, z, d: (a.x+e.x*x+nr.x*d, a.y+e.y*x+nr.y*d, z); o.poly([g(L*.5+L*.5*math.cos(t), z1+L*.55*math.sin(t), .3) for t in (math.pi*j/8 for j in range(9))], BAND)      # kokoshnik
            o.rev([(r*1.16, z1), (r*.62, z1+(top-z1)*.55), (r*.34, top), (r*.34, top+.5)], COPPER, m if not sq else 8, a0=math.pi/n, a1=math.pi/n+tau); o.onion(0, 0, top+.4, oni, GOLD, 16)
    with o.at(0, 0, Z):
        P = rect(-8, 8, -8, 8); o.prism(P, 0, 19.5, BRICK, COPPER)
        for k in range(4):
            with o.at(a=k*math.pi/2):
                w, d = 7.6, 11.7; o.block(-w, w, -d, -7, 0, 14.6, BRICK); path = [(-w, -7), (-w, -d), (w, -d), (w, -7)]; o.mould(path, [(0, 0), (.45, 0), (.45, 1.1), (.2, 1.4), (0, 1.4)], GRAN, False)
                for z in (5.0, 9.6): o.mould(path, [(0, z), (.14, z+.03), (.14, z+.32), (0, z+.36)], BAND, False)
                o.mould(path, [(0, 13.6), (.12, 13.6), (.12, 14.0), (.36, 14.2), (.42, 14.7), (0, 14.7)], BAND, False); o.gable(-w, w, -d+.2, -6, 14.7, 20.6, COPPER, BRICK, .3)
                for i in range(12): x = -w+.5+(2*w-1)*i/11; o.block(x-.14, x+.14, -d-.22, -d, 13.1, 13.6, BAND)
                for x, r in ((-5.05, 2.35), (0, 2.6), (5.05, 2.35)):        # three round gables along the eaves
                    for q, y, m in ((r, -d-.10, BAND), (r*.80, -d-.16, BRICK), (r*.42, -d-.22, BAND)): o.poly([(x+q*math.cos(t), y, 14.7+q*math.sin(t)) for t in (math.pi*i/14 for i in range(15))], m)
                    o.poly([(x+r*math.cos(t), -d-.1, 14.7+r*math.sin(t)) for t in (0,)]*1+[(x-r, -d-.1, 14.7), (x-r, -d+1.6, 14.7), (x+r, -d+1.6, 14.7)], COPPER)
                a, b = (-w, -d), (w, -d)
                if k != 0: arches(a, b, (2.6, 6.2, 9.0, 12.6), 1.9, 1.0, 2.7)
                arches(a, b, (2.2, 3.7, 6.7, 8.5, 11.5, 13.0), 6.1, .85, 3.0); arches(a, b, (2.95, 7.6, 12.25), 10.5, 1.1, 2.4)
                for x in (-w+.35, -2.55, 2.55, w-.35): o.block(x-.35, x+.35, -d-.28, -d, 1.4, 13.6, BRICK)
                turret(0, -10.9, 1.55, 14, 24.2, 25.6, .78, sq=False)
                for s_ in (-1, 1): turret(s_*6.7, -12.6, 1.45, 0, 17.6, 21.2, .56)
                Q = [(7, -7), (7, -11), (9.2, -11), (11, -9.2), (11, -7)]; o.prism(Q, 0, 12.6, BRICK, COPPER); o.mould([Q[1], Q[2], Q[3], Q[4]], [(0, 11.7), (.12, 11.8), (.4, 12.3), (.4, 12.7), (0, 12.8)], BAND, False); arches(Q[2], Q[3], (.65, 1.9), 6.1, .7, 3.0); arches(Q[2], Q[3], (.65, 1.9), 1.9, .7, 2.6)
        # central tower: an octagon with tall windows under a steep tent
        P = ngon(6.75, 8, math.pi/8); o.prism(P, 18, 28.4, BRICK); o.mould(P, [(0, 19.6), (.2, 19.7), (.2, 20.1), (0, 20.2)], BAND); o.mould(P, [(0, 27.0), (.15, 27.1), (.15, 27.5), (.45, 27.9), (.55, 28.5), (0, 28.6)], BAND)
        for i in range(8):
            a, b = Vector(P[i]), Vector(P[(i+1) % 8]); L = (b-a).length; arches(a, b, (L*.32, L*.68), 21.2, 1.15, 5.0); e = (b-a)/L; nr = Vector((e.y, -e.x)); o.column(*(a*1.03), 20.1, 27.0, .34, BAND, 8, False)
            for q, d, m in ((L*.47, .42, BAND), (L*.36, .48, BRICK)): o.poly([(a.x+e.x*(L/2+q*math.cos(t))+nr.x*d, a.y+e.y*(L/2+q*math.cos(t))+nr.y*d, 28.5+q*1.05*math.sin(t)) for t in (math.pi*j/12 for j in range(13))], m)
        A = ngon(1, 8, math.pi/8)
        for (r0, z0), (r1, z1) in zip(((7.2, 28.5), (6.5, 29.4)), ((6.5, 29.4), (1.45, 38.6))):
            for i in range(8): j = (i+1) % 8; o.poly([(A[i][0]*r0, A[i][1]*r0, z0), (A[j][0]*r0, A[j][1]*r0, z0), (A[j][0]*r1, A[j][1]*r1, z1), (A[i][0]*r1, A[i][1]*r1, z1)], COPPER)
        for i in range(8): o.tube((A[i][0]*6.5, A[i][1]*6.5, 29.4), (A[i][0]*1.45, A[i][1]*1.45, 38.6), .13, .10, COPPER, 5)
        o.rev([(1.7, 38.4), (1.7, 38.8), (1.25, 39), (1.25, 40.3), (1.55, 40.5), (1.5, 40.8)], BAND, 16); o.onion(0, 0, 40.5, 1.75, GOLD, 24, 3.9)
        # apse
        o.rev([(5.0, 0), (5.0, 10.6), (5.4, 11.0), (5.4, 11.4), (4.4, 13.2), (2.6, 15.0), (0, 15.8)], BRICK, 20, (11.4, 0), -math.pi/2, math.pi/2, None); o.rev([(5.45, 11.42), (4.45, 13.3), (2.65, 15.1), (0, 15.95)], COPPER, 20, (11.4, 0), -math.pi/2, math.pi/2)
        for i in range(5): t = -1.2+2.4*i/4; c, e = math.cos(t), math.sin(t); arches((11.4+5.05*c+e, 5.05*e-c), (11.4+5.05*c-e, 5.05*e+c), (1,), 4.2, 1.1, 4.6)
        # porch with its bell tower
        o.block(-2.6, 3.8, -23.5, -11, 0, 6.4, BRICK); o.gable(-2.6, 3.8, -23.5, -11.5, 6.4, 8.8, COPPER, BRICK, .25)
        for a, b in (((-2.6, -12), (-2.6, -23)), ((3.8, -23), (3.8, -12))): arches(a, b, (2, 4.3, 6.6, 8.9), 2.0, .9, 2.8)
        with o.at(.6, -25.8):
            P = rect(-3.1, 3.1, -3.1, 3.1); o.prism(P, 0, 9.8, BRICK); o.mould(P, [(0, 0), (.4, 0), (.4, 1.1), (0, 1.4)], GRAN); o.mould(P, [(0, 9.0), (.35, 9.4), (.4, 9.9), (0, 10)], BAND); o.win((-3.1, -3.1), (3.1, -3.1), 3.1, .1, 2.3, 5.2, True, BAND, OAK, .5, .4); o.hip(-3.5, 3.5, -3.5, 3.5, 9.9, 11.4, COPPER, .35)
            P = rect(-2.1, 2.1, -2.1, 2.1); o.prism(P, 10, 16.2, BRICK); o.mould(P, [(0, 15.4), (.3, 15.8), (.35, 16.3), (0, 16.4)], BAND); o.windows(P, [(11.6, 1.7, 3.4, True)], 9, BAND, pane=IRON); o.hip(-2.5, 2.5, -2.5, 2.5, 16.3, 21.0, COPPER, .92); o.onion(0, 0, 20.8, .7, GOLD, 16)
    o.finish('uspenski')

def station():
    """Central railway station: Eliel Saarinen's granite, the copper-framed arch between four men holding lamps, and the clock tower. Origin: middle of the entrance hall; the square lies towards -y."""
    o = K(); C = (-242.4, -227.0); a = math.radians(3); rot = lambda P: [(x*math.cos(a)+y*math.sin(a), y*math.cos(a)-x*math.sin(a)) for x, y in P]; P = rot(ring(122595198, C)); H = 12.6
    o.prism(P, -.3, H, PINK, DARK); o.mould(P, [(0, 0), (.3, 0), (.3, 1.2), (0, 1.5)], GRAN); o.mould(P, [(0, H-.9), (.2, H-.8), (.45, H-.35), (.45, H+.1), (-.5, H+.15)], PINK); o.windows(P, [(2.2, 1.5, 3.4, False), (7.4, 1.5, 3.0, True)], 3.3, PINK, d=.08)
    def barrel(x0, x1, y0, y1, z0, h, along, m=COPPER, n=14):       # rounded copper roof
        c, w = ((y0+y1)/2, (y1-y0)/2+.4) if along == 'x' else ((x0+x1)/2, (x1-x0)/2+.4); prof = [(c-w*math.cos(math.pi*i/n), z0+h*math.sin(math.pi*i/n)**.8) for i in range(n+1)]; s0, s1 = (x0-.3, x1+.3) if along == 'x' else (y0-.3, y1+.3)
        pt = (lambda s, t: (s, *t)) if along == 'x' else (lambda s, t: (t[0], s, t[1]))
        for p, q in zip(prof, prof[1:]): o.poly([pt(s0, p), pt(s1, p), pt(s1, q), pt(s0, q)], m, True)
        for s in (s0, s1): o.poly([pt(s, t) for t in prof], m)
    barrel(-55, -11, -7.5, 11, H, 4.6, 'x'); barrel(11, 54, -4.5, 9, H, 4.2, 'x')
    # entrance block with the great arch
    o.block(-10.4, 10.4, -18.6, 17, 0, 16.2, PINK); o.mould([(-10.4, 17), (-10.4, -18.6), (10.4, -18.6), (10.4, 17)], [(0, 15.2), (.3, 15.4), (.6, 15.8), (.6, 16.3), (0, 16.4)], PINK, False); barrel(-10.4, 10.4, -18.2, 17, 16.2, 4.6, 'y')
    y = -18.6; A = lambda r, s, y: [(r*math.cos(t), y, s+r*math.sin(t)) for t in (math.pi*i/28 for i in range(29))]; S = 6.6
    for r0, r1, y0, y1, m in ((8.6, 7.9, y-1.5, y-1.5, PINK), (7.9, 7.9, y-1.5, y-1.1, PINK), (7.9, 7.3, y-1.1, y-1.1, COPPER), (7.3, 7.3, y-1.1, y-.6, COPPER), (7.3, 6.7, y-.6, y-.6, PINK), (6.7, 6.7, y-.6, y-.1, PINK), (8.6, 8.6, y-1.5, y, PINK)):
        F, G = A(r0, S, y0), A(r1, S, y1)
        for i in range(28): o.poly([F[i], F[i+1], G[i+1], G[i]], m)
        for s in (-1, 1): o.poly([(s*r0, y0, 0), (s*r0, y0, S), (s*r1, y1, S), (s*r1, y1, 0)], m)
    o.poly([(-6.7, y-.12, 3.6), (6.7, y-.12, 3.6), *A(6.7, S, y-.12)], GLOW)
    for i in range(-6, 7): x = i*.95; h = S+math.sqrt(max(0, 6.7**2-x*x)); o.block(x-.07, x+.07, y-.28, y-.1, 3.6, h, COPPER)
    for z in (5.2, 6.8, 8.4, 10.0, 11.6): w = 6.7 if z < S else math.sqrt(6.7**2-(z-S)**2); o.block(-w, w, y-.26, y-.1, z-.06, z+.06, COPPER)
    o.block(-7.2, 7.2, y-2.6, y, 3.2, 3.7, COPPER)
    for i in range(5): o.win((-6.7, y), (6.7, y), 1.35+i*2.67, 0, 2.0, 3.1, False, COPPER, OAK, .14, .2)
    bearer = lambda c: (figure(c, (0, .15, 3.1), 6.2, hands=((-.085, .235, .13), (.085, .235, .13)), feet=((-.07, .02, -.46), (.07, .02, -.46)), seed=2), [c.limb((s*.62+i*s*.13, .25, 0), (s*.30+i*s*.10, .30, 3.0), .20, .24) for s in (-1, 1) for i in range(3)], c.box((0, -.2, 2.6), (2.1, .9, 5.2), PINK))
    Ms = []
    for s in (-1, 1):
        o.rev([(3.9, 0), (3.9, 3.0), (4.1, 3.2), (4.1, 3.6), (3.6, 3.7), (3.6, 11.4), (3.9, 11.7), (3.9, 12.3), (0, 12.8)], PINK, 20, (s*14.6, y+.6), math.pi, tau)
        for d in (-1.55, 1.55): Ms.append(o.M @ Matrix.Translation((s*14.6+d, y-2.55, 3.6)) @ Matrix.Rotation(math.pi, 4, 'Z')); q = (s*14.6+d, y-4.35, 7.5); globe(o, 'station', q, .78)
    place(o, fuse('bearer', bearer, .075, rough=.02), 2600, Ms, 1.2, tint=mat((.40, .29, .245), .85, CARVED))
    # clock tower
    with o.at(49.0, 17.6):
        T = [(5.0, 0), (4.85, 22), (4.6, 33.6)]
        for (r0, z0), (r1, z1) in zip(T, T[1:]):
            for k in range(4):
                with o.at(a=k*math.pi/2): o.poly([(-r0, -r0, z0), (r0, -r0, z0), (r1, -r1, z1), (-r1, -r1, z1)], PINK)
        for k in range(4):
            with o.at(a=k*math.pi/2):
                for x in (-3.9, 3.9): o.block(x-.75, x+.75, -5.35, -4.3, 0, 35.2, PINK); o.hip(x-.75, x+.75, -5.35, -4.0, 35.2, 36.2, COPPER)
                for x in (-1.75, 0, 1.75): o.win((-5, -4.75), (5, -4.75), 5+x, 6, .8, 20, False, PINK, PANE, .14, .3, 0)
                o.rev([(0, 0)], PINK, 3) if False else None; f = -4.95
                o.poly([(2.25*math.cos(t), f, 30.2+2.25*math.sin(t)) for t in (tau*i/28 for i in range(28))], COPPER); o.poly([(1.95*math.cos(t), f-.06, 30.2+1.95*math.sin(t)) for t in (tau*i/28 for i in range(28))], mat((.52, .43, .28), .5, SIGN))
                for t, l, w in ((.9, 1.6, .07), (2.35, 1.1, .10)): c, e = math.cos(t), math.sin(t); o.poly([(-e*w, f-.12, 30.2+c*w), (c*l-e*w*.5, f-.12, 30.2+e*l+c*w*.5), (c*l+e*w*.5, f-.12, 30.2+e*l-c*w*.5), (e*w, f-.12, 30.2-c*w)], IRON)
                for i in range(12): t = tau*i/12; c, e = math.cos(t), math.sin(t); o.poly([(1.62*c-e*.05, f-.1, 30.2+1.62*e+c*.05), (1.86*c-e*.05, f-.1, 30.2+1.86*e+c*.05), (1.86*c+e*.05, f-.1, 30.2+1.86*e-c*.05), (1.62*c+e*.05, f-.1, 30.2+1.62*e-c*.05)], IRON)
        P = rect(-4.6, 4.6, -4.6, 4.6); o.mould(P, [(0, 33.2), (.4, 33.6), (.5, 34.3), (0, 34.4)], PINK); o.block(-4.1, 4.1, -4.1, 4.1, 34, 37.4, PINK); o.windows(rect(-4.1, 4.1, -4.1, 4.1), [(34.7, .8, 2.0, False)], 1.6, PINK, t=0)
        for (r0, z0), (r1, z1) in zip(((4.5, 37.4), (4.5, 37.9), (4.0, 39.6), (3.0, 41.2), (2.3, 42.0), (2.3, 44.2)), ((4.5, 37.9), (4.0, 39.6), (3.0, 41.2), (2.3, 42.0), (2.3, 44.2), (1.9, 45.4))):
            A8, B8 = [ngon(r*1.22, 8, math.pi/8) for r in (r0, r1)]
            for i in range(8): j = (i+1) % 8; o.poly([(*A8[i], z0), (*A8[j], z0), (*B8[j], z1), (*B8[i], z1)], COPPER)
        o.rev([(2.3, 45.3), (2.0, 46.2), (1.0, 47.2), (.35, 47.6), (.5, 48.0), (.3, 48.5), (0, 48.7)], COPPER, 16)
    o.finish('station')
def globe(o, name, p, r, m=LAMP):
    o.rev([(r*math.sin(t), p[2]-r*math.cos(t)) for t in (math.pi*i/10 for i in range(11))], m, 16, p[:2]); q = o.M @ Vector(p); LIGHTS.setdefault(name, []).extend((round(q.x, 2), round(q.z, 2), round(-q.y, 2)))

def stadium():
    """Olympic Stadium with its 72.7 m tower. Map axes; origin in the middle of the field."""
    o = K(); C = (-1031.1, 1557.0); out = ring(115728, C); n = 144; U = []
    for i in range(n):      # outline as seen from the middle
        t = tau*i/n; d = Vector((math.cos(t), math.sin(t))); best = 60
        for a, b in zip(out, out[1:]+out[:1]):
            a, b = Vector(a), Vector(b); e = b-a; x = d.x*e.y-d.y*e.x
            if abs(x) > 1e-6: s = (a.x*e.y-a.y*e.x)/x; u = (a.x*d.y-a.y*d.x)/x; best = max(best, s) if s > 0 and 0 <= u <= 1 else best
        U.append((d, best))
    U = [(d, sorted((U[i-2][1], U[i-1][1], b, U[(i+1) % n][1], U[(i+2) % n][1]))[2]) for i, (d, b) in enumerate(U)]; BOARD = mat((.36, .20, .095), .7, CARVED); SEAT = mat((.46, .47, .48), .7); GRASS_ = mat((.085, .15, .035), .95); TRACK = mat((.16, .20, .33), .8)
    R = lambda k, z: [(d.x*r*k if k <= 1 else d.x*(r+k-1), d.y*r*k if k <= 1 else d.y*(r+k-1), z) for d, r in U]
    def band(A, B, m, smooth=False):
        for i in range(n): j = (i+1) % n; o.poly([A[i], A[j], B[j], B[i]], m, smooth)
    o.poly(R(.56, .30), TRACK); o.poly([(p[0]*.86, p[1]*.88, .36) for p in R(.56, 0)], GRASS_); steps = [(.60+.36*i/16, 1.6+11.4*(i/16)**1.15) for i in range(17)]; band(R(.60, .2), R(.60, 1.6), WHITE)
    for (k0, z0), (k1, z1) in zip(steps, steps[1:]): band(R(k0, z0), R(k0, z1), SEAT); band(R(k0, z1), R(k1, z1), SEAT)
    band(R(1, -.3), R(1, 7.4), WHITE); band(R(1, 7.4), R(1.9, 7.6), WHITE); band(R(1.9, 7.6), R(1.9, 15.2), BOARD); band(R(1.9, 15.2), R(.96, 15.4), WHITE); band(R(.96, 13), R(.96, 15.4), WHITE); band(R(2.6, 17.4), R(.74, 19.0), WHITE, True); band(R(2.6, 17.1), R(.74, 18.7), DARK, True); band(R(.74, 18.7), R(.74, 19.0), WHITE); band(R(2.6, 17.1), R(2.6, 17.4), WHITE)
    for i in range(0, n, 3): d, r = U[i]; o.tube((d.x*r*.96, d.y*r*.96, 13), (d.x*r*.90, d.y*r*.90, 18.2), .16, .16, WHITE, 6)
    for i in range(0, n, 2): d, r = U[i]; e = Vector((-d.y, d.x)); p = d*(r+.05); o.win(p-e*1.4, p+e*1.4, 1.4, 1.2, 2.2, 2.6, False, WHITE, None, 0); o.win(p-e*1.4, p+e*1.4, 1.4, 4.9, 2.2, 1.5, False, WHITE, None, 0)
    with o.at(-1098.6-C[0], 1483.4-C[1], 0, math.radians(40)):       # a slab, a glazed stair in its round side, and the lookout on top
        P = rect(-2.3, 2.3, -4.0, 2.6); o.prism(P, 0, 72.0, WHITE); o.rev([(2.3, 0), (2.3, 67.5), (0, 68)], WHITE, 20, (0, 2.6), 0, math.pi); o.poly([(.7, -4.04, 3), (-.7, -4.04, 3), (-.7, -4.04, 66), (.7, -4.04, 66)], PANE)
        for i in range(21): z = 3+i*3; o.block(-.8, .8, -4.1, -4.0, z-.12, z+.12, WHITE)
        for i in range(20):
            for t in (.6, 1.2, 1.94, 2.54): c, e = math.cos(t), math.sin(t); o.win((2.32*c+e*.4, 2.6+2.32*e-c*.4), (2.32*c-e*.4, 2.6+2.32*e+c*.4), .4, 3+i*3.2, .55, 1.6, False, WHITE, None, 0)
        for z in (62.5, 66.0, 69.4): o.block(-3.2, 3.2, -5.2, 3.6, z, z+.28, WHITE); o.mould(rect(-3.15, 3.15, -5.15, 3.55), [(0, z+.28), (0, z+1.25), (-.1, z+1.25), (-.1, z+.28)], WHITE)
        o.block(-2.6, 2.6, -4.3, 2.9, 72.0, 72.7, WHITE); o.tube((0, 0, 72.7), (0, 0, 79), .09, .05, WHITE, 6)
    o.finish('stadium')

def kallio():
    """Kallio church, grey granite, at the end of the long street from the harbour. Origin: middle of the tower; the street comes from -y."""
    o = K(); w, d = 6.0, 5.3
    o.block(-26, 26, -16, 46, -.3, 1.1, GRAN, STEP)
    for i in range(6): o.block(-9, 9, -16-(6-i)*.5, -15, i*.19-.1, i*.19+.19, STEP)
    with o.at(0, 0, 1.1):
        o.block(-24.4, 24.4, -5.6, 6.6, 0, 13.4, GREY); P = rect(-24.4, 24.4, -5.6, 6.6); o.mould(P, [(0, 12.5), (.3, 12.8), (.5, 13.4), (0, 13.5)], GREY); o.hip(-24.8, 24.8, -6, 7, 13.5, 18.2, COPPER); o.windows(P, [(3.0, 1.6, 6.6, True)], 5.2, GREY, bars=1)
        o.block(-9, 9, 5, 39.5, 0, 21.5, GREY); o.gable(-9, 9, 5, 39.5, 21.5, 29.8, COPPER, GREY, .5)
        for a, b in (((9, 7), (9, 39.5)), ((-9, 39.5), (-9, 7))): [o.win(a, b, 3.6+i*5.2, 5, 2.4, 13, True, GREY, None, .4, .3, 1) for i in range(6)]
        for x in (-9, 9): [o.block(min(x, x*1.1), max(x, x*1.1), 8+i*5.2-.6, 8+i*5.2+.6, 0, 17, GREY) for i in range(7)]
        T = [(0, 0), (.25, 30), (.45, 43), (.5, 55.5)]
        for (i0, z0), (i1, z1) in zip(T, T[1:]):
            A, B = rect(-w+i0, w-i0, -d+i0, d-i0), rect(-w+i1, w-i1, -d+i1, d-i1)
            for i in range(4): j = (i+1) % 4; o.poly([(*A[i], z0), (*A[j], z0), (*B[j], z1), (*B[i], z1)], GREY)
        for x in (-1, 1):
            for y in (-1, 1): o.block(x*w-(1.5 if x > 0 else .25), x*w+(.25 if x > 0 else 1.5), y*d-(1.5 if y > 0 else .25), y*d+(.25 if y > 0 else 1.5), 0, 48.5, GREY); o.hip(x*w-(1.5 if x > 0 else .25), x*w+(.25 if x > 0 else 1.5), y*d-(1.5 if y > 0 else .25), y*d+(.25 if y > 0 else 1.5), 48.5, 50.5, GREY)
        P = rect(-w+.45, w-.45, -d+.45, d-.45); o.mould(P, [(0, 42), (.3, 42.2), (.3, 42.8), (0, 43)], GREY); o.windows(P, [(44, 1.9, 8.6, True)], 3.0, GREY, pane=IRON); o.windows(P, [(20, 1.1, 5, True), (30, 1.1, 5, True)], 5.5, GREY); o.mould(P, [(0, 54.6), (.4, 55), (.75, 55.6), (.75, 56.2), (0, 56.4)], GREY)
        P = rect(-4.9, 4.9, -4.2, 4.2); o.prism(P, 56, 60.6, GREY); o.windows(P, [(57, 1.0, 2.7, True)], 2.2, GREY); o.mould(P, [(0, 60), (.4, 60.4), (.5, 60.8), (0, 60.9)], GREY)
        for (f0, z0), (f1, z1) in zip(((1.08, 60.8), (.92, 62.6), (.55, 64.4), (.30, 65.6)), ((.92, 62.6), (.55, 64.4), (.30, 65.6), (.22, 67.4))):
            A, B = rect(-4.9*f0, 4.9*f0, -4.2*f0, 4.2*f0), rect(-4.9*f1, 4.9*f1, -4.2*f1, 4.2*f1)
            for i in range(4): j = (i+1) % 4; o.poly([(*A[i], z0), (*A[j], z0), (*B[j], z1), (*B[i], z1)], COPPER)
        o.rev([(1.0, 67.3), (.5, 68.2), (.15, 68.6), (.5, 69.1), (.5, 69.5), (.1, 69.9)], COPPER, 14); o.cross(0, 0, 69.8, 2.4)
        o.rev([(5.9, 0), (5.9, 20.5), (6.4, 21), (6.4, 21.7), (5.6, 22)], GREY, 24, (0, -6), math.pi, tau); o.rev([(6.0*math.cos(t), 21.8+7.6*math.sin(t)) for t in (math.pi/2*i/9 for i in range(10))], COPPER, 24, (0, -6), math.pi, tau)
        for i in range(5): t = math.pi+.45+(math.pi-.9)*i/4; c, e = math.cos(t), math.sin(t); o.win((5.95*c+e, -6+5.95*e-c), (5.95*c-e, -6+5.95*e+c), 1, 9 if i != 2 else 8.5, 1.5, 8.5, True, GREY, None, .3, .2, 1)
        o.win((-3, -11.92), (3, -11.92), 3, 0, 3.0, 6.0, True, GREY, OAK, .7, .5)
    o.finish('kallio')

def parliament():
    """Parliament House: red granite, fourteen columns, the wide steps towards Mannerheimintie. Origin: middle of the front; the front looks to -y."""
    o = K(); RED = mat((.52, .385, .32), .8, FLOOD); H = 29.5; Z = 5.4; w = 35.4
    o.block(-w-3.2, w+3.2, 9, 55, -.3, 25, RED, DARK); P = rect(-w, w, 5.2, 50); o.prism(P, -.3, H, RED, DARK); o.windows(rect(-w-3.2, w+3.2, 9, 55), [(2.5, 1.5, 2.4, False), (7.4, 1.5, 3, False), (12.2, 1.5, 3, False), (17, 1.5, 3, False)], 3.9, RED, d=.08, skip=(0,))
    o.block(-w, w, 0, 6, -.3, Z, RED, STEP); o.block(-w, -w+4.4, 0, 6, Z, H-3.4, RED); o.block(w-4.4, w, 0, 6, Z, H-3.4, RED); o.block(-w, w, 0, 6, H-3.4, H, RED, DARK); path = [(-w, 40), (-w, 0), (w, 0), (w, 40)]; o.mould(path, ENT(H-3.4, 2.6, 1.0), RED, False); o.mould(path, [(.03, H-.8), (.03, H+1.8), (-.6, H+1.8), (-.6, H)], RED, False)
    o.rev([(6.6, H-1), (6.6, H+2.2), (6.9, H+2.4), (6.9, H+2.8), (0, H+4.4)], RED, 36, (0, 27))
    for i in range(14): x = -28.6+57.2*i/13; o.column(x, 1.55, Z, H-3.4, 1.05, RED, 20, True, BAND)
    for i in range(13):
        x = -26.4+52.8*i/12; a, b = (-w, 5.2), (w, 5.2)
        if i in (4, 5, 6, 7, 8): o.win(a, b, w+x, Z, 2.2, 5.2, False, RED, BRONZE, .3, .2)
        else: o.win(a, b, w+x, Z+1.2, 1.7, 3.4, False, RED, None, .2, .15, 1)
        for z in (12.4, 17.0, 21.4): o.win(a, b, w+x, z, 1.7, 2.8, False, RED, None, .2, .15, 1)
    n = 30
    for i in range(n): y = -.5*(i+1); z = Z*(1-i/n); o.poly([(-31, y+.5, z-Z/n), (31, y+.5, z-Z/n), (31, y+.5, z), (-31, y+.5, z)], RISER); o.poly([(-31, y, z-Z/n), (31, y, z-Z/n), (31, y+.5, z-Z/n), (-31, y+.5, z-Z/n)], STEP)
    for s in (-1, 1): o.block(min(s*31, s*w), max(s*31, s*w), -15.4, 0, -.3, 2.2, RED)
    o.finish('parliament')

def johannes():
    """St John's church: neo-Gothic brick with twin spires, 74 m. Map axes; origin in the middle of the outline."""
    o = K(); C = (-45.5, -1235.2); P = [Vector(p) for p in ring(123901485, C)]; E = max(((b-a) for a, b in zip(P, P[1:]+P[:1])), key=lambda v: v.length); a = math.atan2(E.y, E.x); rot = lambda p, t: Vector((p.x*math.cos(t)-p.y*math.sin(t), p.x*math.sin(t)+p.y*math.cos(t))); Q = [rot(p, -a) for p in P]
    xs, ys = [q.x for q in Q], [q.y for q in Q]; print('johannes', [(round(q.x, 1), round(q.y, 1)) for q in Q], 'turned', round(math.degrees(a), 1)); BR = mat((.44, .19, .115), .85, CARVED)
    with o.at(a=a):
        x0, x1 = min(xs), max(xs); cy = (min(ys)+max(ys))/2; L = x1-x0
        with o.at((x0+x1)/2, cy, 0, math.pi):       # towers at the -x end
            h = L/2; o.prism([Vector(((x0+x1)/2-q.x, cy-q.y)) for q in Q], -.3, 11.5, BR, ZINC); o.windows([Vector(((x0+x1)/2-q.x, cy-q.y)) for q in Q], [(2.6, 1.5, 6.6, True)], 4.6, BAND)
            with o.at(a=math.pi/2): o.block(-7.6, 7.6, -h+4, h-7, 0, 18.5, BR); o.gable(-7.6, 7.6, -h+4, h-7, 18.5, 29, ZINC, BR, .5); [o.win(p, q, 3+i*5, 12.2, 1.9, 5.2, True, BAND, None, .2) for p, q in (((7.6, -h+10), (7.6, h-8)), ((-7.6, h-8), (-7.6, -h+10))) for i in range(int((L-20)/5))]
            o.block(2, 15, -21, 21, 0, 18.5, BR); o.gable(2, 15, -21, 21, 18.5, 27, ZINC, BR, .4); [o.win(p, q, 6.5, 5, 4.4, 13, True, BAND, None, .4, .3, 3) for p, q in (((2, -21), (15, -21)), ((15, 21), (2, 21)))]
            for s in (-1, 1):
                with o.at(-h+10.6, s*10.4):
                    R4 = rect(-4, 4, -4, 4); o.prism(R4, 0, 38, BR); [o.mould(R4, [(0, z), (.25, z+.1), (.25, z+.5), (0, z+.7)], BAND) for z in (11.5, 21, 30, 37.4)]; o.windows(R4, [(3, 1.6, 6.5, True), (13, 1.4, 6, True), (22.6, 1.4, 6, True)], 3.2, BAND); o.windows(R4, [(31, 1.5, 5.6, True)], 2.8, BAND, pane=IRON)
                    for x in (-4, 4):
                        for y in (-4, 4): o.block(x-.75, x+.75, y-.75, y+.75, 0, 38, BR); o.rev([(.8, 38), (.85, 41), (0, 46.5)], ZINC, 6, (x, y))
                    for k in range(4):
                        with o.at(a=k*math.pi/2): o.poly([(-3, -4.1, 38), (3, -4.1, 38), (0, -4.1, 44.5)], BR); o.poly([(-3, -4.1, 38), (0, -4.1, 44.5), (0, -1, 44.5)], ZINC); o.poly([(3, -4.1, 38), (0, -4.1, 44.5), (0, -1, 44.5)], ZINC)
                    A = ngon(4.15, 8, math.pi/8)
                    for i in range(8): o.poly([(*A[i], 38), (*A[(i+1) % 8], 38), (0, 0, 72)], ZINC)
                    o.cross(0, 0, 71.4, 3)
            with o.at(-h+7, 0, 0, -math.pi/2): o.gable(-5.4, 5.4, -3.6, 4, 18.5, 28, ZINC, BR, .3); o.block(-5.4, 5.4, -3.6, 4, 0, 18.5, BR); o.win((-5, -3.6), (5, -3.6), 5, 0, 3.6, 7, True, BAND, OAK, .8, .6); o.poly([(3.0*math.cos(t), -3.7, 14.5+3.0*math.sin(t)) for t in (tau*i/24 for i in range(24))], BAND); o.poly([(2.5*math.cos(t), -3.75, 14.5+2.5*math.sin(t)) for t in (tau*i/24 for i in range(24))], GLOW)
    o.finish('johannes')

def museum():
    """The tower of the National Museum. Origin: its middle."""
    o = K(); P = rect(-4.6, 4.6, -4.4, 4.4); o.prism(P, 0, 25, GRAN); BR = mat((.40, .17, .10), .85, CARVED); Q = rect(-4.2, 4.2, -4.0, 4.0); o.prism(Q, 25, 38.5, BR); o.mould(P, [(0, 24.4), (.3, 24.6), (.3, 25), (-.4, 25.3)], GRAN); o.mould(Q, [(0, 37.2), (.3, 37.6), (.5, 38.4), (0, 38.6)], GRAN); o.windows(P, [(5, 1, 2.6, True), (12, 1, 2.6, True), (18.5, 1, 2.6, True)], 3.4, GRAN); o.windows(Q, [(29, 1.4, 6, True)], 2.5, GRAN, pane=IRON)
    for (r0, z0), (r1, z1) in zip(((1.12, 38.5), (.98, 40.5), (.55, 43), (.50, 46), (.62, 46.3), (.42, 48)), ((.98, 40.5), (.55, 43), (.50, 46), (.62, 46.3), (.42, 48), (.03, 57.4))):
        for i in range(4): j = (i+1) % 4; o.poly([(Q[i][0]*r0, Q[i][1]*r0, z0), (Q[j][0]*r0, Q[j][1]*r0, z0), (Q[j][0]*r1, Q[j][1]*r1, z1), (Q[i][0]*r1, Q[i][1]*r1, z1)], COPPER)
    o.rev([(.12, 57), (.12, 58.4), (0, 58.6)], COPPER, 6); o.finish('museumtower')

def temppeliaukio():
    """The church in the rock: a copper dome on a ring of glass, in the middle of a granite outcrop. Map axes."""
    o = K(); P = ring(124143121, (-1144.8, .7)); rock(o, [Vector(p)*1.32 for p in P], 6.8, seed=5, slope=.55)
    o.rev([(17.2, 5.5), (17.0, 8.6), (15.6, 9.0), (15.4, 8.0)], GRAN, 60, (0, 2)); r = 15.4
    for i in range(90): t = tau*i/90; c, e = math.cos(t), math.sin(t); o.tube((r*c, 2+r*e, 8.6), (11.9*c, 2+11.9*e, 10.6), .09, .09, STEP, 4)
    o.rev([(15.4, 8.55), (11.9, 10.5)], GLOW, 60, (0, 2)); o.rev([(12.2*math.cos(t), 10.6+3.4*math.sin(t)) for t in (math.pi/2*i/8 for i in range(9))], mat((.42, .20, .095), .42, METAL), 60, (0, 2)); o.finish('temppeliaukio')

def finlandia():
    """Finlandia Hall: Aalto's white marble along the bay, with the slanting roofs of its two halls. Map axes."""
    o = K(); C = (-682.5, 323.5); P = ring(8034126, C); o.prism(P, -.3, 11.5, WHITE, ZINC); o.mould(P, [(0, 0), (.02, 0), (.02, 1.0), (0, 1.0)], GRAN); BLACK = mat((.02, .024, .028), .08, GLASS)
    for i in range(len(P)):
        a, b = Vector(P[i]), Vector(P[(i+1) % len(P)]); L = (b-a).length
        if L < 3: continue
        for z, h in ((2.2, 2.2), (6.4, 1.6), (9.0, 1.1)): o.win(a, b, L/2, z, L-1.2, h, False, WHITE, o.R.choice((BLACK, BLACK, GLOW)), 0, .1, int(L/1.4))
    for id, z0, z1 in ((579282510, 17, 27.5), (579282509, 14, 19)):       # wedge-shaped fly towers
        Q = [Vector(p) for p in ring(id, C)]; d = Vector((.62, -.78)); s = [q.dot(d) for q in Q]; lo, hi = min(s), max(s); T = [z1+(z0-z1)*(u-lo)/(hi-lo) for u in s]; n = len(Q)
        for i in range(n): j = (i+1) % n; o.poly([(*Q[i], 11), (*Q[j], 11), (*Q[j], T[j]), (*Q[i], T[i])], WHITE)
        o.poly([(*q, t) for q, t in zip(Q, T)], COPPER)
    o.finish('finlandia')

def oodi():
    """Oodi library: a wave of spruce with a glass storey and a white roof on top. Map axes."""
    o = K(); C = (-437.6, 79.6); P = [Vector(p) for p in ring(596937289, C)]; L = [(b-a).length for a, b in zip(P, P[1:]+P[:1])]; T = sum(L); n = 120; R = []
    for i in range(n):
        u = T*i/n; j = 0
        while u > L[j]: u -= L[j]; j += 1
        R.append(P[j].lerp(P[(j+1) % len(P)], u/L[j]))
    c = Vector((0, 0)); z = lambda q, k: 9.2+1.5*math.cos(q.y/75*math.pi)+k*0
    top = lambda q: 14.6+2.4*(abs(q.y)/75)**2+.5*math.sin(q.y*.13)
    ins = lambda q, d: q-Vector((math.copysign(min(d, abs(q.x)), q.x), math.copysign(min(d, abs(q.y)), q.y)*.6))
    for i in range(n):
        p, q = R[i], R[(i+1) % n]; o.poly([(*ins(p, 2.2), -.3), (*ins(q, 2.2), -.3), (*ins(q, 2.2), 4.2), (*ins(p, 2.2), 4.2)], GLOW if i % 3 else PANE)
        for k in range(5): f0, f1 = k/5, (k+1)/5; g = lambda s, f: (*ins(s, 2.2*(1-f)**1.6), 4.2+(z(s, 0)-4.2)*f); o.poly([g(p, f0), g(q, f0), g(q, f1), g(p, f1)], WOOD, True)
        for f in (.33, .66): m = p.lerp(q, f); o.tube((*ins(m, 1.5), 4.6), (*m, z(m, 0)), .07, .07, WOOD, 4, False)
        o.poly([(*p, z(p, 0)), (*q, z(q, 0)), (*ins(q, 3), z(q, 0)), (*ins(p, 3), z(p, 0))], STEP); o.poly([(*ins(p, 3), z(p, 0)), (*ins(q, 3), z(q, 0)), (*ins(q, 3), top(q)), (*ins(p, 3), top(p))], PANE if i % 4 else GLOW)
        o.poly([(*ins(p, -.4), top(p)), (*ins(q, -.4), top(q)), (*ins(q, -.4), top(q)+.7), (*ins(p, -.4), top(p)+.7)], WHITE); o.poly([(*ins(p, -.4), top(p)), (*ins(q, -.4), top(q)), (*ins(q, 3), top(q)), (*ins(p, 3), top(p))], WHITE)
    rows = [[o.v((R[i].x*f, R[i].y, top(R[i])+.7+(1-f)*.35)) for i in range(n)] for f in (1.02, .5, .02)]; k = o.slot(SNOWY)
    for A, B in zip(rows, rows[1:]):
        for i in range(n):
            try: f = o.bm.faces.new((A[i], A[(i+1) % n], B[(i+1) % n], B[i])); f.material_index = k; f.smooth = True
            except ValueError: pass
    o.finish('oodi')

def skywheel():
    """SkyWheel on the quay below Uspenski, 40 m. The wheel turns in the plane of x and z."""
    o = K(); c, r = 21.6, 17.4; W = mat((.72, .72, .72), .4, PAINT) if False else mat((.70, .71, .72), .4); BLUE = mat((.03, .09, .30), .3)
    for y in (-1.3, 1.3):
        n = 60; P = [(r*math.cos(tau*i/n), y, c+r*math.sin(tau*i/n)) for i in range(n)]
        for i in range(n): o.tube(P[i], P[(i+1) % n], .13, .13, W, 6, False)
        for i in range(30): t = tau*i/30; o.tube((math.cos(t)*.8, y*.5, c+math.sin(t)*.8), (r*math.cos(t), y, c+r*math.sin(t)), .045, .045, W, 4, False)
        for s in (-1, 1): o.tube((s*8.5, y*3.2, 2), (0, y*1.6, c), .42, .34, W, 10)
    o.tube((0, -2.4, c), (0, 2.4, c), .8, .8, W, 16)
    for i in range(30):
        t = tau*(i+.5)/30; x, z = r*math.cos(t), c+r*math.sin(t); o.tube((x, -1.3, z), (x, 1.3, z), .08, .08, W, 5)
        with o.at(x, 0, z): m = BLUE if i == 7 else W; o.rev([(.3, -2.5), (.95, -2.3), (1.0, -1.7)], m, 12); o.rev([(1.0, -1.7), (1.0, -.7)], PANE, 12); o.rev([(1.0, -.7), (.7, -.35), (0, -.25)], m, 12); o.rev([(.5, -1.15), (0, -1.12)], GLOW, 8)
        lamp(o, 'skywheel', o.M @ Vector((x, -1.4, z)), .16, LAMP) if i % 2 == 0 else None
    o.block(-11, 11, -7, 7, 0, 2, STEP, WOOD); o.finish('skywheel')

def balloon():
    """The basket you stand in. Same ledge as every launch deck: top at 1.12 m, its middle 2.85 m out; the envelope is above and behind the camera."""
    WICK = mat((.33, .19, .085), .8); WICK2 = mat((.22, .12, .05), .85); HIDE = mat((.13, .052, .024), .45); ROPE = mat((.40, .34, .24), .9); STEEL_ = mat((.42, .43, .44), .3, METAL); RD = mat((.52, .035, .03), .75); CR = mat((.74, .70, .60), .75); BL = mat((.02, .10, .30), .75)
    o = K(); X0, X1, Y = .1, 2.85, 2.35; o.block(X0-.1, X1+.1, -Y-.1, Y+.1, -.22, 0, WICK2)
    for i in range(9): o.block(X0+i*.31, X0+i*.31+.29, -Y, Y, -.01, .02, WOOD)
    R_ = random.Random(4)
    def side(a, b):         # wicker: rows of rods woven around stakes
        a, b = Vector(a), Vector(b); L = (b-a).length; e = (b-a)/L; nr = Vector((e.y, -e.x)); [o.poly([(*(a+nr*d), 0), (*(b+nr*d), 0), (*(b+nr*d), 1.0), (*(a+nr*d), 1.0)], WICK2) for d in (-.008, .008)]; n = max(4, round(L/.16)); rows = 21
        for j in range(rows):
            z = .03+j*.048; P = [a+e*L*i/n+nr*(.026*(1 if (i+j) % 2 else -1)) for i in range(n+1)]
            for i in range(n): o.tube((*P[i], z), (*P[i+1], z), .026, .026, WICK if (j//4) % 3 else WICK2, 5, False)
        for i in range(0, n+1, 2): p = a+e*L*i/n; o.tube((*p, 0), (*p, 1.02), .02, .02, WICK2, 5)
        o.tube((*a, .02), (*b, .02), .055, .055, HIDE, 8)
    C = [(X0, -Y), (X1, -Y), (X1, Y), (X0, Y)]
    for a, b in zip(C, C[1:]+C[:1]): side(a, b)
    def rim(a, b, w):       # padded leather
        a, b = Vector(a), Vector(b); d = (b-a).normalized(); nr = Vector((-d.y, d.x)); prof = [(-w/2, .98), (-w/2-.02, 1.05), (-w/2+.03, 1.105), (-w/2+.09, 1.12), (w/2-.09, 1.12), (w/2-.03, 1.105), (w/2+.02, 1.05), (w/2, .98)]; ks = max(1, round((b-a).length/.42)); k = o.slot(HIDE)
        V = [[o.v((*(a.lerp(b, i/ks)+nr*u), z)) for u, z in prof] for i in range(ks+1)]
        for A, B in zip(V, V[1:]):
            for i in range(len(prof)-1): f = o.bm.faces.new((A[i], A[i+1], B[i+1], B[i])); f.material_index = k; f.smooth = True
            o.bm.faces.new((A[0], B[0], B[-1], A[-1])).material_index = k
        for i in range(ks*4): t = (i+.5)/(ks*4); p = a.lerp(b, t); [o.tube((*(p+nr*s*(w/2-.07)-d*.03), 1.121), (*(p+nr*s*(w/2-.07)+d*.03), 1.121), .006, .006, ROPE, 4) for s in (-1, 1)]
    rim((X1, -Y-.28), (X1, Y+.28), .56); rim((X0, -Y), (X1-.28, -Y), .22); rim((X0, Y), (X1-.28, Y), .22); rim((X0, -Y), (X0, Y), .22)
    U = [(X0+.05, -Y), (X1-.02, -Y), (X1-.02, Y), (X0+.05, Y)]; B = (1.48, 0, 3.6)
    for x, y in U: o.tube((x, y, 1.0), (B[0]+(x-B[0])*.55, y*.40, 3.35), .035, .035, HIDE, 10); q = Vector((B[0]+(x-B[0])*.55, y*.40, 3.35)); [o.tube(q, (B[0]+2.6*math.cos(math.atan2(y, x-B[0])+dx*.5), 2.6*math.sin(math.atan2(y, x-B[0])+dx*.5), 9.6), .011, .011, STEEL_, 4, False) for dx, dy in ((-.5, 0), (.5, 0))]
    P = [(B[0]+sx*.78, sy*.98, 3.35) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for a, b in zip(P, P[1:]+P[:1]): o.tube(a, b, .035, .035, STEEL_, 8)
    for y in (-.42, .42):
        o.tube((B[0]-.7, y, 3.35), (B[0]+.7, y, 3.35), .025, .025, STEEL_, 8)
        for k in range(5): o.rev([(.24-.006, 3.45+k*.07), (.262, 3.465+k*.07), (.24-.006, 3.48+k*.07)], STEEL_, 18, (B[0], y))
        o.rev([(.27, 3.42), (.30, 3.85), (.29, 3.86), (.26, 3.43)], STEEL_, 20, (B[0], y)); o.rev([(.10, 3.75), (.17, 4.2), (.13, 4.9), (.0, 5.9)], mat((.55, .30, .10), .5, SIGN), 12, (B[0], y))
        LIGHTS.setdefault('balcony_helsinki', []).extend((B[0], 4.5, -y))
    for x, y in ((.45, -1.95), (.45, 1.95)): o.rev([(.17, .02), (.17, 1.0), (.10, 1.12), (.05, 1.14)], STEEL_, 16, (x, y)); o.rev([(.176, .3), (.176, .8)], HIDE, 16, (x, y))
    for x, y0 in ((X1-.05, 1.2), (X1-.05, -1.6)): [o.tube((x-.30, y0+i*.05, .98-.02*i), (x-.32, y0+.25-i*.04, .55), .013, .013, ROPE, 5) for i in range(5)]
    prof = [(2.6, 9.6), (3.6, 11.4), (5.2, 14.0), (7.0, 17.2), (8.3, 20.6), (8.9, 24.0), (8.7, 27.2), (7.6, 30.2), (5.6, 32.6), (3.0, 34.0), (0, 34.5)]; n = 24; f = math.pi/n        # gores bulge between the load tapes
    rows = []
    for r, z in prof: rows.append([o.v((B[0]+r*(1+.028*(i % 3 != 0))*math.cos(tau*i/(n*3)), r*(1+.028*(i % 3 != 0))*math.sin(tau*i/(n*3)), z)) for i in range(n*3)])
    for j, (A, Q) in enumerate(zip(rows, rows[1:])):
        for i in range(n*3): g = i//3; m = (CR if g % 2 else BL) if j not in (4, 5) else (BL if g % 2 else CR); f_ = o.bm.faces.new((A[i], A[(i+1) % (n*3)], Q[(i+1) % (n*3)], Q[i])); f_.material_index = o.slot(m); f_.smooth = True
    o.rev([(2.6, 9.6), (2.75, 8.9)], RD, 48, (B[0], 0)); o.finish('balcony_helsinki')

def chimney():
    o = Obj(); PL = mat((.46, .42, .36), .85); CAP = mat((.10, .10, .11), .5); o.box((0, 0, .5), (1, 1, 1), PL); o.box((0, 0, 1.02), (1.12, 1.18, .06), CAP)
    for i in range(3): o.cyl(((i-1)*.3, 0, 1.04), ((i-1)*.3, 0, 1.16), .11, .09, CAP, 7)
    done('chimney', o)
ALL = [chimney, balloon, cathedral, uspenski, station, stadium, kallio, parliament, johannes, museum, temppeliaukio, finlandia, oodi, skywheel]
def build():
    import trains, ships, transit
    import christmas, people
    [f() for f in ALL+trains.ALL+ships.ALL+transit.ALL+[christmas.joulu, christmas.banks]]; [people.winter(i, lo) for i in range(4) for lo in (False, True)]

if __name__ == '__main__' and 'preview' in sys.argv:
    a = sys.argv[sys.argv.index('preview')+1:]; out, name = a[:2]; views = a[2:]
    for x in list(bpy.data.objects): bpy.data.objects.remove(x)
    import trains, ships, transit, people, monuments, christmas, events; (getattr(events, name, None) or globals().get(name) or getattr(monuments, name, None) or getattr(christmas, name, None) or getattr(trains, name, None) or getattr(ships, name, None) or getattr(transit, name, None) or getattr(people, name, None) or getattr(__import__("cars"), name))(); sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 24; sc.cycles.use_denoising = True; sc.render.resolution_x, sc.render.resolution_y = 1100, 900
    for ob in bpy.data.objects:
        for m in ob.data.materials:
            m.use_nodes = True; k = m['k']; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = k[3]; b.inputs['Metallic'].default_value = 1 if k[4] == METAL else 0; at = m.node_tree.nodes.new('ShaderNodeAttribute'); at.attribute_name = 'dirt'; mx = m.node_tree.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.inputs[6].default_value = (*list(k[:3]), 1); mx.inputs[7].default_value = (*[v*.25 for v in k[:3]], 1); m.node_tree.links.new(at.outputs['Fac'], mx.inputs[0]); m.node_tree.links.new(mx.outputs[2], b.inputs['Base Color'])
    L = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); L.data.energy = 3.4; L.data.angle = .02; L.rotation_euler = (.95, 0, -.75); sc.collection.objects.link(L); w = bpy.data.worlds.new('w'); w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.55, .68, .9, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .75; sc.world = w
    g = bpy.data.objects.new('g', bpy.data.meshes.new('g')); bm = bmesh.new(); bmesh.ops.create_grid(bm, size=400); bm.to_mesh(g.data); sc.collection.objects.link(g); cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.clip_end = 3000
    for i, v in enumerate(views): p, t, f = v.split(':'); p, t = [Vector([float(q) for q in s.split(',')]) for s in (p, t)]; cam.location = p; cam.rotation_euler = (t-p).to_track_quat('-Z', 'Y').to_euler(); cam.data.angle = math.radians(float(f)); sc.render.filepath = f'{out}_{i}.png'; bpy.ops.render.render(write_still=True)
