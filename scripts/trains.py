"""Rolling stock, the glass train shed and the overhead line for Helsinki central station. Called from helsinki.py.
Vehicles point along +x with the rails at z = 0. A cab comes with white lamps (`_h`) or red ones (`_t`); every vehicle has a simple twin for the distance (`...lo`)."""
from helsinki import *
import bisect
VIO = mat((.225, .045, .21), .35); PALE = mat((.62, .62, .61), .35); INK = mat((.035, .037, .042), .35); ROOF = mat((.22, .225, .23), .5); LGREY = mat((.42, .43, .44), .45); SKIRT = mat((.07, .072, .078), .6); GREEN = mat((.045, .30, .05), .33); UNDER = mat((.03, .029, .028), .8); DOOR = mat((.52, .52, .52), .4); STRIPE = mat((.62, .5, .05), .6)
LIT = [mat(c, .3, SIGN) for c in ((.115, .088, .052), (.095, .074, .046), (.135, .10, .055))]; DESK = mat((.55, .27, .02), .4, SIGN); GLASS_ = mat((.025, .03, .035), .05, GLASS); DIM = mat((.05, .040, .026), .3, SIGN); REDL = mat((.30, .03, .025), .4)
SHED = mat((.075, .082, .085), .5); MAST = mat((.17, .115, .085), .75); WIRE = mat((.05, .045, .04), .5); SIGNB = mat((.02, .035, .16), .4)

def shell(o, L, half, seg, paint, nose=0, bend=None, front=None, cols=(-1, -.72, -.36, 0, .36, .72, 1)):
    """Car body. `half`: right half of the section from the skirt to the middle of the roof, [(y, z)]; `seg`: where the sides change colour along x; `paint(x, j)`: material of a patch.
    `bend(u, y, z)` shapes the nose, u running 0..1 along its length; `front(f, j)` paints the face of the cab."""
    X = sorted({round(x, 3) for x in [-L/2, L/2, *seg]}|({L/2-nose*(1-i/7) for i in range(8)} if nose else set())); N = len(half); prof = [(-y, z) for y, z in half]+[(y, z) for y, z in half[-2::-1]]
    def pt(x, y, z):
        if nose and x > L/2-nose: u = (x-L/2+nose)/nose; return bend(u, x, y, z)
        return (x, y, z)
    V = [[o.v(pt(x, y, z)) for y, z in prof] for x in X]
    for i, (A, B) in enumerate(zip(V, V[1:])):
        xm = (X[i]+X[i+1])/2
        for j in range(len(prof)-1):
            r = j if j < N-1 else len(prof)-2-j
            f = o.bm.faces.new((A[j], B[j], B[j+1], A[j+1])); f.material_index = o.slot(paint(xm, r, j >= N-1)); f.smooth = True
    o.bm.faces.new(V[0][::-1]).material_index = o.slot(INK)
    if not nose: o.bm.faces.new(V[-1]).material_index = o.slot(INK); return
    G = []
    for j, (y, z) in enumerate(half):
        a = pt(L/2, -y, z); G.append([o.v((a[0]+.42*(1-abs(c)**2.2)*min(1, y), -a[1]*c, a[2])) for c in cols])
    for j in range(N-1):
        for i in range(len(cols)-1):
            q = [G[j][i], G[j][i+1], G[j+1][i+1], G[j+1][i]]; f = o.bm.faces.new(q); f.material_index = o.slot(front((cols[i]+cols[i+1])/2, j)); f.smooth = True

def layout(L, a, b, doors, w, gap, dw=1.4):
    """Doors at the given places and windows of width w between them: [(x0, x1, kind)] and the edges."""
    out = [(d-dw/2, d+dw/2, 'd') for d in doors]; edge = [a, *[e for d in sorted(doors) for e in (d-dw/2-.25, d+dw/2+.25)], b]
    for x0, x1 in zip(edge[::2], edge[1::2]):
        n = int((x1-x0+gap)/(w+gap))
        if n > 0: m = (x1-x0-n*w-(n-1)*gap)/2; out += [(x0+m+i*(w+gap), x0+m+i*(w+gap)+w, 'w') for i in range(n)]
    return sorted(out)
