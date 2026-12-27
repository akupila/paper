"""Landmarks modelled from photographs onto their footprints in OpenStreetMap, city by city. Called from build_landmarks.py; the kit is that of helsinki.py.
`at` and `yaw` in cities.json put them in place. Models made on an `outline` keep the map's axes (x east, y north); the others look to -y.
preview: $BLENDER --background --python scripts/helsinki.py -- preview out chrysler [x,y,z:x,y,z:fov ...]"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helsinki import *
_osm = {}
def outline(city, id, c=(0, 0), part=0):
    """Outer ring of a map object in metres east and north of `c`."""
    if city not in _osm:
        cfg = json.load(open(ROOT+'/cities.json'))[city]; k = 111320*math.cos(math.radians(cfg['lat'])); _osm[city] = (lambda g: ((g['lon']-cfg['lon'])*k, (g['lat']-cfg['lat'])*110950), {e['id']: e for e in json.load(open(f'{ROOT}/data/raw/{city}/core.json'))['elements']})
    f, E = _osm[city]; e = E[id]; g = e['geometry'] if 'geometry' in e else [m['geometry'] for m in e['members'] if m['role'] == 'outer'][part]
    return clean([(x-c[0], y-c[1]) for x, y in map(f, g)][:-1])
def clean(P, eps=.35):
    P = ccw(P); out = []
    for p in P:
        if not out or math.dist(p, out[-1]) > eps: out.append(p)
    return out if math.dist(out[0], out[-1]) > eps else out[:-1]
def straight(P, a=.10):
    """Drops corners that hardly turn."""
    out = []
    for i, p in enumerate(P):
        u, v = Vector(p)-Vector(P[i-1]), Vector(P[(i+1) % len(P)])-Vector(p)
        if abs(u.angle_signed(v, 0)) > a: out.append(p)
    return out
def inset(P, d):
    """The outline moved inwards by d (outwards if negative), corners mitred."""
    n = len(P); V = [Vector(p) for p in P]; out = []
    for i, p in enumerate(V):
        N = [Vector(((q-r).y, -(q-r).x)).normalized() for r, q in ((V[i-1], p), (p, V[(i+1) % n]))]; w = N[0]+N[1]; w = w*2/max(w.length_squared, .4); out.append((p.x-w.x*d, p.y-w.y*d))
    return out
def sides(P): return [(Vector(P[i]), Vector(P[(i+1) % len(P)])) for i in range(len(P))]
def face(o, a, b, P, off, m):
    """A flat shape on the wall from a to b: points as (metres along, height)."""
    e = (b-a).normalized(); n = Vector((e.y, -e.x)); o.poly([(a.x+e.x*u+n.x*off, a.y+e.y*u+n.y*off, z) for u, z in P], m)
def slab(o, a, b, u0, u1, z0, z1, d, m, back=.1):
    """A box standing out by d from the wall from a to b."""
    e = (b-a).normalized()
    with o.at(a.x, a.y, 0, math.atan2(e.y, e.x)): o.block(u0, u1, -d, back, z0, z1, m)
def roof(o, P, z0, z1, d, m, cap=None):
    """Sloping skirt over an outline with a flat top."""
    Q = inset(P, d); n = len(P)
    for i in range(n): j = (i+1) % n; o.poly([(*P[i], z0), (*P[j], z0), (*Q[j], z1), (*Q[i], z1)], m)
    o.poly([(*q, z1) for q in Q], cap or m); return Q
def letters(o, text, size, M, m, depth=.12):
    """Raised letters; M takes x along the line, y up, z out of the wall."""
    cu = bpy.data.curves.new('t', 'FONT'); cu.body = text; cu.size = size; cu.extrude = depth; cu.align_x = 'CENTER'; cu.resolution_u = 2; ob = bpy.data.objects.new('t', cu); bpy.context.collection.objects.link(ob); me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    V = [o.v(M @ v.co) for v in me.vertices]; k = o.slot(m)
    for f in me.polygons:
        try: o.bm.faces.new([V[i] for i in f.vertices]).material_index = k
        except ValueError: pass
    bpy.data.objects.remove(ob)
def on_wall(a, b, u, z, off=.3):
    e = (b-a).normalized(); return Matrix(((e.x, 0, e.y, a.x+e.x*u+e.y*off), (e.y, 0, -e.x, a.y+e.y*u-e.x*off), (0, 1, 0, z), (0, 0, 0, 1)))
def grid(o, P, z0, floors, h, gap, w, wh, skip=(), panes=(PANE,), lit=.35):
    """Plain windows, two triangles each, on every side of an outline."""
    for i, (a, b) in enumerate(sides(P)):
        L = (b-a).length
        if L < 1.6 or i in skip: continue
        n = max(1, round(L/gap))
        for j in range(n):
            u = L*(j+.5)/n
            for f in range(floors): z = z0+f*h; face(o, a, b, [(u-w/2, z), (u+w/2, z), (u+w/2, z+wh), (u-w/2, z+wh)], .04, GLOW if o.R.random() < lit else o.R.choice(panes))
def pediment(o, x0, x1, y0, y1, z, h, m, top=None):
    """Triangular gable over a front that looks to -y."""
    c = (x0+x1)/2; o.poly([(x0, y0, z), (x1, y0, z), (c, y0, z+h)], m)
    for s, x in ((-1, x0), (1, x1)): o.poly([(x, y0-.5, z), (c, y0-.5, z+h), (c, y1, z+h), (x, y1, z)], top or m); o.poly([(x, y0-.5, z-.5), (c, y0-.5, z+h-.5), (c, y0-.5, z+h), (x, y0-.5, z)], m); o.poly([(x, y0-.5, z-.5), (c, y0-.5, z+h-.5), (c, y0, z+h-.5), (x, y0, z-.5)], m)
def figure_(o, x, y, z, h, m): o.rev([(h*.16, z), (h*.15, z+h*.45), (h*.19, z+h*.70), (h*.07, z+h*.80), (h*.085, z+h*.90), (.01, z+h)], m, 7, (x, y))
SHOP = mat((.36, .215, .095), .5, SIGN); GLOW = mat((.185, .105, .044), .5, SIGN); NEON = mat((.95, .95, .92), .4, SIGN)

# ---------------------------------------------------------------- Helsinki
def stockmann():
    """The department store: dark brick piers the full height of the front, two set-back storeys and a steep metal roof; at the south end the red and sandstone Argos house with its corner turret."""
    o = K(); C = (-217, -525); BR = mat((.150, .078, .058), .88); BR2 = mat((.185, .098, .072), .88); RF = mat((.235, .25, .265), .42); BZ = mat((.055, .06, .055), .5)
    A = clean([(x-C[0], y-C[1]) for x, y in ((-202.4, -578.5), (-177.3, -577.3), (-169.5, -577.1), (-171.5, -534.1), (-203, -535), (-216, -545), (-223.7, -549.6))])
    P = clean([p for p in outline('helsinki', 122595241, C) if p[1] > -10])+[]; P = straight(clean([(-171.6-C[0], -531.9-C[1]), (-174-C[0], -482.4-C[1]), (-174.8-C[0], -467.3-C[1]), (-218.6-C[0], -469.4-C[1]), (-231.1-C[0], -473.2-C[1]), (-242.3-C[0], -480.2-C[1]), (-263.7-C[0], -496-C[1]), (-223.7-C[0], -549.6-C[1]), (-216-C[0], -545-C[1]), (-203-C[0], -535-C[1])]), .05)
    o.prism(P, -.3, 23.5, BR, RF); P1 = inset(P, 1.3); o.prism(P1, 23.5, 27.3, BR2, RF); o.mould(P, [(0, 21.4), (.35, 21.6), (.35, 22.3), (.7, 22.6), (.7, 23.3), (0, 23.6)], BR2); o.mould(P1, [(0, 26.4), (.5, 26.8), (.5, 27.3), (0, 27.4)], RF); roof(o, inset(P1, -.4), 27.3, 35.5, 7.2, RF)
    for i, (a, b) in enumerate(sides(P)):
        L = (b-a).length; mid = (a+b)/2
        if L < 6 or mid.y < -8 and mid.x > -8: continue       # the side towards the Argos house
        n = max(2, round(L/2.7)); s = L/n
        for j in range(n+1): slab(o, a, b, j*s-.42, j*s+.42, 4.7, 21.6, .55, BR2)
        for j in range(n):
            u0, u1 = j*s+.42, (j+1)*s-.42; face(o, a, b, [(u0, 5.0), (u1, 5.0), (u1, 21.0), (u0, 21.0)], .05, BZ)
            for f in range(4): z = 5.5+f*4.0; face(o, a, b, [(u0+.12, z), (u1-.12, z), (u1-.12, z+2.9), (u0+.12, z+2.9)], .09, GLOW if o.R.random() < .5 else PANE)
            if j % 5 == 2: slab(o, a, b, u0-.5, u1+.5, -.3, 4.7, .3, BR)
            else: face(o, a, b, [(u0-.3, .5), (u1+.3, .5), (u1+.3, 3.9), (u0-.3, 3.9)], .06, SHOP)
        slab(o, a, b, 0, L, 4.15, 4.6, 1.9 if L > 30 else .6, BZ)
        for (a1, b1), z, h, g in ((sides(P)[i], 0, 0, 0), (sides(P1)[i], 24.2, 1.8, 2.7)):
            if g:
                L1 = (b1-a1).length; n1 = max(1, round(L1/g))
                for j in range(n1): u = L1*(j+.5)/n1; o.win(a1, b1, u, z, 1.35, h, False, WHITE, None, .13, .1, 1, False)
        face(o, a, b, [(0, 21.45), (0, 21.45), (L, 21.45)], .01, BR)
        if L > 30: letters(o, 'STOCKMANN', 3.0, on_wall(a, b, L*.5, 4.9, 1.7), NEON)
    W = min(P, key=lambda p: p[0]); k = P.index(W); s0, s1 = sides(P)[k-1], sides(P)[k]       # the sharp corner on Mannerheimintie carries the name twice, letter over letter
    for (a, b), u in ((s0, (s0[1]-s0[0]).length-2.0), (s1, 2.0)):
        for i, ch in enumerate('STOCKMANN'): letters(o, ch, 2.0, on_wall(a, b, u, 19.0-i*1.62, .75), NEON)
    TQ = mat((.16, .34, .33), .12, GLASS); LT = mat((.62, .68, .67), .4); T = [(x-C[0], y-C[1]) for x, y in ((-218.5, -518), (-219, -523), (-214, -524), (-213, -519))]      # glass lift tower
    o.prism(T, 34, 50.5, TQ); [o.tube((*p, 34), (*p, 53.5), .16, .16, LT, 5) for p in T]; [o.mould(ccw(T), [(.02, 35.5+i*1.5), (.16, 35.5+i*1.5), (.16, 35.7+i*1.5), (.02, 35.7+i*1.5)], LT) for i in range(12)]
    # Argos house
    RD = mat((.36, .115, .07), .86); SS = mat((.60, .53, .42), .85, CARVED); SL = mat((.20, .235, .25), .5); Q = straight(A, .05); o.prism(Q, -.3, 20.6, RD, SL); roof(o, inset(Q, .2), 20.6, 27.2, 5.5, SL)
    for a, b in sides(Q):
        L = (b-a).length; mid = (a+b)/2
        if L < 6 or mid.y > -22: continue
        n = max(2, round(L/3.0)); s = L/n; slab(o, a, b, 0, L, -.3, 4.9, .18, SS); slab(o, a, b, 0, L, 19.8, 20.7, .6, SS); [slab(o, a, b, 0, L, z, z+.35, .12, SS) for z in (8.6, 12.4, 16.2)]
        for j in range(n):
            u = s*(j+.5); o.win(a+(b-a).normalized()*0, b, u, .3, 2.1, 3.6, True, SS, SHOP, .3, .3)
            for z, h in ((5.6, 2.4), (9.4, 2.4), (13.2, 2.3), (17.0, 2.1)): o.win(a, b, u, z, 1.45, h, False, SS, None, .24, .16, 1)
        for u in ([L*.25, L*.75] if L > 24 else [L*.55]):       # stepped gables with little spires, above bays with balconies
            slab(o, a, b, u-3.1, u+3.1, 20.6, 23.0, .25, RD, 1.0); face(o, a, b, [(u-3.1, 23.0), (u+3.1, 23.0), (u, 27.6)], .25, RD); face(o, a, b, [(u-3.1, 23.0), (u+3.1, 23.0), (u, 27.6)], -1.0, RD)
            for t in (-1, 1): slab(o, a, b, u+t*2.9-.35, u+t*2.9+.35, 20.6, 24.4, .35, SS, .5); slab(o, a, b, u+t*1.5-.25, u+t*1.5+.25, 23.0, 26.2, .35, SS, .4)
            slab(o, a, b, u-.25, u+.25, 26.8, 29.0, .35, SS, .3); o.win(a, b, u, 21.2, 2.0, 1.9, True, SS, None, .2, .35)
            for z in (9.0, 12.8): slab(o, a, b, u-2.2, u+2.2, z, z+.2, 1.0, SS); [slab(o, a, b, u-2.2+i*.48, u-2.1+i*.48, z+.2, z+1.1, 1.0, IRON, -.92) for i in range(10)]; slab(o, a, b, u-2.2, u+2.2, z+1.05, z+1.15, 1.0, IRON, -.9)
    t = Vector((-199.6-C[0], -574.4-C[1])); R = ngon(4.1, 8, math.pi/8, t)
    with o.at(): o.prism(R, -.3, 24.6, SS, SL); o.windows(R, [(5.6, 1.3, 2.5, False), (9.4, 1.3, 2.5, False), (13.2, 1.3, 2.4, False), (17, 1.3, 2.2, False), (21, 1.2, 2.3, True)], 3.2, SS); [o.mould(R, [(0, z), (.3, z+.1), (.3, z+.4), (0, z+.5)], SS) for z in (4.7, 12.3, 20.2, 24.2)]
    o.rev([(4.6, 24.6), (3.6, 27), (2.4, 30.2), (1.1, 33.6), (.12, 36.4), (.35, 36.8), (.05, 37.3), (.04, 39.8)], SL, 8, t, math.pi/8, math.pi/8+tau); [o.win(R[i], R[(i+1) % 8], 1.57, 25.4, .8, 1.3, True, SS, PANE, .2, -.2) for i in range(0, 8, 2)]
    o.finish('stockmann')

def svenska():
    """The Swedish Theatre: smooth white plaster, a rounded back towards Mannerheimintie with arched windows, the auditorium drum rising above it."""
    o = K(); C = (-129, -621); WP = mat((.86, .855, .83), .72, CARVED); RF = mat((.17, .18, .19), .5)
    L1, L3, L4 = [clean(outline('helsinki', i, C)) for i in (1235179609, 89385107, 89385108)]
    o.prism(L1, -.3, 5.8, WP, RF); o.prism(L3, 5.6, 14.6, WP, RF); o.mould(L3, [(0, 13.6), (.5, 13.9), (.85, 14.3), (.85, 14.7), (0, 14.9)], WP); o.mould(L3, [(0, 11.6), (.18, 11.7), (.18, 11.95), (0, 12)], WP); o.prism(L4, 14.6, 20.8, WP, RF); o.mould(L4, [(0, 19.4), (.4, 19.7), (.9, 20.3), (1.0, 20.9), (0, 21.4)], WP); roof(o, inset(L4, .3), 21, 22.6, 6, RF)
    for a, b in sides(L3):
        L = (b-a).length
        if L < 3: continue
        curved = L < 8 and (a+b).x/2 < -20; n = 1 if curved else max(1, round(L/3.5))
        for j in range(n):
            u = L*(j+.5)/n
            if curved: o.win(a, b, u, 6.4, 1.9, 4.2, True, WP, None, .12, .06, 1); o.win(a, b, u, 1.2, 1.9, 3.0, True, WP, SHOP, .12, .06, 1)
            else: o.win(a, b, u, 6.2, 1.3, 3.8, False, WP, None, .1, .05, 1); o.win(a, b, u, 1.4, 1.3, 2.4, False, WP, None, .1, .05)
            o.win(a, b, u, 12.3, 1.5, .9, False, WP, None, 0)
    W = min(L3, key=lambda p: p[0]); i = L3.index(W); a, b = sides(L3)[i]; letters(o, 'SVENSKA TEATERN', 1.0, on_wall(a, b, (b-a).length/2, 10.7, .4), mat((.08, .08, .085), .5)); slab(o, Vector((-24, -26)), Vector((14, -24.5)), 13, 25, 3.8, 4.3, 3.0, IRON)
    o.finish('svenska')

def ateneum():
    """The Ateneum: three storeys of buff plaster and brick, arcaded top windows, a gabled centre and corner pavilions. The front looks to -y."""
    o = K(); BF = mat((.52, .42, .30), .84, CARVED); TR = mat((.64, .56, .44), .82, CARVED); RB = mat((.36, .19, .12), .86, CARVED); w, d, H = 38.4, 50, 18.6; P = rect(-w, w, 0, d); o.prism(P, -.3, H, BF, DARK); fr = (Vector((-w, 0)), Vector((w, 0)))
    for x0, x1, t in ((-w, -w+9, .9), (w-9, w, .9), (-7.5, 7.5, 1.5)): o.block(x0, x1, -t, .2, -.3, H, BF, DARK)
    prof = [(-w, -.9), (-w+9, -.9), (-w+9, 0), (-7.5, 0), (-7.5, -1.5), (7.5, -1.5), (7.5, 0), (w-9, 0), (w-9, -.9), (w, -.9), (w, d), (-w, d)]; [o.mould(prof, [(0, z), (.28, z+.12), (.28, z+.45), (0, z+.55)], TR) for z in (5.6, 11.6)]; o.mould(prof, [(0, 16.7), (.25, 16.9), (.25, 17.5), (.9, 18.0), (1.0, 18.6), (0, 18.9)], TR); o.mould(prof, [(.05, 16.0), (.05, 16.7)], RB)
    for i in range(9): z = .2+i*.6; o.mould(prof, [(0, z), (.10, z+.04), (.10, z+.46), (0, z+.5)], TR)       # rustication
    X = [-w+2.6, -w+6.4]+[-26.6+i*3.75 for i in range(5)]+[11.6+i*3.75 for i in range(5)]+[w-6.4, w-2.6]
    for x in X:
        t = .9 if abs(x) > w-9 else 0; a, b = (-w, -t), (w, -t); o.win(a, b, w+x, 1.4, 1.35, 2.9, False, TR, None, .2, .22, 1); o.win(a, b, w+x, 6.9, 1.4, 3.6, True, TR, None, .28, .2, 1); [o.win(a, b, w+x+q, 12.7, 1.05, 2.9, True, TR, None, .2, .16) for q in (-.75, .75)]
    a, b = (-w, -1.5), (w, -1.5); [o.win(a, b, w+x, 0, 2.2, 4.4, False, TR, OAK, .3, .25, 1) for x in (-3.4, 0, 3.4)]; [o.win(a, b, w+x, 6.7, 1.9, 4.0, True, TR, None, .3, .25, 1) for x in (-4.4, 0, 4.4)]; o.win(a, b, w, 12.0, 6.2, 4.5, True, TR, GLOW, .45, .35, 5)
    for x in (-6.6, -4.3, 4.3, 6.6): figure_(o, x, -2.2, 12.2, 4.4, TR); o.block(x-.6, x+.6, -2.6, -1.4, 11.7, 12.2, TR)
    o.block(-8.0, 8.0, -1.9, 4, H, H+1.0, TR); pediment(o, -8.4, 8.4, -1.9, 12, H+1.0, 4.4, TR, DARK); figure_(o, 0, -1.7, H+5.2, 2.4, TR); o.tube((0, 2, H+4), (0, 2, H+15), .1, .05, WHITE, 6)
    for i in range(11): o.win((-w, -1.95), (w, -1.95), w-4+i*.8, H+1.4, .5, 1.1+min(i, 10-i)*.32, True, TR, RB, .06, .06, sill=False)
    o.hip(-w-.4, -9, -.5, 13, H+.2, H+4.6, DARK); o.hip(9, w+.4, -.5, 13, H+.2, H+4.6, DARK); o.hip(-w-.4, -w+13, 10, d+.4, H+.2, H+4.4, DARK); o.hip(w-13, w+.4, 10, d+.4, H+.2, H+4.4, DARK); o.hip(-w-.4, w+.4, d-13, d+.4, H+.2, H+4.4, DARK)
    for x in (-30, -20, -13, 13, 20, 30): o.block(x-.9, x+.9, 5.4, 7.0, H+3, H+6.4, RB)
    o.windows([(w, 0), (w, d), (-w, d), (-w, 0)], [(1.4, 1.3, 2.8, False), (6.9, 1.4, 3.4, True), (12.8, 1.4, 2.8, True)], 3.9, TR, skip=(3,), d=.15)
    o.finish('ateneum')

def kiasma():
    """Kiasma: a long zinc shell that bends and swells towards the north, where it ends in a wall of glass; the west side stands upright in pale plaster. Map axes."""
    o = K(); C = (-515, -102); ZN = mat((.155, .17, .185), .45); AL = mat((.60, .62, .62), .5); GL = mat((.10, .15, .155), .07, GLASS); MU = mat((.16, .13, .11), .5); WL = mat((.64, .64, .62), .7)
    W = [(-512.7, -161.6), (-515.4, -138.1), (-518.4, -111.5), (-521.4, -88), (-531.6, -75.5), (-543.6, -64.1)]; E = [(-486.1, -155.1), (-488.2, -136), (-490.7, -113.1), (-496.9, -91), (-509.4, -66.9), (-526, -41.5)]; H = [14.5, 16.4, 19.2, 22.2, 25, 27.6]
    def lerp(S, t): t = min(t*(len(S)-1), len(S)-1.0001); i = int(t); f = t-i; a, b = S[i], S[i+1]; return a+(b-a)*f if not isinstance(a, tuple) else (a[0]+(b[0]-a[0])*f, a[1]+(b[1]-a[1])*f)
    N, M = 26, 14; rows = []
    for i in range(N+1):
        t = i/N; w, e, h = lerp(W, t), lerp(E, t), lerp(H, t); q = [Vector((e[0]-C[0]+(w[0]-e[0])*(1-math.cos(a)**.8)*.94, e[1]-C[1]+(w[1]-e[1])*(1-math.cos(a)**.8)*.94, h*math.sin(a)**.74)) for a in (math.pi/2*j/M for j in range(M+1))]; rows.append(q+[Vector((w[0]-C[0], w[1]-C[1], h-.2)), Vector((w[0]-C[0], w[1]-C[1], -.3))])
    for i in range(N):
        for j in range(M+2): f = [rows[i][j], rows[i+1][j], rows[i+1][j+1], rows[i][j+1]]; o.poly(f, WL if j == M+1 else ZN, j < M)
        if i % 2 == 0:       # standing seams, and the skylights that scoop light into the galleries
            for j in range(2, M): a, b = rows[i][j], rows[i][j+1]; n = Vector((0, 0, .08))+(a-rows[i][M]).normalized()*.06; o.poly([a, b, b+n, a+n], ZN)
        if i in (6, 10, 14, 18, 22): a, b, c, d_ = rows[i][M-4], rows[i+1][M-4], rows[i+1][M-2], rows[i][M-2]; u = Vector((0, 0, 1.6)); o.poly([a, b, c+u, d_+u], AL); o.poly([d_, c, c+u, d_+u], GL); o.poly([a, d_, d_+u], ZN); o.poly([b, c, c+u], ZN)
    for r, s in ((rows[0], -1), (rows[-1], 1)):
        o.poly(r, GL); g, h = r[-1], max(p.z for p in r); e = Vector((r[0].x-g.x, r[0].y-g.y, 0)); n = Vector((e.y, -e.x, 0)).normalized()*(.12 if s > 0 else -.12)
        at = lambda k: max((p.z for p in r if ((p-g).x*e.x+(p-g).y*e.y)/e.length_squared >= k-.02), default=0)
        for i in range(1, 12): k = i/12; z = at(k); p = g+e*k+n; o.tube((p.x, p.y, 0), (p.x, p.y, z), .10, .10, MU, 4)
        for i in range(1, 7):
            z = h*i/7; ks = [k/40 for k in range(41) if at(k/40) >= z]; k1 = max(ks or [0]); p, q = g+n, g+e*k1+n; o.tube((p.x, p.y, z), (q.x, q.y, z), .10, .10, MU, 4)
        for p, q in zip(r, r[1:]): o.tube(p+n, q+n, .45, .45, MU, 5)
        if s > 0: a, b = g+n*1.5+e*.30, g+n*1.5+e*.62; o.poly([(a.x, a.y, h*.42), (b.x, b.y, h*.42), (b.x, b.y, h*.60), (a.x, a.y, h*.60)], MU); a, b = g+n+e*.04, g+n+e*.75; o.poly([(a.x, a.y, .6), (b.x, b.y, .6), (b.x, b.y, h*.26), (a.x, a.y, h*.26)], GLOW)
    a, b = Vector((W[4][0]-C[0], W[4][1]-C[1])), Vector((W[0][0]-C[0], W[0][1]-C[1]))
    for p, q in zip(W[::-1], W[::-1][1:]):
        p, q = Vector((p[0]-C[0], p[1]-C[1])), Vector((q[0]-C[0], q[1]-C[1])); L = (q-p).length; n = max(1, round(L/6)); [face(o, p, q, [(L*(j+.2)/n, z), (L*(j+.8)/n, z), (L*(j+.8)/n, z+1.6), (L*(j+.2)/n, z+1.6)], .05, GLOW if o.R.random() < .4 else PANE) for j in range(n) for z in (1.2, 6.8)]
    o.finish('kiasma')

def palace():
    """The Presidential Palace: pale yellow plaster, white columns, black roofs, two low wings around the court towards the harbour. The front looks to -y."""
    o = K(); YE = mat((.72, .60, .33), .8, CARVED); BK = mat((.055, .058, .062), .45); w = 24.6; o.block(-w, w, -13.6, 36, -.3, 15.6, YE, BK); P = rect(-w, w, -13.6, 36); fr = ((-w, -13.6), (w, -13.6))
    o.mould(P, [(0, 14.2), (.3, 14.5), (.7, 15.1), (.8, 15.6), (0, 15.9)], WHITE); o.mould(P, [(0, 4.9), (.15, 5.0), (.15, 5.3), (0, 5.4)], WHITE); o.hip(-w-.6, w+.6, -14.2, 1, 15.8, 19.6, BK); o.hip(-w-.6, -w+13, -8, 36.6, 15.8, 19.4, BK); o.hip(w-13, w+.6, -8, 36.6, 15.8, 19.4, BK)
    for i in range(11):
        x = -21+i*4.2; o.win(*fr, w+x, 1.2, 1.3, 2.5, False, WHITE, None, .16, .12, 1); o.win(*fr, w+x, 6.3, 1.4, 3.3, False, WHITE, None, .24, .16, 1); o.win(*fr, w+x, 11.3, 1.3, 1.9, False, WHITE, None, .16, .12, 1)
    o.windows(P, [(1.2, 1.3, 2.4, False), (6.3, 1.4, 3.1, False), (11.3, 1.3, 1.9, False)], 4.1, WHITE, skip=(0,), d=.12)
    o.block(-9.6, 9.6, -16.6, -13.4, -.3, 5.0, YE, STEP); [o.win((-9.6, -16.6), (9.6, -16.6), 9.6+x, .2, 2.0, 3.7, True, WHITE, OAK if abs(x) < 1 else None, .2, .15) for x in (-6.4, -3.2, 0, 3.2, 6.4)]
    for i in range(6): o.column(-8.4+i*3.36, -15.7, 5.0, 13.4, .55, WHITE, 14)
    o.block(-9.6, 9.6, -16.4, -13.4, 13.4, 15.0, WHITE); pediment(o, -10, 10, -16.4, -4, 15.0, 3.6, WHITE, BK); o.tube((0, -2, 18), (0, -2, 30), .12, .05, WHITE, 6)
    for s in (-1, 1):
        x0, x1 = (-w, -w+8.4) if s < 0 else (w-8.4, w); o.block(x0, x1, -36.6, -13, -.3, 6.4, YE, BK); Q = rect(x0, x1, -36.6, -13); o.mould(Q, [(0, 5.6), (.4, 5.9), (.5, 6.5), (0, 6.7)], WHITE); o.windows(Q, [(1.3, 1.5, 3.0, True)], 3.3, WHITE, skip=(0, 2)); c = (x0+x1)/2
        [o.column(c+k*2.3, -38.2, 0, 5.4, .42, WHITE, 12) for k in (-1.5, -.5, .5, 1.5)]; o.block(c-4.4, c+4.4, -38.9, -36.5, 5.4, 6.4, WHITE); pediment(o, c-4.6, c+4.6, -38.9, -32, 6.4, 1.8, WHITE, BK)
    for i in range(24): x = -16+i*32/23; o.tube((x, -36.4, 0), (x, -36.4, 2.6), .045, .045, IRON, 4)
    o.block(-16, 16, -36.45, -36.35, 2.2, 2.3, IRON); o.block(-16, 16, -36.6, -36.2, -.3, .5, GRAN)
    for x in (-15, -8, -5, 4, 9, 16): o.block(x-1.1, x+1.1, -7.6, -6, 18, 21.4, BK)
    o.finish('palace')
HELSINKI = [stockmann, svenska, ateneum, kiasma, palace]

# ---------------------------------------------------------------- New York
def chrysler():
    """The Chrysler Building above its 60th floor: the last brick storeys, steel eagles, seven tiers of radiating arches and the needle. Origin: middle of the shaft; its sides along x and y."""
    o = K(); BW = mat((.62, .61, .58), .75, FLOOD); ST = mat((.66, .66, .65), .30, METAL); DG = mat((.15, .15, .16), .6); TRI = mat((.62, .56, .42), .4, SIGN); h = 11.0
    o.block(-h, h, -h+3, h-3, 196, 213, BW); o.block(-h+3, h-3, -h, h, 196, 213, BW); o.block(-h+1, h-1, -h+1, h-1, 196, 216, BW)
    for k in range(4):
        with o.at(a=k*math.pi/2):
            for i in range(5):
                x = -5.2+i*2.6; o.block(x-.85, x+.85, -h-.06, -h+.1, 199, 219, DG)
                for f in range(6): face(o, Vector((x-.8, -h)), Vector((x+.8, -h)), [(0, 199.6+f*3.3), (1.6, 199.6+f*3.3), (1.6, 201.8+f*3.3), (0, 201.8+f*3.3)], .10, GLOW if o.R.random() < .4 else PANE)
            for s in (-1, 1):       # eagles leaning out from the corners
                with o.at(s*(h-1.2), -h+3.2, 204.5): o.loft([[o.M @ Vector(p) for p in ((-.9, 0, -1), (.9, 0, -1), (.9, 0, 1), (-.9, 0, 1), (-.9, 0, -1))], [o.M @ Vector(p) for p in ((-.7, -3.2, .3), (.7, -3.2, .3), (.7, -3.2, 1.7), (-.7, -3.2, 1.7), (-.7, -3.2, .3))], [o.M @ Vector(p) for p in ((-.12, -4.8, .5), (.12, -4.8, .5), (.12, -4.8, .9), (-.12, -4.8, .9), (-.12, -4.8, .5))]], lambda i, j: ST, False)
    tiers = [(10.9, 212, 24.0), (9.6, 222, 21.5), (8.3, 231.5, 19.0), (7.0, 240.5, 16.5), (5.7, 249, 14.5), (4.5, 257, 12.5), (3.3, 264.5, 11.0)]
    for n, (r, z, H) in enumerate(tiers):
        arch = lambda t, f=1.0: (r*f*.97*math.cos(t)*(1 if True else 0), z+H*f*max(0, math.sin(t))**.92); N = 18; A = [arch(math.pi*i/N) for i in range(N+1)]; y = r
        for k in range(4):
            with o.at(a=k*math.pi/2):
                o.poly([(x, -y, q) for x, q in A], ST); up = [Vector((x, -y, q)) for x, q in A]; back = [Vector((x*.25, -y*.05, z+(q-z)*1.0)) for x, q in A]
                for i in range(N): o.poly([up[i], up[i+1], back[i+1], back[i]], ST, True)
                for i in range(N): a, b = A[i], A[i+1]; f = .93; c = lambda p: (p[0]*f, z+(p[1]-z)*f); o.poly([(a[0], -y-.22, a[1]), (b[0], -y-.22, b[1]), (*[(c(b))[0]], -y-.22, c(b)[1]), (c(a)[0], -y-.22, c(a)[1])], ST); o.poly([(a[0], -y, a[1]), (b[0], -y, b[1]), (b[0], -y-.22, b[1]), (a[0], -y-.22, a[1])], ST)
                m = 9 if n < 2 else 7 if n < 5 else 5
                for i in range(m):       # triangular windows, standing around the arch like rays
                    t = math.pi*(i+.8)/(m+.6); dt = math.pi/(m+.6)*.36; f0, f1 = .62, .88; p, q, s = arch(t-dt, f0), arch(t+dt, f0), arch(t, f1); o.poly([(p[0], -y-.10, p[1]), (q[0], -y-.10, q[1]), (s[0], -y-.10, s[1])], TRI)
                    for u, v in ((p, s), (s, q)): o.tube((u[0], -y-.1, u[1]), (v[0], -y-.1, v[1]), .10, .10, ST, 3)
    P = [(3.0, 266), (2.2, 274), (1.45, 281), (.85, 290), (.42, 301), (.18, 312), (.05, 319)]
    for (r0, z0), (r1, z1) in zip(P, P[1:]):
        for k in range(8): a, b = tau*k/8, tau*(k+1)/8; q = [1.0, .72]; f0, f1 = q[k % 2], q[(k+1) % 2]; o.poly([(r0*f0*math.cos(a), r0*f0*math.sin(a), z0), (r0*f1*math.cos(b), r0*f1*math.sin(b), z0), (r1*f1*math.cos(b), r1*f1*math.sin(b), z1), (r1*f0*math.cos(a), r1*f0*math.sin(a), z1)], ST)
    o.finish('chrysler')

def grandcentral():
    """Grand Central Terminal: three great arched windows between paired columns, the clock with Mercury above, the terminal's copper roofs behind. Origin: middle of the front, which looks to -y (down Park Avenue)."""
    o = K(); LS = mat((.47, .43, .36), .82, FLOOD); LT = mat((.56, .52, .44), .82, CARVED); CU = mat((.24, .36, .31), .6); w, d = 60, 103
    o.block(-w, w, 6, d, -.3, 23, LS, DARK); o.mould(rect(-w, w, 6, d), [(0, 20.6), (.5, 21), (1.0, 21.8), (1.0, 22.4), (0, 22.8)], LT); o.windows(rect(-w, w, 6, d), [(1, 2.4, 4.2, False), (8, 1.8, 3.4, False), (14, 1.8, 3.4, False)], 5.2, LT, skip=(0,), d=.2); [o.win((-w, 6), (w, 6), w+s*(38+i*8), z, 1.8, 3.4, False, LT) for s in (-1, 1) for i in range(3) for z in (8, 14)]
    o.block(-33, 33, 0, 60, -.3, 30, LS, DARK); fr = ((-33, 0), (33, 0)); o.block(-34, 34, -2.6, .1, -.3, 6.6, LS, STEP)
    for x in (-19, 0, 19):
        o.win(*fr, 33+x, 7.6, 9.0, 16.4, True, LT, GLOW, .9, .5, 7); o.block(x-1, x+1, -.9, 0, 24.2, 26.0, LT)
    for x in (-28.4, -9.5, 9.5, 28.4):
        for s in (-1.75, 1.75): o.column(x+s, -1.35, 6.6, 25.0, .95, LT, 16)
        o.win(*fr, 33+x, 8.4, 1.5, 5.4, False, LT, None, .3, .2) if abs(x) < 20 else None
        o.block(x-3.1, x+3.1, -2.5, 0, 25.0, 26.2, LT)
    o.mould([(33, 20), (-33, 20), (-33, 0), (33, 0)][::-1][:4], [(0, 25), (.6, 25.3), (.6, 26.2), (1.5, 27.2), (1.7, 28), (0, 28.2)], LT, False); o.mould([(-33, 30), (-33, 0), (33, 0), (33, 30)], [(0, 25), (.6, 25.3), (.6, 26.2), (1.7, 27.2), (1.9, 28), (0, 28.3)], LT, False); o.block(-31, 31, -.6, 1.4, 28, 32.2, LS)
    letters(o, 'GRAND CENTRAL TERMINAL', 1.7, on_wall(Vector((-33, 0)), Vector((33, 0)), 33, 29.2, .75), DARK, .06)
    CK = mat((.92, .74, .34), .5, SIGN); o.block(-6.4, 6.4, -1.4, 1.6, 32.2, 34.4, LT); o.rev([(2.6, -.35), (2.6, .35), (0, .36)], LT, 24); o.poly([(2.0*math.cos(tau*i/24), -2.05, 36.2+2.0*math.sin(tau*i/24)) for i in range(24)], CK); [o.tube((2.25*math.cos(tau*i/20), -1.9, 36.2+2.25*math.sin(tau*i/20)), (2.25*math.cos(tau*(i+1)/20), -1.9, 36.2+2.25*math.sin(tau*(i+1)/20)), .34, .34, LT, 6) for i in range(20)]
    o.tube((0, -2.1, 36.2), (.7, -2.1, 37.0), .1, .1, BLACK, 4); o.tube((0, -2.1, 36.2), (-.3, -2.1, 37.7), .08, .08, BLACK, 4)
    for x, z, h in ((0, 38.4, 8.6), (-5.6, 34.4, 5.0), (5.6, 34.4, 5.0), (-3.4, 36.6, 3.0), (3.4, 36.6, 3.0)): figure_(o, x, -.2, z, h, LT)
    o.poly([(-.3, -.2, 43), (-4.6, .2, 45.6), (-1, .2, 41.4)], LT); o.poly([(.3, -.2, 43), (4.6, .2, 45.6), (1, .2, 41.4)], LT); o.tube((.4, -.4, 44), (1.9, -.9, 47), .22, .14, LT, 6)
    for x, s in ((-13, 1), (13, -1)): o.block(x-7, x+7, -.6, 1.4, 32.2, 33.0, LT)
    o.block(-21, 21, 14, 98, 23, 33.5, LS, CU); o.gable(-21, 21, 14, 98, 33.5, 40.5, CU, LS, .8); [o.win(p, q, 6+i*12, 24.6, 6.2, 7.6, True, LT, None, .4, .3, 3) for p, q in (((21, 14), (21, 98)), ((-21, 98), (-21, 14))) for i in range(7)]
    o.finish('grandcentral')

