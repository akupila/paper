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
def liberty():
    """The Statue of Liberty (scripts/liberty.py) with her crown and torch, on Richard Morris Hunt's pedestal inside the star of Fort Wood. Three models: the figure, a simple one for the distance, and the island. The front looks to -y."""
    d = np.load(os.path.join(ROOT, 'data', 'raw', 'liberty.npz')); CU = mat((.225, .385, .315), .62, CARVED); CD = mat((.17, .30, .245), .6, CARVED); GO = mat((1.0, .62, .20), .3, SIGN); PN = mat((.55, .34, .13), .4, SIGN)
    def trimmings(o, far):
        h = Vector(d['head']); r = lambda a: Vector((math.sin(a), -math.cos(a)*.42, math.cos(a)*.91)); c = h+Vector((0, .30, .10)); n = Vector((0, -.91, -.42)); N = 10 if far else 40; A = [math.radians(-97+194*i/N) for i in range(N+1)]
        for a, b in zip(A, A[1:]):       # the diadem, with its windows
            for u, w, z0, z1, m in ((1.95, 2.62, -1.1, .42, CU), (2.56, 2.76, .22, .48, CU), (2.56, 2.76, -.58, -.40, CU)):
                q = [c+r(a)*u+n*z0, c+r(b)*u+n*z0, c+r(b)*u+n*z1, c+r(a)*u+n*z1]; t = [c+r(a)*w+n*z0, c+r(b)*w+n*z0, c+r(b)*w+n*z1, c+r(a)*w+n*z1]
                for f in ((q[3], q[2], t[2], t[3]), (t[0], t[1], q[1], q[0]), (t[3], t[2], t[1], t[0])): o.poly(f, m)
        if not far:
            for i in range(25): a = math.radians(-78+156*i/24); e = r(a); s_ = Vector((math.cos(a), math.sin(a)*.42, -math.sin(a)*.91))*.085; p = c+e*2.635; o.poly([p-s_+n*-.28, p+s_+n*-.28, p+s_+n*.10, p-s_+n*.10], PN)
        for i in range(7):       # one ray for each sea and continent
            a = math.radians(-78+26*i); e = r(a); s_ = e.cross(n).normalized(); L = 2.9 if i % 6 else 2.6; b = c+e*2.45; tip = c+e*(2.6+L); q = [b+s_*.30, b+n*.24, b-s_*.30, b-n*.24]
            for j in range(4): o.poly([q[j], q[(j+1) % 4], tip], CU)
        g = Vector(d['grip']); ax = Vector((.03, -.07, 1)).normalized(); M = o.M; n_ = 8 if far else 20
        o.M = M @ Matrix.Translation(g) @ Vector((0, 0, 1)).rotation_difference(ax).to_matrix().to_4x4()
        o.rev([(.02, -1.3), (.42, -1.28), (.42, -1.1), (.52, 0), (.60, 1.1), (.50, 1.35), (.72, 1.7), (.62, 2.0), (.95, 2.5), (1.55, 2.95), (1.72, 3.05), (1.72, 3.22), (.8, 3.22)], CU, n_)
        if not far:
            for i in range(24): a = tau*i/24; o.tube((1.62*math.cos(a), 1.62*math.sin(a), 3.2), (1.62*math.cos(a), 1.62*math.sin(a), 4.05), .035, .035, CD, 4, False)
        o.rev([(1.58, 4.0), (1.68, 4.0), (1.68, 4.12), (1.58, 4.12), (1.58, 4.0)], CU, n_); o.rev([(.78, 3.2), (.74, 4.0), (.95, 4.3), (1.02, 4.5), (.7, 4.55)], CU, n_)
        k = 6 if far else 14; pr = [(.72, 4.5), (1.02, 5.1), (1.08, 5.7), (.92, 6.4), (.62, 7.1), (.30, 7.7), (.05, 8.25)]; V_ = [[o.v((R_*(1+.17*math.sin(a*3+z*2.1))*math.cos(a+z*.35)+.10*math.sin(z*1.7), R_*(1+.17*math.sin(a*3+z*2.1))*math.sin(a+z*.35), z)) for a in (tau*i/k for i in range(k))] for R_, z in pr]
        for p, q in zip(V_, V_[1:]):
            for i in range(k): f = o.bm.faces.new((p[i], p[(i+1) % k], q[(i+1) % k], q[i])); f.material_index = o.slot(GO); f.smooth = True
        w = o.M @ Vector((0, 0, 6)); o.M = M
        if not far: LIGHTS.setdefault('liberty', []).extend((round(w.x, 2), round(w.z, 2), round(-w.y, 2)))
    for name, key in (('liberty', 'near'), ('libertyfar', 'far')):
        o = K(); dirt = o.bm.verts.layers.float['dirt']; V = [o.bm.verts.new(p) for p in d[key+'_p'].tolist()]; k = o.slot(CU)
        clear = float(np.percentile(d[key+'_o'], 40))
        for v, x in zip(V, d[key+'_o'].tolist()): v[dirt] = min(1, max(0, x-clear)*1.3)
        for t in d[key+'_i'].tolist():
            try: f = o.bm.faces.new([V[i] for i in t]); f.material_index = k; f.smooth = True
            except ValueError: pass
        trimmings(o, key == 'far'); o.finish(name)
    # ---- the island: sea wall, lawns, paths; the star-shaped fort; foundation and pedestal. Its top is 47 m up, the feet of the statue
    GR = mat((.40, .37, .33), .85, FLOOD); GL = mat((.46, .43, .385), .82, CARVED); LAWN = mat((.085, .125, .035), .95); PATH = mat((.36, .34, .31), .9); SEA = mat((.24, .225, .205), .9); DK = mat((.05, .05, .052), .7); o = K(); r_ = random.Random(3)
    import isle; cfg = json.load(open(ROOT+'/cities.json'))['nyc']; L = next(l for l in cfg['landmark'] if l['model'] == 'libertyisle'); at_ = (L['at'][0], -L['at'][2]); here = lambda p: isle.local(p, at_, L['yaw'])
    shore = [here(p) for p in isle.shore(cfg, at_)]
    o.prism(shore, -3.2, .9, SEA, PATH); o.mould(shore, [(-.9, .9), (-.9, 1.5), (0, 1.5), (0, .9)], SEA); star = []
    for i in range(22): a = tau*i/22-math.pi/2+math.pi/11; R0 = 57 if i % 2 else 41.5; star.append((R0*math.cos(a), R0*math.sin(a)))
    def lawn(P, z=1.0): o.prism(P, .8, z, LAWN)
    reach = lambda a: isle.radius(shore, a)
    for i in range(10):       # lawns between the ring around the fort and the promenade along the water, cut by paths
        a0, a1 = tau*i/10+.04, tau*(i+1)/10-.04; n = 9; A = [a0+(a1-a0)*j/n for j in range(n+1)]; far_ = lambda a: max(66, reach(a)-9); cuts = [66]+[r for r in (112, 160) if r < min(far_(a) for a in A)-14]
        for r0, r1 in zip(cuts, cuts[1:]+[None]):
            lawn([(math.cos(a)*(far_(a) if r1 is None else r1-4), math.sin(a)*(far_(a) if r1 is None else r1-4)) for a in A]+[(math.cos(a)*r0, math.sin(a)*r0) for a in A[::-1]])
    HW = mat((.44, .42, .38), .8); HR = mat((.20, .20, .20), .85)
    for q_, h_ in isle.houses(cfg):
        q_ = clean(ccw([here(p) for p in q_]))
        if len(q_) > 2: o.prism(q_, .8, h_+.9, HW, HR); o.mould(q_, [(0, h_+.5), (.35, h_+.6), (.35, h_+1.1), (0, h_+1.15)], HR)
    o.prism(star, .5, 9.6, GR, LAWN); o.mould(star, [(0, 8.4), (.45, 8.5), (.45, 9.2), (.2, 9.3), (.2, 10.5), (-.9, 10.5), (-.9, 9.4)], GR)
    o.block(-4, 4, -52, -30, .5, 9.7, GR); o.block(-2.6, 2.6, -52.15, -51.9, .9, 6.2, DK)
    q = lambda w: rect(-w, w, -w, w)
    for i in range(5): o.prism(q(25-i*1.6), 9.4+i*.75, 10.2+i*.75, GL)       # steps up to the terrace
    o.prism(q(16.6), 12, 19.6, GL); o.mould(q(16.6), [(0, 18.3), (.7, 18.6), (.7, 19.4), (0, 19.8)], GL)
    # the pedestal tapers from 18.9 to 12.2 m: rusticated foot, shields, an open loggia on each side, cornice and balcony
    lv = [(9.45, 19.6), (9.2, 25.2), (8.1, 25.6), (7.55, 40.2)]
    for (w0, z0), (w1, z1) in zip(lv, lv[1:]):
        for i in range(4): a, b = q(1)[i], q(1)[(i+1) % 4]; o.poly([(a[0]*w0, a[1]*w0, z0), (b[0]*w0, b[1]*w0, z0), (b[0]*w1, b[1]*w1, z1), (a[0]*w1, a[1]*w1, z1)], GL if z0 > 25.4 else GR)
    o.mould(q(9.2), [(0, 24.6), (.55, 24.8), (.55, 25.5), (-1.1, 25.75)], GL); o.mould(q(8.0), [(0, 27.9), (.4, 28.1), (.4, 28.6), (0, 28.8)], GL)
    for k in range(4):
        with o.at(0, 0, 0, k*math.pi/2):
            for i in range(10): o.tube((-7.0+i*14/9, -8.02, 27.0), (-7.0+i*14/9, -8.5, 27.0), .55, .5, GL, 14)
            o.block(-1.5, 1.5, -9.5, -9.2, 19.7, 23.4, DK); o.mould([(1.5, -9.35), (1.5, -9.36)], [(0, 0), (0, .01)], GL, False)
            o.block(-4.4, 4.4, -7.95, -7.8, 29.6, 38.2, DK)                                   # the dark of the loggia behind its pillars
            for x in (-4.4, -1.5, 1.5, 4.4): o.block(x-.52, x+.52, -8.55, -7.7, 29.2, 37.6, GL); o.block(x-.72, x+.72, -8.7, -7.7, 37.6, 38.3, GL); o.block(x-.72, x+.72, -8.7, -7.7, 28.8, 29.4, GL)
            o.block(-5.2, 5.2, -8.75, -7.6, 38.3, 39.5, GL); o.block(-5.2, 5.2, -8.5, -8.3, 29.4, 30.5, GL)
            for s in (-1, 1):
                for j in range(7): o.block(s*6.9-.95, s*6.9+.95, -8.18+.03*(j % 2), -7.6, 29.0+j*1.55, 30.35+j*1.55, GL)
    o.mould(q(7.6), [(0, 39.4), (.5, 39.8), (.5, 40.5), (1.35, 41.0), (1.35, 41.7), (0, 41.8)], GL); o.prism(q(8.7), 41.5, 41.8, GL); o.mould(q(8.75), [(0, 41.7), (0, 42.9), (-.35, 42.9), (-.35, 41.7)], GL)
    o.prism(q(6.7), 41.7, 45.0, GL); o.mould(q(6.7), [(0, 44.2), (.5, 44.5), (.5, 45.1), (0, 45.3)], GL); o.prism(q(5.9), 45, 47.05, GL)
    for x_, y_, a_, w_, l_ in ((-2867-at_[0]+4, -2559-at_[1], math.pi*.80, 6, 24), (-2519-at_[0], -2566-at_[1], .35, 5, 20)):       # the two ferry piers
        c_, s_ = math.cos(L['yaw']), math.sin(L['yaw'])
        with o.at(x_*c_+y_*s_, y_*c_-x_*s_, 0, a_-L['yaw']): o.block(-l_, l_, -w_, w_, -.9, .75, mat((.20, .15, .10), .9)); [o.tube((x, s*w_, -3), (x, s*w_, 2.0), .28, .26, mat((.16, .12, .08), .9), 7) for s in (-1, 1) for x in range(-int(l_), int(l_), 9)]; o.block(-l_*.5, l_*.4, -w_*.6, w_*.6, 3.6, 3.9, HR); [o.tube((x, y, .7), (x, y, 3.6), .1, .1, HR, 6) for x in (-l_*.45, 0, l_*.35) for y in (-w_*.5, w_*.5)]
    o.finish('libertyisle')
def _in(P, p):
    c = False
    for (x0, y0), (x1, y1) in zip(P, P[1:]+P[:1]):
        if (y0 > p[1]) != (y1 > p[1]) and p[0] < (x1-x0)*(p[1]-y0)/(y1-y0)+x0: c = not c
    return c
NYC = [liberty]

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