def bogie(o, x, wheel=.42, motor=False):
    o.block(x-1.5, x+1.5, -1.05, 1.05, .28, .72, UNDER)
    for d in (-1.2, 1.2):
        for s in (-1, 1): o.tube((x+d, s*.70, wheel), (x+d, s*.84, wheel), wheel, wheel, STEEL, 12)
def panto(o, x, z, up=True, reach=5.95):
    o.block(x-1.0, x+1.0, -.9, .9, z, z+.18, LGREY); h = reach-z-.1 if up else .55; k = (x-1.5, 0, z+.1+h*.5)
    for s in (-1, 1): o.tube((x+.8, s*.45, z+.2), (k[0], s*.30, k[2]), .05, .05, INK, 5); o.tube((k[0], s*.30, k[2]), (x+.3, s*.42, z+h), .035, .035, INK, 5)
    for d in (-.18, .18): o.tube((x+.3+d, -.95, z+h), (x+.3+d, .95, z+h), .035, .035, INK, 5)
def words(o, body, font, h, at, m, stretch=1., align='CENTER'):
    """Lettering, laid out in (s, t) with capitals h high and handed to at(s, t) for a place in space."""
    F = bpy.data.fonts.load(ROOT+'/data/raw/font/'+font, check_existing=True); cu = bpy.data.curves.new('t', 'FONT'); cu.body = body; cu.font = F; cu.size = 1; cu.resolution_u = 2; cu.align_x = align
    ob = bpy.data.objects.new('t', cu); bpy.context.collection.objects.link(ob); me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get())); top = max(v.co.y for v in me.vertices); k = h/top
    bm = bmesh.new(); bm.from_mesh(me)
    if h > 3: bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length()*k > 3], cuts=2)       # long strokes follow the curve of a hull
    bmesh.ops.triangulate(bm, faces=bm.faces); V = [o.v(at(v.co.x*k*stretch, v.co.y*k)) for v in bm.verts]; bm.verts.index_update(); s = o.slot(m)
    for f in bm.faces: o.bm.faces.new([V[v.index] for v in f.verts]).material_index = s
    bm.free(); bpy.data.objects.remove(ob); bpy.data.meshes.remove(me)

def stock(name, L, half, cab, lay, rows, livery, nose=0, bend=None, front=None, extra=None, bogies=None, gang=1.25, lit=None):
    """Builds the vehicle and its distant twin. `rows` names the strip (index of `half`) holding windows; `livery(x, j)` paints everything else."""
    for lo in (False, True):
        for lamps in (('_h', HL), ('_t', TL)) if cab else (('', None),):
            o = K(); lay_ = [] if lo else lay; starts = [q[0] for q in lay_]; k = random.Random(name)
            glow = {q: (k.choice(lit) if lit else k.choice(LIT) if k.random() < .8 else GLASS_) for q in lay_}
            def paint(x, j, left):
                if lo: return DIM if j in rows and -L/2+.6 < x < L/2-max(nose, .6) else livery(x, j, None)
                i = bisect.bisect_right(starts, x)-1; q = lay_[i] if i >= 0 and lay_[i][1] > x else None
                if q and q[2] == 'w' and j in rows: return glow[q]
                return livery(x, j, q)
            seg = [e for q in lay_ for e in ((q[0], (q[0]+q[1])/2, q[1]) if q[2] == 'd' else q[:2])]
            shell(o, L, half, seg, paint, nose, bend, (lambda f, j: front(f, j, lamps[1])) if cab else None, (-1, -.72, -.36, 0, .36, .72, 1) if not lo else (-1, -.72, 0, .72, 1))
            for x in bogies or (-L*.36, L*.36): bogie(o, x) if not lo else o.block(x-1.4, x+1.4, -1, 1, .1, .7, UNDER)
            if not lo:
                o.block(-L/2-.38, -L/2+.1, -gang, gang, .75 if gang > 1.2 else .3, half[-3][1]-.25, INK)
                if not cab: o.block(L/2-.1, L/2+.38, -gang, gang, .75 if gang > 1.2 else .3, half[-3][1]-.25, INK)
            if extra: extra(o, lo)
            o.finish(name+lamps[0]+('lo' if lo else ''))