def patrick():
    """St Patrick's Cathedral: white marble Gothic, twin spires of 100 m on Fifth Avenue. Origin: middle of the front; the nave runs along +x."""
    o = K(); MB = mat((.70, .69, .655), .78, CARVED); SL = mat((.13, .145, .155), .6); L = 94
    def pinnacle(x, y, z, h, r=.55): o.block(x-r, x+r, y-r, y+r, z, z+h*.45, MB); o.rev([(r*1.5, z+h*.45), (r*.95, z+h*.5), (.04, z+h)], MB, 4, (x, y), math.pi/4, math.pi/4+tau)
    o.block(2, L-15, -15.5, 15.5, -.3, 13.5, MB, SL); o.block(2, L-10, -8.2, 8.2, 0, 26, MB); o.at(a=0); o.stack.pop()
    with o.at(a=-math.pi/2): o.gable(-8.2, 8.2, 1, L-10, 26, 37.5, SL, MB, .3)
    o.block(47, 63, -23, 23, -.3, 26, MB); o.gable(47, 63, -23, 23, 26, 37.5, SL, MB, .3); [o.win(a, b, 8, 7, 7.0, 17, True, MB, GLOW, .5, .3, 5) for a, b in (((47, -23), (63, -23)), ((63, 23), (47, 23)))]
    o.prism([(L-10+8.2*math.cos(t), 8.2*math.sin(t)) for t in (-math.pi/2+math.pi*i/6 for i in range(7))], 0, 26, MB); o.rev([(8.6, 26), (0, 37.5)], SL, 6, (L-10, 0), -math.pi/2, math.pi/2); o.prism([(L-15+14*math.cos(t), 14*math.sin(t)) for t in (-math.pi/2+math.pi*i/8 for i in range(9))], 0, 12.5, MB, SL)
    for s in (-1, 1):
        for i in range(12):
            x = 13+i*6.1
            if 46 < x < 64: continue
            a, b = ((0, -15.5), (L, -15.5)) if s < 0 else ((L, 15.5), (0, 15.5)); c, e = ((0, -8.2), (L, -8.2)) if s < 0 else ((L, 8.2), (0, 8.2)); u = x+3.05 if s < 0 else L-x-3.05
            if x+3 < L-16 and not 44 < x+3 < 66: o.win(a, b, u, 3.6, 3.0, 8.2, True, MB, None, .35, .25, 2); o.win(c, e, u, 15.5, 2.9, 9.0, True, MB, GLOW, .35, .25, 2)
            o.block(x-.55, x+.55, min(s*15.3, s*17.2), max(s*15.3, s*17.2), 0, 14.5, MB); pinnacle(x, s*16.3, 14.5, 9.5); o.tube((x, s*16.3, 16), (x, s*8.2, 23.5), .32, .32, MB, 4); pinnacle(x, s*8.4, 26, 6, .4)
        for q in (47, 63): pinnacle(q, s*23, 0, 40, 1.3)
    o.block(0, 6, -9, 9, 0, 27, MB); o.poly([(-.4, -8.6, 27), (-.4, 8.6, 27), (-.4, 0, 39.5)], MB); o.poly([(-.4, -8.6, 27), (-.4, 0, 39.5), (6, 0, 39.5), (6, -8.6, 27)], MB); o.poly([(-.4, 8.6, 27), (-.4, 0, 39.5), (6, 0, 39.5), (6, 8.6, 27)], MB)
    a, b = (0, 9), (0, -9); o.win(a, b, 9, 0, 5.2, 10.5, True, MB, OAK, 1.3, .8); o.poly([(3.9*0-.7, 4.2*math.cos(tau*i/24), 20.5+4.2*math.sin(tau*i/24)) for i in range(24)], GLOW); [o.tube((-.8, 0, 20.5), (-.8, 4.2*math.cos(tau*i/12), 20.5+4.2*math.sin(tau*i/12)), .13, .13, MB, 3) for i in range(12)]; [o.tube((-.8, q*math.cos(tau*i/20), 20.5+q*math.sin(tau*i/20)), (-.8, q*math.cos(tau*(i+1)/20), 20.5+q*math.sin(tau*(i+1)/20)), t, t, MB, 4) for q, t in ((4.3, .4), (2.1, .15)) for i in range(20)]
    for s in (-1, 1):
        with o.at(4.6, s*15):
            R = rect(-4.8, 4.8, -4.8, 4.8); o.prism(R, -.3, 48, MB); [o.mould(R, [(0, z), (.4, z+.15), (.4, z+.6), (0, z+.9)], MB) for z in (12, 26, 41, 47.4)]; o.windows(R, [(14, 2.6, 9.5, True), (28.5, 2.8, 11, True)], 8, MB, d=.3, bars=1); o.win((-4.8, 4.8), (-4.8, -4.8), 4.8, 0, 3.2, 7.4, True, MB, OAK, .9, .6)
            for x in (-4.6, 4.6):
                for y in (-4.6, 4.6): o.block(x-.9, x+.9, y-.9, y+.9, 0, 46, MB); pinnacle(x, y, 46, 15, .85)
            for k in range(4):
                with o.at(a=k*math.pi/2): o.poly([(-2.6, -4.9, 48), (2.6, -4.9, 48), (0, -4.9, 56)], MB)
            A = ngon(4.4, 8, math.pi/8); o.prism(A, 48, 58, MB); o.windows(A, [(49.5, 1.7, 7, True)], 3.2, MB, d=.2)
            for i in range(8): o.poly([(*A[i], 58), (*A[(i+1) % 8], 58), (0, 0, 99)], MB); [o.tube((A[i][0]*(1-q), A[i][1]*(1-q), 58+41*q), (A[i][0]*(1-q)*1.16+.01, A[i][1]*(1-q)*1.16, 59+41*q), .16, .05, MB, 3) for q in (.1, .25, .4, .55, .7)]; pinnacle(A[i][0]*1.05, A[i][1]*1.05, 56, 7, .3)
            o.cross(0, 0, 98.4, 2.6, MB, math.pi/2)
    o.finish('patrick')

def flatiron():
    """The Flatiron Building: limestone and terracotta in three zones, with a heavy cornice. Map axes."""
    o = K(); C = (-339, -825); LS = mat((.56, .50, .41), .82, FLOOD); TC = mat((.62, .57, .47), .82, CARVED); P = clean(outline('nyc', 264768896, C), .8); H = 86; o.prism(P, -.3, H-3, LS, DARK)
    for z in (4.6, 8.4, 16.4, 20.0, 66.8, 70.2): o.mould(P, [(0, z), (.45, z+.15), (.45, z+.55), (0, z+.75)], TC)
    for i in range(12): z = 8.9+i*.62; o.mould(P, [(0, z), (.09, z+.03), (.09, z+.5), (0, z+.53)], TC)
    o.mould(P, [(0, 79), (.4, 79.4), (.4, 80.4), (1.2, 81.4), (2.0, 82.6), (2.1, 83.8), (1.5, 84.4), (0, 84.5)], TC); o.mould(P, [(-.2, 84.4), (-.2, 86), (-.6, 86), (-.6, 84.4)], TC); BK = mat((.045, .05, .055), .15, GLASS)
    grid(o, P, 1.0, 1, 4, 3.6, 2.7, 3.2, panes=(SHOP, BK), lit=.3); grid(o, P, 5.8, 1, 3.6, 3.6, 1.6, 2.2); grid(o, P, 9.4, 2, 3.7, 3.6, 1.6, 2.3); grid(o, P, 21.0, 12, 3.75, 2.2, 1.15, 2.2, panes=(PANE, BK), lit=.3); grid(o, P, 71.4, 2, 3.7, 2.2, 1.3, 2.7)
    for a, b in sides(P):
        L = (b-a).length
        if L < 20: continue
        for f in (.2, .5, .8):       # shallow bays ripple down the long sides
            slab(o, a, b, L*f-2.6, L*f+2.6, 24, 65, .8, LS)
            for z in range(11): e = (b-a).normalized(); n = Vector((e.y, -e.x))*.8; [face(o, a+n, b+n, [(L*f+q-.6, 24.8+z*3.75), (L*f+q+.6, 24.8+z*3.75), (L*f+q+.6, 27+z*3.75), (L*f+q-.6, 27+z*3.75)], .04, GLOW if o.R.random() < .3 else PANE) for q in (-1.4, 1.4)]
    o.finish('flatiron')