def flirt():
    """Sm5, the four-car commuter train of the Helsinki region, 75 m."""
    H = [(1.42, .26), (1.54, .60), (1.60, .98), (1.60, 1.20), (1.60, 1.52), (1.60, 2.74), (1.585, 3.0), (1.555, 3.22), (1.47, 3.50), (1.22, 3.82), (.80, 4.02), (.02, 4.10)]; C = [SKIRT, PALE, VIO, INK, INK, INK, VIO, PALE, ROOF, ROOF, ROOF]
    def livery(x, j, q, cab=None):
        if q and q[2] == 'd' and 1 <= j <= 6: return GLASS_ if j == 4 and abs(x-(q[0]+q[1])/2) > .06 else DOOR
        return C[j]
    def side(x, j, q):       # the violet field behind the driver's door
        if 4.3 < x < 6.9 and 2 <= j <= 6 and not q: return VIO
        return (PALE if 1 <= j <= 7 else C[j]) if x > 6.9 and j != 4 else (GLASS_ if 7.4 < x < 8.4 else PALE) if x > 6.9 else livery(x, j, q)
    def bend(u, x, y, z):
        t = max(0, (z-1.45)/2.65); return (x-u*(2.35*t**1.15+.35*max(0, (1.2-z)/1.2)**2), y*(1-.30*u**2.3), z-.10*u*u*(z > 3.5))
    def front(f, j, L_):
        a = abs(f)
        if j <= 1: return SKIRT if j == 0 else INK
        if j == 2: return REDL if a < .6 else PALE
        if j == 3: return L_ if a > .5 else PALE
        if j in (4, 5, 6): return GLASS_ if a < .75 else INK
        return DESK if j == 7 and a < .4 else INK if j == 7 else ROOF
    def top(o, lo): o.block(-7, 3.5, -1.0, 1.0, 3.95, 4.32, ROOF); o.block(-5.5, -1.5, -.8, .8, 4.32, 4.45, LGREY) if not lo else None
    def mid(o, lo): o.block(-6.5, -1.5, -1.0, 1.0, 3.95, 4.34, ROOF); o.block(.5, 3.5, -.9, .9, 3.95, 4.28, LGREY); panto(o, 5.6, 4.1) if not lo else None
    stock('flirtA', 20.3, H, True, layout(20.3, -9.8, 4.2, (-5.6, 1.6), 1.45, .45), (4,), side, 2.9, bend, front, top, (-8.9, 6.4)); stock('flirtB', 17.3, H, False, layout(17.3, -8.3, 8.3, (-3.4, 3.4), 1.45, .45), (4,), livery, extra=mid, bogies=(-8.3, 8.3))