def nypl():
    """The New York Public Library: white marble, three arches between paired columns, stairs and lions. Origin: middle of the front, which looks to -y (Fifth Avenue)."""
    o = K(); MB = mat((.68, .665, .625), .78, CARVED); RF = mat((.32, .35, .34), .6); w, d = 56, 79; Z = 3.4
    for x0, x1, y0, y1, h in ((-w, w, 4, 22, 21), (-w, -w+18, 22, d-22, 21), (w-18, w, 22, d-22, 21), (-w, w, d-22, d, 27), (-12, 12, 22, d-22, 27)): o.block(x0, x1, y0, y1, -.3, h, MB, RF); o.hip(x0+.5, x1-.5, y0+.5, y1-.5, h, h+4, RF)
    P = rect(-w, w, 4, d); o.mould(P, [(0, 19.4), (.4, 19.7), (1.0, 20.6), (1.0, 21.2), (0, 21.5)], MB); o.mould(P, [(0, 21), (0, 22.4), (-.6, 22.4)], MB); o.mould(P, [(0, 3.0), (.4, 3.1), (.4, 3.5), (0, 3.7)], MB)
    o.windows(P, [(5.0, 2.4, 5.6, True), (13.2, 1.7, 3.4, False)], 5.0, MB, skip=(0,), d=.25, bars=1); fr = ((-w, 4), (w, 4))
    for s in (-1, 1):
        for i in range(6): x = s*(21.5+i*5.2); o.win(*fr, w+x, 5.0, 2.5, 5.8, True, MB, None, .35, .25, 1); o.win(*fr, w+x, 13.2, 1.7, 3.4, False, MB, None, .25, .2, 1); o.column(x+s*2.6, 3.3, Z, 18.6, .55, MB, 10, False) if i < 5 else None
        o.block(min(s*48, s*w), max(s*48, s*w), 2.6, 5, -.3, 21, MB); pediment(o, min(s*48, s*w)-.3, max(s*48, s*w)+.3, 2.6, 10, 21.4, 2.8, MB, RF)
    o.block(-18.5, 18.5, 0, 6, -.3, Z, MB, STEP); [o.block(x0, x1, 0, 6, Z, 20.2, MB) for x0, x1 in ((-18.5, -13.6), (13.6, 18.5))]; o.block(-18.5, 18.5, 3.6, 8, Z, 21, MB)
    for x in (-8.6, 0, 8.6): o.win((-18.5, 3.6), (18.5, 3.6), 18.5+x, Z, 5.0, 11.6, True, MB, GLOW, .7, .5, 2)
    for x in (-12.6, -4.3, 4.3, 12.6): [o.column(x+q, .9, Z, 17.4, .72, MB, 16) for q in (-1.0, 1.0)]
    o.block(-19, 19, -.4, 6, 17.4, 20.0, MB); o.mould([(-19, 6), (-19, -.4), (19, -.4), (19, 6)], [(0, 19.2), (1.0, 19.8), (1.1, 20.4), (0, 20.5)], MB, False); o.block(-18, 18, .4, 8, 20, 26.4, MB); [figure_(o, x, 0, 20.5, 4.0, MB) for x in (-12.6, -5.2, -3.4, 3.4, 5.2, 12.6)]; o.mould([(-18, 8), (-18, .4), (18, .4), (18, 8)], [(0, 25.6), (.5, 26), (.6, 26.5), (0, 26.6)], MB, False); pediment(o, -12.5, 12.5, 6, 20, 27, 4.6, MB, RF)
    for i in range(14): y = -i*.75; z = Z*(1-i/14); o.block(-17, 17, y-.75, y+.1, -.3, z, STEP)
    for s in (-1, 1): x = s*19.5; o.block(x-1.6, x+1.6, -11, -6, -.3, 2.2, MB); o.rev([(.2, 2.2), (.95, 2.5), (1.0, 3.2), (.5, 3.9), (.1, 4.0)], MB, 10, (x, -8.2)); o.rev([(.2, 3.2), (.72, 3.6), (.75, 4.4), (.1, 5.0)], MB, 10, (x, -9.8))      # Patience and Fortitude
    o.finish('nypl')

def vessel():
    """The Vessel: a honeycomb of stairs widening from 15 m at the ground to 46 m at the top, clad in copper-coloured steel."""
    o = K(); CO = mat((.46, .215, .12), .28, METAL); TR = mat((.30, .29, .28), .7); GL = mat((.10, .13, .14), .08, GLASS); N = 10; R = lambda k: 8.6+14.2*(k/8)**1.05; Zk = lambda k: k*5.55+.4
    P = lambda k, a: Vector((R(k)*math.cos(a), R(k)*math.sin(a), Zk(k)))
    for k in range(9):
        for i in range(N):
            a = tau*(i+.5*(k % 2))/N; c = P(k, a); da = 3.4/R(k); q = [(r*math.cos(t), r*math.sin(t)) for r, t in ((R(k)-1.7, a-da), (R(k)+1.7, a-da), (R(k)+1.7, a+da), (R(k)-1.7, a+da))]; o.prism(q, Zk(k)-.75, Zk(k), CO, TR, True); u, v = Vector((*q[1], Zk(k))), Vector((*q[2], Zk(k))); o.poly([u, v, v+Vector((0, 0, 1.1)), u+Vector((0, 0, 1.1))], GL)
            if k < 8:
                for s in (-.5, .5):
                    b = tau*(i+.5*(k % 2)+s)/N; e = P(k+1, b); A, B = P(k, a+(b-a)*.22), P(k+1, a+(b-a)*.80); n = Vector((math.cos((a+b)/2), math.sin((a+b)/2), 0)); D = Vector((0, 0, -.9))
                    for f in ([A-n*1.4, A+n*1.4, B+n*1.4, B-n*1.4],): o.poly(f, TR); o.poly([p+D for p in f], CO)
                    for z in (-1, 1): p, q_ = A+n*1.4*z, B+n*1.4*z; o.poly([p+D, q_+D, q_+Vector((0, 0, .15)), p+Vector((0, 0, .15))], CO); o.poly([p+Vector((0, 0, .15)), q_+Vector((0, 0, .15)), q_+Vector((0, 0, 1.15)), p+Vector((0, 0, 1.15))], GL)
    o.finish('vessel')
NYC = [chrysler, grandcentral, patrick, flatiron, nypl, vessel]