def pendolino():
    """Sm3, the tilting express, 159 m in six cars."""
    H = [(1.30, .24), (1.50, .70), (1.56, 1.02), (1.57, 1.50), (1.55, 2.02), (1.47, 2.72), (1.40, 2.98), (1.24, 3.40), (.92, 3.72), (.5, 3.86), (.02, 3.90)]; C = [SKIRT, LGREY, GREEN, PALE, PALE, PALE, PALE, ROOF, ROOF, ROOF]
    livery = lambda x, j, q: (GLASS_ if j == 4 else GREEN if j == 2 else DOOR) if q and q[2] == 'd' and 1 <= j <= 5 else C[j]
    side = lambda x, j, q: GLASS_ if 8.9 < x < 9.9 and j == 4 else livery(x, j, q)
    def bend(u, x, y, z): t = max(0, (z-1.3)/2.6); return (x-u*(3.3*t**1.1+.3*max(0, (1.1-z))**2), y*(1-.34*u**2.2), z-.12*u*u*(z > 3))
    def front(f, j, L_): a = abs(f); return SKIRT if j == 0 else INK if j == 1 and a < .5 else GREEN if j in (1, 2) else (L_ if a > .36 else GREEN) if j == 3 else GLASS_ if j in (4, 5, 6) and a < .75 else PALE
    stock('pendA', 27.2, H, True, layout(27.2, -13.0, 7.2, (-11.6, 7.9), 1.15, .75, 1.1), (4,), side, 3.8, bend, front, lambda o, lo: o.block(-9, 4, -.7, .7, 3.8, 3.98, ROOF)); stock('pendB', 25.9, H, False, layout(25.9, -12.6, 12.6, (-11.2, 11.2), 1.15, .75, 1.1), (4,), livery, extra=lambda o, lo: (o.block(-8, 3, -.7, .7, 3.8, 3.98, ROOF), panto(o, 8, 3.88) if not lo else None))

def intercity():
    """Double-deck InterCity coaches, the driving trailer at the Helsinki end and the Sr3 (Siemens Vectron) engine at the other."""
    H = [(1.42, .24), (1.55, .62), (1.60, 1.12), (1.60, 1.84), (1.60, 2.25), (1.60, 2.95), (1.60, 3.38), (1.56, 4.06), (1.45, 4.42), (1.20, 4.86), (.75, 5.10), (.02, 5.18)]; C = [SKIRT, GREEN, GREEN, GREEN, PALE, PALE, PALE, LGREY, LGREY, ROOF, ROOF]
    livery = lambda x, j, q: (GLASS_ if j in (2, 3) and abs(x-(q[0]+q[1])/2) > .07 else DOOR) if q and q[2] == 'd' and 1 <= j <= 4 else C[j]
    def bend(u, x, y, z): t = max(0, (z-1.8)/3.4); return (x-u*2.0*t**1.05, y*(1-.24*u**2.4), z-.12*u*u*(z > 4))
    def front(f, j, L_): a = abs(f); return SKIRT if j == 0 else (L_ if a > .5 else GREEN) if j == 2 else GREEN if j <= 3 else GLASS_ if j in (4, 5, 6) and a < .75 else DESK if j == 7 and a < .3 else PALE
    lay = layout(26.4, -12.6, 12.6, (-9.9, 9.9), 1.5, .5, 1.5); stock('icB', 26.4, H, False, lay, (2, 6), livery, extra=lambda o, lo: o.block(-3, 3, -.8, .8, 5.05, 5.25, ROOF) if not lo else None); stock('icA', 26.4, H, True, layout(26.4, -12.6, 9.6, (-9.9, 7.3), 1.5, .5, 1.5), (2, 6), livery, 2.3, bend, front)
    E = [(1.36, .30), (1.48, .62), (1.50, .98), (1.50, 1.25), (1.50, 1.95), (1.49, 2.55), (1.47, 3.05), (1.40, 3.35), (1.15, 3.72), (.65, 3.92), (.02, 3.98)]; P = [SKIRT, SKIRT, GREEN, GREEN, GREEN, GREEN, GREEN, LGREY, LGREY, ROOF]
    for lo in (False, True):
        for t, m in (('_h', HL), ('_t', TL)):
            o = K()
            side = lambda x, j: GLASS_ if j == 5 and 6.4 < abs(x) < 7.5 else P[j]
            def nose_(u, x, y, z): t = max(0, (z-1.7)/2.3); return (x-u*1.15*t, y*(1-.16*u**2.5), z)
            def face(f, j, m_=m): a = abs(f); return SKIRT if j <= 1 else GREEN if j == 2 else (m_ if a > .5 else GREEN) if j == 3 else GREEN if j == 4 else GLASS_ if j in (5, 6) and a < .75 else GREEN if j == 6 else LGREY
            for a in (0, math.pi):       # two halves, each with its cab
                with o.at(a=a):
                    with o.at(4.75): shell(o, 9.5, E, [1.65, 2.75], lambda x, j, l, k=1 if a == 0 else -1: side((x+4.75)*k, j), 1.5, nose_, face if a == 0 else lambda f, j: face(f, j, INK))
            for x in (-4.75, 4.75): bogie(o, x, .6) if not lo else o.block(x-1.6, x+1.6, -1, 1, .1, .7, UNDER)
            for x in (-9.6, 9.6): [o.tube((x-.3, s*.88, 1.05), (x+.3, s*.88, 1.05), .2, .2, UNDER, 8) for s in (-1, 1)]
            if not lo:
                o.block(-5, 3.6, -.75, .75, 3.85, 4.12, LGREY); [o.block(-4.6+i*1.7, -3.4+i*1.7, -.6, .6, 4.12, 4.2, ROOF) for i in range(5)]; panto(o, 6.0, 3.95)
                for s in (-1, 1): o.poly([(x, s*1.512, z) for x, z in ((1.6, .9), (-.9, .9), (-3.6, 3.0), (-1.1, 3.0))], PALE); words(o, 'VR', 'Anton-Regular.ttf', 1.35, lambda a, b, s=s: (3.4-s*a, s*1.525, 1.35+b), PALE, 1.5)
            o.finish('sr3'+t+('lo' if lo else ''))