# ---------------------------------------------------------------- Paris
def invalides():
    """The Dome of the Invalides: a square church, a drum with coupled columns, an attic with volutes and the lead-grey dome covered in gilded trophies. The front looks to -y."""
    o = K(); LS = mat((.66, .57, .42), .8, CARVED); LD = mat((.235, .26, .28), .5); w = 27; o.block(-w, w, -w, w, -.3, 27.4, LS, ZINC); P = rect(-w, w, -w, w)
    for z, d in ((13.4, .7), (26.4, 1.0)): o.mould(P, [(0, z-1.2), (d*.3, z-1), (d*.3, z-.4), (d, z), (d, z+.5), (0, z+.7)], LS)
    o.windows(P, [(4, 2.6, 6.4, True), (16.4, 2.4, 6.0, True)], 9, LS, d=.3, bars=2); o.hip(-w+1, w-1, -w+1, w-1, 27.8, 33, LD)
    for z0, z1, n, x1 in ((1.8, 12.2, 6, 9.6), (14.2, 25.4, 6, 8.0)):       # two orders of columns before the door
        o.block(-11, 11, -w-3.6, -w, z0-2.1 if z0 < 3 else z0-.4, z0, LS, STEP); [o.column(s*q, -w-2.4, z0, z1, .62, LS, 14) for s in (-1, 1) for q in (x1, x1-2.2, 3.6)]; o.block(-11, 11, -w-3.4, -w, z1, z1+1.8, LS)
    pediment(o, -9.6, 9.6, -w-3.4, -w+6, 27.4, 4.2, LS, LD); o.win((-w, -w), (w, -w), w, 1.8, 4.2, 8.6, True, LS, OAK, .5, .4); [o.column(s*q, -w-1.0, 1.8, 12.2, .55, LS, 10) for s in (-1, 1) for q in (17, 24)]
    o.rev([(16.8, 28), (16.8, 34.6), (17.3, 34.8), (17.3, 35.6), (14.2, 35.6), (14.2, 46.6), (15.6, 47), (16.6, 47.8), (16.6, 48.4), (13.6, 48.6), (13.6, 55.4), (14.6, 55.8), (14.9, 56.6), (13.9, 57)], LS, 48)
    for i in range(12):
        a = tau*(i+.5)/12
        with o.at(a=a):
            for s in (-1, 1): o.column(s*1.0+0, -15.7, 35.6, 46.6, .55, LS, 12)
            o.block(-1.8, 1.8, -16.9, -14, 46.6, 48.4, LS); q = [(-14.8+.1, 48.4), (-16.3, 48.4), (-16.2, 50), (-15.2, 52), (-14.4, 54.6), (-13.5, 55.2), (-13.5, 48.4)]
            for x in (-.45, .45): o.poly([(x, y, z) for y, z in (q if x < 0 else q[::-1])], LS)
            for (y0, z0), (y1, z1) in zip(q, q[1:]): o.poly([(-.45, y0, z0), (.45, y0, z0), (.45, y1, z1), (-.45, y1, z1)], LS)
        with o.at(a=tau*i/12): o.win((-3, -14.22), (3, -14.22), 3, 37.4, 2.2, 6.6, True, LS, PANE, .3, .2, 1); o.win((-3, -13.62), (3, -13.62), 3, 50, 1.9, 3.8, True, LS, PANE, .3, .15, 1)
    R = lambda z: 14.0*math.sqrt(max(0, 1-((z-57)/17.6)**2))**.92; Z = [57+16.2*math.sin(math.pi/2*i/12) for i in range(13)]; o.rev([(R(z), z) for z in Z], LD, 48)
    for i in range(12):
        a = tau*i/12
        for z0, z1 in zip(Z, Z[1:]):      # gilded ribs
            q = [(a-.045, z0), (a+.045, z0), (a+.045, z1), (a-.045, z1)]; o.poly([((R(z)+.32)*math.cos(t), (R(z)+.32)*math.sin(t), z) for t, z in q], GOLD, True)
            for t in (-.045, .045): e = [((R(z)+k)*math.cos(a+t), (R(z)+k)*math.sin(a+t), z) for z, k in ((z0, 0), (z1, 0), (z1, .32), (z0, .32))]; o.poly(e if t < 0 else e[::-1], GOLD)
        b = a+tau/24
        for z, h, w_ in ((58.4, 5.6, .125), (65.2, 3.6, .11), (70.0, 1.9, .10)):       # trophies between the ribs
            for k in range(5): t = (k-2)/2; zz = z+h*(1-abs(t))*.95+.3; o.poly([((R(q)+.2)*math.cos(b+u), (R(q)+.2)*math.sin(b+u), q) for u, q in ((t*w_*.8-.022, z), (t*w_*.8+.022, z), (t*w_*.55+.012, zz), (t*w_*.55-.012, zz))], GOLD)
            o.poly([((R(q)+.24)*math.cos(b+u), (R(q)+.24)*math.sin(b+u), q) for u, q in ((-w_, z+h*.30), (w_, z+h*.30), (w_*.8, z+h*.42), (-w_*.8, z+h*.42))], GOLD)
    o.rev([(5.2, 72.6), (5.3, 73.6), (4.6, 73.8), (3.1, 74.4), (3.1, 75.2)], GOLD, 24); o.rev([(2.0, 75), (2.0, 83)], DARK, 12); [o.column(2.9*math.cos(tau*(i+.5)/8), 2.9*math.sin(tau*(i+.5)/8), 75.2, 82.4, .36, GOLD, 8, False) for i in range(8)]
    o.rev([(3.6, 82.4), (3.7, 83.4), (2.9, 83.7), (2.5, 85.6), (1.6, 87.2), (1.3, 88.6), (.9, 93), (.35, 100.5), (.5, 101), (.1, 101.6)], GOLD, 16); o.cross(0, 0, 101.4, 4.6, GOLD)
    for x in (-19.5, 19.5):
        for y in (-19.5, 19.5): o.rev([(4.4, 28), (4.4, 30.4), (3.6, 32.6), (1.2, 34.2), (.2, 34.8)], LD, 16, (x, y))
    o.finish('invalides')

def grandpalais():
    """The Grand Palais: a stone colonnade 200 m long and, above it, the glass and steel vaults that meet under a low dome. Origin: middle of the front, which looks to -y."""
    o = K(); LS = mat((.68, .59, .44), .8, CARVED); GL = mat((.20, .25, .25), .10, GLASS); GR = mat((.27, .37, .29), .5); X = 102; o.block(-X, X, 0, 100, -.3, 19, LS, ZINC); o.block(-51, 51, 100, 148, -.3, 19, LS, ZINC); P = rect(-X, X, 0, 100)
    o.mould(P, [(0, 16.6), (.5, 17), (1.3, 17.9), (1.4, 18.8), (0, 19)], LS); o.mould(P, [(0, 18.8), (0, 20.6), (-.8, 20.6), (-.8, 19)], LS); o.block(-X-1, -13, -4.6, 0, -.3, 3.0, LS, STEP); o.block(13, X+1, -4.6, 0, -.3, 3.0, LS, STEP); fr = ((-X, 0), (X, 0))
    for s in (-1, 1):
        for i in range(17): x = s*(25+i*4.7); o.column(x, -3.0, 3.0, 14.6, .62, LS, 12, False); o.win(*fr, X+x+s*2.35, 3.6, 2.4, 8.6, True, LS, None, .25, .2, 1) if i < 16 else None
        o.block(min(s*22, s*X), max(s*22, s*X), -4.2, 0, 14.6, 17.4, LS); [figure_(o, s*(27+i*9.4), -3, 20.4, 3.4, LS) for i in range(9)]
        o.block(min(s*13, s*22), max(s*13, s*22), -6.5, 4, -.3, 25.5, LS); o.block(min(s*12.6, s*22.4), max(s*12.6, s*22.4), -7, 4, 21.4, 22.6, LS); o.win((min(s*13, s*22), -6.5), (max(s*13, s*22), -6.5), 4.5, 9, 3, 7, False, LS, PANE, .4, .3); o.block(s*17.5-2.4, s*17.5+2.4, -5, 1, 25.5, 28.4, LS)
        for dx, y, h in ((0, -2, 8), (-2.2, -3, 4.6), (2.2, -3, 4.6), (0, -4.4, 4.0)): figure_(o, s*17.5+dx, y, 28.4 if dx == 0 and y > -4 else 25.5, h, BRONZE if dx == 0 and y > -4 else LS)
    for i in range(12): o.block(-13, 13, -6-i*.55, -5.4-i*.55, -.3, 3.0-i*.25, STEP)
    o.block(-13, 13, -5.5, 0, -.3, 3.0, STEP); [o.column(x+q, -3.4, 3.0, 16.4, .82, LS, 16) for x in (-10.6, -3.6, 3.6, 10.6) for q in (-.95, .95)]; o.block(-13, 13, -4.8, 0, 16.4, 21.4, LS); [o.win(*fr, X+x, 3, 4.2, 11, True, LS, GLOW, .5, .4, 3) for x in (-7.1, 0, 7.1)]
    def vault(L0, L1, along, w, z, h, c=0):       # glazed barrel with steel ribs
        A = [(w*math.cos(t), z+h*math.sin(t)**.86) for t in (math.pi*i/14 for i in range(15))]; n = max(1, round((L1-L0)/5.5)); f = (lambda u, v, q: (u, c+v, q)) if along else (lambda u, v, q: (c-v, u, q))
        for (v0, z0), (v1, z1) in zip(A, A[1:]): o.poly([f(L0, v0, z0), f(L1, v0, z0), f(L1, v1, z1), f(L0, v1, z1)][::-1], GL, True)
        for i in range(n+1):
            u = L0+(L1-L0)*i/n
            for (v0, z0), (v1, z1) in zip(A, A[1:]): o.tube(f(u, v0, z0), f(u, v1, z1), .26 if i % 3 == 0 else .12, .26 if i % 3 == 0 else .12, GR, 4, False)
        for i in range(1, 14): v, q = A[i]; o.tube(f(L0, v, q), f(L1, v, q), .1 if i != 7 else .5, .1 if i != 7 else .5, GR, 4, False)
        for u in (L0, L1):
            o.poly([f(u, v, q) for v, q in A], GL)
            for i in range(1, 14): v, q = A[i]; o.tube(f(u, v, z), f(u, v, q), .11, .11, GR, 4, False)
            for (v0, z0), (v1, z1) in zip(A, A[1:]): o.tube(f(u, v0, z0), f(u, v1, z1), .75, .75, GR, 6, False)
    vault(-95, 95, True, 21, 19, 16, 50); vault(-1.5, 98, False, 20, 19, 17, 0); vault(100, 146, False, 17, 19, 12, 0)
    D = [(27*math.cos(t), 27+13*math.sin(t)) for t in (math.pi/2*i/8*.86 for i in range(9))]
    with o.at(0, 50):
        o.rev([(27, 19), (27, 27)], GL, 40); o.rev(D, GL, 40); r1, z1 = D[-1]; o.rev([(r1+.9, z1-.2), (r1+1, z1+1.2), (r1-.4, z1+1.5), (3, z1+3.4), (2.4, z1+5.2), (1.3, z1+6), (1.5, z1+7.5), (.2, z1+10)], GR, 24); o.tube((0, 0, z1+9), (0, 0, z1+16), .12, .06, WHITE, 5); o.poly([(0, 0, z1+13.2), (3.4, .2, z1+13.1), (3.4, .2, z1+15.4), (0, 0, z1+15.6)], mat((.55, .12, .12), .8))
        for i in range(20):
            a = tau*i/20; k = .42 if i % 5 == 2 else .16; pt = lambda r, z: (r*math.cos(a), r*math.sin(a), z); o.tube(pt(27, 19), pt(27, 27), k, k, GR, 4, False); [o.tube(pt(*p), pt(*q), k, k, GR, 4, False) for p, q in zip(D, D[1:])]
        for r, z in [(27, 27)]+D[2:-1:2]: [o.tube((r*math.cos(tau*i/40), r*math.sin(tau*i/40), z), (r*math.cos(tau*(i+1)/40), r*math.sin(tau*(i+1)/40), z), .14 if r < 27 else .5, .14 if r < 27 else .5, GR, 4, False) for i in range(40)]
    o.windows([(X, 0), (X, 100), (51, 100), (51, 148), (-51, 148), (-51, 100), (-X, 100), (-X, 0)], [(3.4, 2.4, 8.4, True)], 6, LS, skip=(7,), d=.25, bars=1)
    o.finish('grandpalais')

def chaillot():
    """The Palais de Chaillot: two curved wings of pale stone with tall narrow bays, ending in square pavilions on either side of the terrace. Map axes."""
    o = K(); C = (-430, 400); LS = mat((.70, .62, .48), .82, FLOOD); BZ = mat((.10, .10, .09), .5)
    for part in (0, 1):
        P = straight(clean(outline('paris', 6826569, C, part), 1.0), .05); o.prism(P, -.3, 21, LS, ZINC); o.mould(P, [(0, 19.4), (.25, 19.6), (.5, 20.4), (.5, 21), (0, 21.2)], LS); o.mould(P, [(0, 3.6), (.2, 3.7), (.2, 4.2), (0, 4.3)], LS)
        for a, b in sides(P):
            L = (b-a).length
            if L < 4: continue
            n = max(1, round(L/4.4))
            for j in range(n):
                u = L*(j+.5)/n; face(o, a, b, [(u-1.05, 4.8), (u+1.05, 4.8), (u+1.05, 18.4), (u-1.05, 18.4)], .05, BZ)
                for k in range(3): z = 5.1+k*4.45; face(o, a, b, [(u-.9, z), (u+.9, z), (u+.9, z+3.7), (u-.9, z+3.7)], .09, GLOW if o.R.random() < .3 else PANE)
                slab(o, a, b, u-L/n/2-.55, u-L/n/2+.55, 4.2, 19.4, .45, LS)
    d = Vector((-32, 25)).normalized()
    for c, s in (((-440, 482), 1), ((-503, 408), -1)):
        with o.at(c[0]-C[0], c[1]-C[1], 0, math.atan2(82, 70)+.02):
            q = 15.5; Q = rect(-q, q, -q, q); o.prism(Q, -.3, 30, LS, ZINC); o.mould(Q, [(0, 27.6), (.3, 27.9), (.7, 28.9), (.7, 30), (0, 30.3)], LS); o.mould(Q, [(-.1, 30), (-.1, 31.4), (-1, 31.4), (-1, 30)], LS); o.mould(Q, [(0, 3.6), (.2, 3.7), (.2, 4.2), (0, 4.3)], LS)
            for a, b in sides(Q):
                for j in range(5):
                    u = 31*(j+.5)/5; o.win(a, b, u, 5, 2.3, 16.5, False, LS, None, .25, .3, 1); o.win(a, b, u, 23.4, 2.0, 2.4, False, LS, None, .15, .2)
            [figure_(o, x, y, 0, 6, GOLD) for x in (-17.5, 17.5) for y in (-12, 12)]
    o.finish('chaillot')