# ---------------------------------------------------------------- the station
def tracks():
    from helsinki import _raw
    ring(122595198); f = _raw['f']; return [[f(g) for g in e['geometry']] for e in _raw.values() if isinstance(e, dict) and e.get('tags', {}).get('railway') == 'rail' and e['tags'].get('tunnel') != 'yes' and len(e['geometry']) > 1]
O0 = (-242.4, -227.0)       # shared origin with the station building, map axes
def shed():
    """The glass roof over tracks 4 to 11 (Esa Piironen, 2001): vaults of steel lattice on rows of columns. Glass is left out so the trains show through; `shed_hull` closes it for the plane."""
    for hull in (False, True):
        o = K(); a = math.radians(3.05); W = [(-35.5, 9.6), (-24, 9.4), (-8, 9.4), (8, 9.4), (24, 9.4), (33.6, 9.6)]; Y0, Y1 = 1.5, 171
        with o.at(-247.4-O0[0], -186-O0[1], 0, a):
            for i, ((x0, z0), (x1, z1)) in enumerate(zip(W, W[1:])):
                side = i in (0, 4); n = 8; c = x0 if i == 0 else x1 if i == 4 else (x0+x1)/2; r = (x1-x0) if side else (x1-x0)/2; top = 4.5; arc = lambda x: 9.5+top*(1-min(1, abs(x-c)/r)**1.9); X = [x0+(x1-x0)*j/n for j in range(n+1)]
                for p, q in zip(X, X[1:]):
                    if hull: o.poly([(p, Y0, arc(p)), (q, Y0, arc(q)), (q, Y1, arc(q)), (p, Y1, arc(p))], SHED)
                if hull: continue
                w = 1.7; b0, b1 = max(x0, c-w), min(x1, c+w); o.block(b0, b1, Y0, Y1, 13.92, 14.12, SHED)      # closed strip along the ridge
                for x in X[1:-1]: o.block(x-.05, x+.05, Y0, Y1, arc(x)-.05, arc(x)+.07, SHED)
                m = int((Y1-Y0)/2.35)
                for k in range(m+1):
                    y = Y0+(Y1-Y0)*k/m
                    for p, q in zip(X, X[1:]): o.poly([(p, y-.045, arc(p)), (q, y-.045, arc(q)), (q, y+.045, arc(q)), (p, y+.045, arc(p))], SHED); o.poly([(p, y, arc(p)-.13), (q, y, arc(q)-.13), (q, y, arc(q)), (p, y, arc(p))], SHED)
                for k in range(15):       # trusses
                    y = Y0+3+(Y1-Y0-6)*k/14; o.tube((x0, y, 9.0), (x1, y, 9.0), .09, .09, SHED, 5, False)
                    for j, (p, q) in enumerate(zip(X, X[1:])): o.tube((p, y, 9.0 if j % 2 else arc(p)), (q, y, arc(q) if j % 2 else 9.0), .05, .05, SHED, 4, False)
            if not hull:
                for x, _ in W[1:-1]: o.block(x-.45, x+.45, Y0, Y1, 9.25, 9.5, SHED)
                for x in (W[0][0], W[-1][0]): o.block(x-.2, x+.2, Y0, Y1, 9.0, 9.6, SHED)
                for x in (-16, 0, 16):       # columns on the platforms, spreading to the gutters
                    for k in range(8):
                        y = Y0+3+(Y1-Y0-6)*2*k/14
                        for s in (-1, 1): o.tube((x+s*2.6, y, .9), (x+s*2.6, y, 9.0), .21, .19, SHED, 10); o.tube((x+s*2.6, y, 7.0), (x+s*8, y, 9.2), .08, .08, SHED, 5)
                        if k % 2 == 0:
                            o.tube((x, y, 13.9), (x, y, 21.5), .16, .09, SHED, 8)
                            for s in (-1, 1): o.tube((x, y, 21), (x+s*8, y, 9.6), .035, .035, SHED, 4, False)
                        lamp(o, 'shed', o.M @ Vector((x, y+5, 8.3)), .3, mat((.85, .9, 1.0), .5, SIGN))
        o.finish('shed_hull' if hull else 'shed')