def alexandre():
    """Pont Alexandre III: four pylons with gilded winged horses, the steel arch, garlands and rows of candelabra. The bridge runs along y, 40 m wide."""
    o = K(); LS = mat((.68, .60, .46), .8, CARVED); IRN = mat((.52, .50, .43), .5, FLOOD); VOID = mat((.012, .016, .018), .5); H = 54
    for s in (-1, 1):
        x = s*20.4; A = [(H*math.cos(t), -2.35+1.75*math.sin(t)) for t in (math.pi*i/24 for i in range(25))]; o.poly([(x+s*.05, y, z) for y, z in A], VOID)
        for (y0, z0), (y1, z1) in zip(A, A[1:]): o.tube((x+s*.1, y0, z0), (x+s*.1, y1, z1), .26, .26, IRN, 5, False)
        o.block(min(x, x+s*.5), max(x, x+s*.5), -H-4, H+4, -.45, .25, IRN); o.block(min(x, x+s*.35), max(x, x+s*.35), -H-4, H+4, 1.0, 1.2, LS)
        for i in range(145): o.tube((x+s*.18, -H-4+i*.8, .25), (x+s*.18, -H-4+i*.8, 1.0), .11, .11, LS, 4, False)
        for i in range(-7, 8): y = i*7.2; o.rev([(.5, .2), (.42, 1.4), (.2, 1.7), (.12, 2.4), (.09, 4.6), (.2, 4.8), (.05, 5.2)], BRONZE, 8, (x-s*.6, y)); [o.rev([(.02, 4.5+k), (.21, 4.7+k), (.21, 4.95+k), (.02, 5.15+k)], LAMP, 8, (x-s*.6+.62*math.cos(a), y+.62*math.sin(a))) for a, k in ((0, 0), (2.1, 0), (4.2, 0))]; o.rev([(.02, 5.2), (.24, 5.45), (.24, 5.75), (.02, 6.0)], LAMP, 8, (x-s*.6, y))
        o.rev([(.2, -1.6), (1.7, -.9), (1.9, .4), (1.1, 1.8), (.1, 2.2)], GOLD, 10, (x+s*.2, 0))      # nymphs with the arms of Paris and St Petersburg
        for t in (-1, 1):
            with o.at(s*25, t*65.5):
                o.block(-3.4, 3.4, -3.4, 3.4, -2.4, 2.6, LS); o.block(-2.6, 2.6, -2.6, 2.6, 2.6, 13, LS); [o.column(p*2.7, q*2.7, 2.6, 12.6, .52, LS, 12) for p in (-1, 1) for q in (-1, 1)]; o.block(-3.4, 3.4, -3.4, 3.4, 12.6, 14.4, LS); o.mould(rect(-3.4, 3.4, -3.4, 3.4), [(0, 13.6), (.4, 14), (.4, 14.5), (0, 14.7)], LS); o.block(-2.2, 2.2, -2.2, 2.2, 14.4, 15.8, LS)
                figure_(o, .9, 0, 0+15.8, 3.8, GOLD); o.rev([(.1, 16.9), (.75, 17.2), (.8, 18.2), (.3, 18.9)], GOLD, 8, (-.5, 0)); o.tube((-.9, 0, 18.2), (-1.9, 0, 20.3), .42, .26, GOLD, 6); o.tube((-1.9, 0, 20.3), (-2.7, 0, 19.9), .28, .16, GOLD, 6)
                for q in (-1, 1): o.poly([(-.2, q*.3, 18.4), (.9, q*2.3, 21), (1.5, q*1.7, 19.2), (.6, q*.3, 17.8)], GOLD); o.tube((-1.0, q*.3, 17.4), (-1.8, q*.4, 16.4), .16, .1, GOLD, 5); o.tube((.3, q*.4, 17.4), (.5, q*.45, 15.8), .2, .12, GOLD, 5)
                figure_(o, 0, -4.4*t, 0, 4.4, LS)
    o.finish('alexandre')
PARIS = [invalides, grandpalais, chaillot, alexandre]