def lattice(o, x, y, z0, z1, w, m=MAST):
    for a in (-1, 1):
        for b in (-1, 1): o.block(x+a*w-.045, x+a*w+.045, y+b*w-.045, y+b*w+.045, z0, z1, m)
    n = max(2, round((z1-z0)/(w*4)))
    for i in range(n):
        a, b = z0+(z1-z0)*i/n, z0+(z1-z0)*(i+1)/n; s = 1 if i % 2 else -1; t = .05
        for d in (-1, 1): o.poly([(x-s*w, y+d*w, a), (x+s*w, y+d*w, b), (x+s*w, y+d*w, b+t*2), (x-s*w, y+d*w, a+t*2)], m); o.poly([(x+d*w, y-s*w, a), (x+d*w, y+s*w, b), (x+d*w, y+s*w, b+t*2), (x+d*w, y-s*w, a+t*2)], m)
def overhead():
    """Masts, gantries and contact wires over the whole yard, buffer stops and platform signs."""
    o = K(); T = tracks(); C = lambda p: (p[0]-O0[0], p[1]-O0[1]); TOP = 1772
    def crossings(n):
        X = []
        for q in T:
            for a, b in zip(q, q[1:]):
                if (a[1]-n)*(b[1]-n) < 0: X.append(a[0]+(b[0]-a[0])*(n-a[1])/(b[1]-a[1]))
        X.sort(); return [x for i, x in enumerate(X) if i == 0 or x-X[i-1] > 1.5]
    for q in T:       # contact wire and the wire that carries it
        for a, b in zip(q, q[1:]):
            if max(a[1], b[1]) > TOP: continue
            a, b = C(a), C(b); L = math.dist(a, b)
            if L < .3: continue
            u = ((b[1]-a[1])/L*.018, -(b[0]-a[0])/L*.018)
            for z in (6.33, 7.5): o.poly([(*a, z-.018), (*b, z-.018), (*b, z+.018), (*a, z+.018)], WIRE); o.poly([(a[0]-u[0], a[1]-u[1], z), (b[0]-u[0], b[1]-u[1], z), (b[0]+u[0], b[1]+u[1], z), (a[0]+u[0], a[1]+u[1], z)], WIRE)
    def hang(x, y, arm): o.tube((x, y, 7.5), (x, y, 6.33), .02, .02, WIRE, 3, False); o.tube((arm, y, 7.9), (x, y, 7.5), .035, .035, MAST, 4, False); o.tube((arm, y, 6.75), (x+(.5 if x < arm else -.5), y, 6.5), .03, .03, MAST, 4, False)
    n = -8.
    while n < TOP:
        X = crossings(n)
        if len(X) < 2: n += 50; continue
        gaps = [(b-a, (a+b)/2) for a, b in zip(X, X[1:])]
        if n < 285:       # lattice masts with two arms, standing on the platforms
            for i, (g, m) in enumerate(gaps):
                if g > 8:
                    c = C((m, n)); lattice(o, *c, .85, 9.6, .17)
                    for x in (X[i], X[i+1]): x = C((x, n))[0]; hang(x, c[1], c[0]); o.tube((c[0], c[1], 9.4), (x, c[1], 7.9), .03, .03, MAST, 4, False)
            n += 44
        else:             # gantries across all tracks
            P = [X[0]-3.2]; [P.append(m) for g, m in gaps if g > 4.35 and m-P[-1] > 17 and X[-1]-m > 9]; P.append(X[-1]+3.2); y = C((0, n))[1]
            for x in P: lattice(o, C((x, n))[0], y, .1, 8.6, .16)
            x0, x1 = C((P[0], n))[0], C((P[-1], n))[0]; [o.block(x0, x1, y+d-.05, y+d+.05, z, z+.1, MAST) for d in (-.22, .22) for z in (8.2, 8.75)]; k = int((x1-x0)/1.3)
            for i in range(k): a, b = x0+(x1-x0)*i/k, x0+(x1-x0)*(i+1)/k; s = i % 2; [o.poly([(a, y+d, 8.25+.5*s), (b, y+d, 8.75-.5*s), (b, y+d, 8.83-.5*s), (a, y+d, 8.33+.5*s)], MAST) for d in (-.22, .22)]
            for x in X: x = C((x, n))[0]; o.tube((x, y, 8.2), (x, y, 6.33), .035, .02, WIRE, 4, False)
            n += 58
    ends = [min(q, key=lambda p: p[1]) for q in T]; ends = [e for e in ends if e[1] < 25 and sum(math.dist(e, p) < 1 for q in T for p in q) == 1]
    for e in ends:        # buffer stops
        x, y = C(e)
        with o.at(x, y, .3, math.radians(3)): o.block(-1.35, 1.35, .2, .55, .75, 1.25, STRIPE); [o.block(s*.76-.12, s*.76+.12, -1.0, .5, 0, 1.0, STRIPE) for s in (-1, 1)]; [o.tube((s*.88, .5, 1.0), (s*.88, 1.0, 1.0), .19, .19, UNDER, 8) for s in (-1, 1)]; o.tube((0, .3, 1.25), (0, .3, 1.7), .05, .05, UNDER, 5); o.block(-.18, .18, .25, .35, 1.6, 1.95, TL)
    for n in (22, 92, 162, 218):       # blue platform signs under a clock
        X = crossings(n)
        for a, b in zip(X, X[1:]):
            if b-a < 8: continue
            x, y = C(((a+b)/2, n)); o.tube((x, y, .9), (x, y, 4.6), .06, .06, UNDER, 6); o.block(x-1.1, x+1.1, y-.06, y+.06, 3.3, 3.62, SIGNB); [o.block(x+s*.42-.36, x+s*.42+.36, y-.08, y+.08, 3.75, 4.4, SIGNB) for s in (-1, 1)]; o.tube((x, y-.1, 4.95), (x, y+.1, 4.95), .42, .42, PALE, 16); o.tube((x, y-.11, 4.95), (x, y+.11, 4.95), .05, .05, INK, 6)
    o.finish('overhead')
ALL = [flirt, pendolino, intercity, shed, overhead]