# ---------------------------------------------------------------- Tokyo
TILES = mat((.20, .215, .225), .48); REDW = mat((.33, .062, .040), .6, FLOOD); PLAST = mat((.74, .72, .67), .8, FLOOD); DWOOD = mat((.13, .055, .04), .65)
def eaves(o, a, b, z, h, ra, up=1.0, gable=None, m=TILES, under=REDW, inner=(0, 0), N=8, n=10):
    """Curved tiled roof: half sizes a, b at the eaves, `ra` half length of the ridge. `gable` is the share of the slope where the ends turn upright (irimoya)."""
    prof = lambda s: h*(.62*s+.38*s*s)
    def plan(s):
        y = b+(inner[1]-b)*s; x = a+(ra-a)*s if gable is None else a+(ra-a)*min(1, s/gable); return x, y
    rows = []
    for i in range(N+1):
        s = i/N; x, y = plan(s); z0 = z+prof(s); R = []
        for (px, py), (qx, qy) in (((-x, -y), (x, -y)), ((x, -y), (x, y)), ((x, y), (-x, y)), ((-x, y), (-x, -y))):
            for j in range(n): t = j/n; e = abs(2*t-1)**3*up*(1-s)**2; R.append((px+(qx-px)*t, py+(qy-py)*t, z0+e))
        rows.append(R)
    M = 4*n
    for i in range(N):
        for j in range(M):
            k = (j+1) % M; q = [rows[i][j], rows[i][k], rows[i+1][k], rows[i+1][j]]
            if gable is not None and i/N >= gable-1e-6 and (j//n) % 2 == 1: continue
            if math.dist(q[2], q[3]) < 1e-3: q = q[:3]
            o.poly(q, m, True)
    if gable is not None:       # upright triangle under the ridge ends, set back below the barge boards
        for s in (-1, 1):
            pts = [(s*(ra-.5), -plan(i/N)[1], z+prof(i/N)) for i in range(int(gable*N), N+1)]; pts += [(p[0], -p[1], p[2]) for p in pts[-2::-1]]; o.poly(pts, under); [o.tube((s*ra, p[1], p[2]), (s*ra, q[1], q[2]), .28, .28, DWOOD, 4, False) for p, q in zip(pts, pts[1:])]
    E = rows[0]; I = [(p[0]*.80, p[1]*.80, z-.3) for p in E]
    for j in range(M): k = (j+1) % M; lo = lambda p, d=.42: (p[0], p[1], p[2]-d); o.poly([lo(E[j]), lo(E[k]), E[k], E[j]], DWOOD); o.poly([I[j], I[k], lo(E[k]), lo(E[j])], under); 
    for j in range(0, M): p, q = E[j], I[j]; o.tube((p[0], p[1], p[2]-.5), (q[0], q[1], q[2]-.12), .10, .10, DWOOD, 3, False)
    for j in range(0, M, 1):       # rows of round tiles
        for i in range(N):
            if gable is not None and i/N >= gable-1e-6 and (j//n) % 2 == 1: continue
            p, q = rows[i][j], rows[i+1][j]
            if math.dist(p, q) > .05: o.tube(p, q, .16 if j % n else .34, .16 if j % n else .34, m, 4, False)
    top = z+h
    if ra > .5: o.block(-ra-.2, ra+.2, -.5, .5, top-.3, top+1.0, m); [o.poly([(s*ra, -.35, top+.8), (s*(ra+.5), 0, top+2.6), (s*(ra-.9), 0, top+1.6), (s*ra, .35, top+.8)], m) for s in (-1, 1)]
def sangedatsumon():
    """The gate of Zojo-ji, 1622: vermilion, two storeys, five bays wide. The front looks to -y."""
    o = K(); a, b = 9.6, 4.4; W = lambda x0, x1, y0, y1, z0, z1, m=REDW: o.block(x0, x1, y0, y1, z0, z1, m); W(-14, 14, -7.6, 7.6, -.3, .6, STEP)
    for x in (-9.6, -5.8, -2.0, 2.0, 5.8, 9.6):
        for y in (-b, 0, b): o.tube((x, y, .6), (x, y, 7.4), .42, .40, REDW, 10); o.block(x-.62, x+.62, y-.62, y+.62, .6, .95, STEP)
    for y in (-b, 0, b):
        for z in (5.4, 6.6): W(-a-.8, a+.8, y-.22, y+.22, z, z+.5)
    for x0, x1 in ((-9.6, -5.8), (5.8, 9.6)): W(x0, x1, -.2, .2, .6, 6.8); W(x0, x1, -b+.1, -b+.2, .6, 2.2)
    W(-a, a, -b, b, 6.9, 7.3)
    for k in range(3): W(-a-.4-k*.55, a+.4+k*.55, -b-.4-k*.55, b+.4+k*.55, 7.2+k*.36, 7.42+k*.36)
    eaves(o, 13.4, 8.4, 8.2, 2.6, 9.4, .8, inner=(0, 4.3), N=3); W(-a+.4, a-.4, -b+.4, b-.4, 10.6, 14.6); W(-a-1.2, a+1.2, -b-1.2, b+1.2, 10.7, 10.95)
    for i in range(22): x = -10.6+i*21.2/21; [o.tube((x, y, 10.9), (x, y, 11.9), .06, .06, REDW, 4) for y in (-b-1.1, b+1.1)]
    for y in (-b-1.1, b+1.1): W(-a-1.2, a+1.2, y-.07, y+.07, 11.8, 11.95); W(-a-1.2, a+1.2, y-.05, y+.05, 11.3, 11.4)
    for x in (-9, -5.4, -1.8, 1.8, 5.4, 9): [o.tube((x, y, 10.9), (x, y, 14.6), .30, .30, REDW, 8) for y in (-b+.3, b-.3)]
    for x in (-7.2, 7.2, -3.6, 3.6, 0): [W(x-1.2, x+1.2, y-.05, y+.05, 11.6, 13.6, PLAST if abs(x) > 5 else DWOOD) for y in (-b+.36, b-.36)]
    for k in range(3): W(-a-.2-k*.6, a+.2+k*.6, -b-.2-k*.6, b+.2+k*.6, 14.3+k*.36, 14.52+k*.36)
    eaves(o, 14.2, 9.2, 15.4, 5.4, 9.0, 1.1, gable=.5)
    for s in (-1, 1):
        with o.at(s*18.6, 0): W(-3.8, 3.8, -.6, .6, 0, 3.6); eaves(o, 4.8, 1.9, 3.7, 1.4, 4.2, .15, gable=.25, N=4, n=4)
    o.finish('sangedatsumon')
def zojoji():
    """The great hall of Zojo-ji: white walls between dark red timbers, a skirting roof below and the great hipped gable above. The front looks to -y."""
    o = K(); a, b = 22, 19.5; W = lambda x0, x1, y0, y1, z0, z1, m=REDW: o.block(x0, x1, y0, y1, z0, z1, m); W(-26, 26, -23, 23, -.3, 3.0, STEP); W(-a, a, -b, b, 3, 11.6, PLAST)
    for i in range(16): W(-8, 8, -23-i*.55-.55, -23-i*.55, -.3, 3-i*.19, STEP)
    P = [(x, y) for x, y in [(-a+i*a*2/9, s*b) for i in range(10) for s in (-1, 1)]+[(s*a, -b+i*b*2/8) for i in range(1, 8) for s in (-1, 1)]]; [o.tube((x, y, 3), (x, y, 11.6), .48, .46, REDW, 10) for x, y in P]
    for z in (4.0, 7.8, 10.6): o.mould(rect(-a, a, -b, b), [(0, z), (.3, z), (.3, z+.5), (0, z+.5)], REDW)
    for x, y in [(-a+(i+.5)*a*2/9, s) for i in range(9) for s in (-1, 1)]:
        q = GLOW if y < 0 and abs(x) < 12 else DWOOD; W(x-1.6, x+1.6, y*b-.12 if y < 0 else b, -b if y < 0 else b+.12, 4.5, 7.8, q); [W(x+k*.8-.05, x+k*.8+.05, y*b-.2 if y < 0 else b, -b if y < 0 else b+.2, 4.5, 7.8, DWOOD) for k in (-2, -1, 0, 1, 2)]
    for i in range(60): x = -25.6+i*51.2/59; o.tube((x, -22.8, 3), (x, -22.8, 4.1), .06, .06, REDW, 4) if abs(x) > 8 else None
    [W(min(s*8, s*25.8), max(s*8, s*25.8), -22.9, -22.7, 4.0, 4.2) for s in (-1, 1)]
    for k in range(3): W(-a-.3-k*.8, a+.3+k*.8, -b-.3-k*.8, b+.3+k*.8, 11.1+k*.45, 11.4+k*.45)
    eaves(o, 28.5, 26, 12.4, 5.4, 18, 1.5, inner=(0, 15.2), N=5, n=16); W(-17.6, 17.6, -14.8, 14.8, 17, 20.8, PLAST); [o.tube((x, y, 17), (x, y, 20.8), .4, .4, REDW, 8) for x in (-17.6, -10.6, -3.5, 3.5, 10.6, 17.6) for y in (-14.9, 14.9)]
    for k in range(3): W(-17.9-k*.9, 17.9+k*.9, -15.1-k*.9, 15.1+k*.9, 19.8+k*.45, 20.1+k*.45)
    eaves(o, 25.5, 22, 21.2, 13.4, 16.0, 1.9, gable=.45, N=9, n=16)
    W(-7, 7, -27, -19, 10.6, 11.2); [o.tube((x, -26.4, 0 if False else -.2), (x, -26.4, 10.8), .45, .42, REDW, 10) for x in (-6.4, -2.4, 2.4, 6.4)]
    with o.at(0, -23.5): eaves(o, 9, 5.4, 11.3, 3.4, 6, .7, gable=.5, N=5)
    o.finish('zojoji')
def shoro():
    """The bell tower of Zojo-ji: fifteen tonnes of bronze from 1673 under a hipped and gabled roof on four leaning posts."""
    o = K(); OLD = mat((.17, .10, .06), .8); BELL = mat((.10, .15, .12), .45); o.prism(rect(-4.6, 4.6, -4.6, 4.6), -.2, 1.5, STEP); [o.block(-1.3, 1.3, -4.6-.4*(4-i), -4.5, -.2, .3*(i+1), STEP) for i in range(4)]
    for x in (-1, 1):
        for y in (-1, 1): o.tube((x*3.1, y*3.1, 1.5), (x*2.65, y*2.65, 6.3), .30, .27, OLD, 12); o.block(x*3.1-.45, x*3.1+.45, y*3.1-.45, y*3.1+.45, 1.5, 1.72, STEP)
    for z, w in ((3.0, .13), (5.6, .2)):
        for s in (-1, 1): o.block(-3.4, 3.4, s*2.85-w, s*2.85+w, z, z+.34, OLD); o.block(s*2.85-w, s*2.85+w, -3.4, 3.4, z, z+.34, OLD)
    for k in range(3): r = 3.0+k*.45; o.block(-r, r, -r, r, 6.2+k*.27, 6.36+k*.27, OLD)
    eaves(o, 5.7, 5.1, 7.0, 3.3, 3.0, .7, gable=.5, under=OLD); o.block(-.2, .2, -3, 3, 5.9, 6.25, OLD)
    o.rev([(.86, 2.45), (.90, 2.55), (.84, 2.9), (.80, 3.9), (.74, 4.7), (.52, 5.15), (.0, 5.3)], BELL, 24); o.rev([(.70, 2.45), (.66, 4.6), (0, 4.9)], mat((.02, .02, .02), .9), 16); o.tube((0, 0, 5.2), (0, 0, 5.95), .10, .10, BELL, 8); o.tube((1.25, 0, 3.15), (3.6, 0, 3.15), .13, .13, OLD, 8)
    o.finish('shoro')
TOKYO = [sangedatsumon, zojoji, shoro]

# ---------------------------------------------------------------- Dubai
def opera():
    """Dubai Opera: a glass hull that leans outwards and is taller at the stern, under one great curved roof. Map axes."""
    o = K(); C = (-245, -170); SK = mat((.30, .305, .31), .45); GL = mat((.055, .070, .078), .06, GLASS); FR = mat((.12, .125, .13), .45); WARM = mat((.21, .095, .030), .4, SIGN); P = clean(outline('dubai', 475848632, C), 1.5); n = len(P)
    x0, x1 = min(p[0] for p in P), max(p[0] for p in P); top = lambda p: 17+24*((x1-p[0])/(x1-x0))**1.35; s0 = lambda p: (p[0]*.84-2, p[1]*.80); lp = lambda p, t: tuple(a+(b-a)*t for a, b in zip((*s0(p), 0), (*p, top(p)))); F = 7
    for i in range(n):
        a, b = P[i], P[(i+1) % n]
        for k in range(F):
            t0, t1 = k/F, (k+1)/F; q = [lp(a, t0), lp(b, t0), lp(b, t1), lp(a, t1)]; o.poly(q, WARM if o.R.random() < (.62 if k < 3 else .3) else GL); o.tube(lp(a, t0), lp(b, t0), .16, .16, FR, 4, False)
        o.tube(lp(a, 0), lp(a, 1), .26, .26, FR, 4, False); m = [((u+v)/2) for u, v in zip(a, b)]; o.tube(lp(m, 0), lp(m, 1), .12, .12, FR, 4, False)
    R = [(p[0]*1.07, p[1]*1.12, top(p)+1.0) for p in P]; T = [(p[0]*1.03, p[1]*1.05, top(p)+3.6) for p in P]; U = [lp(p, 1) for p in P]
    for A, B in ((U, R), (R, T)): [o.poly([A[i], A[(i+1) % n], B[(i+1) % n], B[i]], SK, True) for i in range(n)]
    prev = T
    for f in (.8, .55, .3, .08):
        ring = [(p[0]*f, p[1]*f, 17+24*((x1-p[0]*f)/(x1-x0))**1.35+3.6+4.2*(1-f*f)) for p in P]; [o.poly([prev[i], prev[(i+1) % n], ring[(i+1) % n], ring[i]], SK, True) for i in range(n)]; prev = ring
    o.poly(prev, SK); o.block(-52, -20, -14, 14, 30, 45.5, SK); o.finish('opera')
def address():
    """The Address Downtown: balconies in white bands around a slim oval tower, stepping in towards a crown shaped like a sail. Map axes."""
    o = K(); C = (454, -352); WH = mat((.70, .69, .66), .55, FLOOD); GL = mat((.10, .145, .17), .08, GLASS); P = straight(clean(outline('dubai', 532836513, C), 3), .02); lit = mat((.75, .62, .42), .5, SIGN); z = 0; c = Vector((sum(p[0] for p in P), sum(p[1] for p in P)))/len(P)
    ax = max((Vector(q)-Vector(p) for p in P for q in P), key=lambda v: v.length).normalized(); u = lambda p: (Vector(p)-c).dot(ax); sd = Vector((-ax.y, ax.x))
    for z0, z1, d in ((0, 214, 0), (214, 246, 3.5), (246, 266, 7.0)):
        Q = inset(P, d); o.prism(Q, z0-.3, z1, GL, WH); n = int((z1-z0)/3.6)
        for i in range(n): h = z0+(i+1)*3.6; o.mould(Q, [(0, h-.35), (.95, h-.35), (.95, h+.75), (0, h+.75)], WH)
        for a, b in sides(Q):
            L = (b-a).length; k = max(1, round(L/6)); [slab(o, a, b, L*j/k-.35, L*j/k+.35, z0, z1, 1.0, WH) for j in range(k)]
            for i in range(n):
                if o.R.random() < .35: h = z0+i*3.6+.8; f = o.R.random()*max(0, L-3); face(o, a, b, [(f, h), (f+3, h), (f+3, h+2.2), (f, h+2.2)], .06, GLOW)
        o.mould(Q, [(0, z1-1), (1.6, z1-.6), (1.6, z1+1), (0, z1+1.2)], WH)
    r = 25; A = [(-r+6+(2*r-10)*math.sin(math.pi/2*i/16), 262+36*math.cos(math.pi/2*i/16)) for i in range(17)]        # the sail: a quarter ellipse
    pt = lambda q, z, t: (c.x+ax.x*q+sd.x*t, c.y+ax.y*q+sd.y*t, z)
    for t in (-5.5, 5.5): o.poly([pt(q, z, t) for q, z in A]+[pt(-r+6, 262, t)], WH); o.poly([pt(q*.62-3, 264+(z-262)*.6, t*1.03) for q, z in A]+[pt((-r+6)*.62-3, 264, t*1.03)], lit)
    for (q0, a0), (q1, a1) in zip(A, A[1:]): o.poly([pt(q0, a0, -6.4), pt(q1, a1, -6.4), pt(q1, a1, 6.4), pt(q0, a0, 6.4)], WH, True); [o.tube(pt(q0, a0, t), pt(q1, a1, t), .7, .7, WH, 5, False) for t in (-6.2, 6.2)]
    o.poly([pt(-r+6, 262, -5.5), pt(-r+6, 298, -5.5), pt(-r+6, 298, 5.5), pt(-r+6, 262, 5.5)], WH)
    for t in (-1.6, 1.6): o.tube(pt(-r+7.5, 290, t), pt(-r+7.5, 318, t), .75, .2, WH, 8)
    o.finish('address')
DUBAI = [opera, address]
