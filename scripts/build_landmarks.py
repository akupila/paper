"""Models that belong to one city: the tower you start from, its launch deck, and street details. Writes data/world/<city>/models.{json,bin}.
Run: $BLENDER --background --python scripts/build_landmarks.py -- tokyo
Blender axes: +x forward, +z up. Each deck shares the ledge of build_models.py's balcony (coping top at 1.12 m, 0.56 m deep, centred 2.85 m out), because the plane rests on it."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blendkit import *
CITY = sys.argv[sys.argv.index('--') + 1]; R = random.Random(3)
WARM = mat((.62, .36, .15), .5, SIGN); BULB = mat((1.0, .62, .30), .5, SIGN)
def lerp(t, x):
    """Piecewise linear lookup in [(x, y), ...]"""
    for (a, p), (b, q) in zip(t, t[1:]):
        if x <= b: return p + (q-p)*(x-a)/(b-a)
    return t[-1][1]
def beam(o, a, b, w, m, d=None):
    """Square bar between two points; twelve triangles, no bevels: towers need thousands."""
    a, b = Vector(a), Vector(b); v = b-a; L = v.length
    if L < 1e-4: return
    M = Matrix.Translation((a+b)/2) @ v.to_track_quat('Z', 'Y').to_matrix().to_4x4() @ Matrix.Diagonal((w, d or w, L, 1)); r = bmesh.ops.create_cube(o.bm, size=1, matrix=M); o.add(r['verts'], m)
def quarter(p, k): x, y, z = p; return [(x, y, z), (-y, x, z), (-x, -y, z), (y, -x, z)][k]

def lattice(o, half, leg, bar, zs, colour, split):
    """Four-legged tapering tower. half(z): centre line of the legs; leg(z): width of a leg truss; below `split` legs are trusses of their own, above it single posts."""
    for z0, z1 in zip(zs, zs[1:]):
        h0, h1, l0, l1, m = half(z0), half(z1), leg(z0)/2, leg(z1)/2, colour((z0+z1)/2)
        for k in range(4):
            if z0 < split:
                c0 = [(h0+sx*l0, h0+sy*l0, z0) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; c1 = [(h1+sx*l1, h1+sy*l1, z1) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                for i in range(4):
                    j = (i+1) % 4; q = lambda p: quarter(p, k)
                    beam(o, q(c0[i]), q(c1[i]), max(.28, l0*.17), m); beam(o, q(c1[i]), q(c1[j]), max(.16, l0*.09), m); beam(o, q(c0[i]), q(c1[j]), max(.13, l0*.07), m); beam(o, q(c0[j]), q(c1[i]), max(.13, l0*.07), m)
            else: beam(o, quarter((h0, h0, z0), k), quarter((h1, h1, z1), k), max(.22, l0*2), m)
            a0, b0, a1, b1 = quarter((h0-l0, h0, z0), k), quarter((-h0+l0, h0, z0), k), quarter((h1-l1, h1, z1), k), quarter((-h1+l1, h1, z1), k)
            if bar(z0) > 0:
                w = bar(z0); beam(o, a1, b1, w*1.25, m); mid = tuple((Vector(a1)+Vector(b1))/2)
                if h0 > 14: beam(o, a0, mid, w, m); beam(o, b0, mid, w, m)       # K bracing where the faces are wide
                else: beam(o, a0, b1, w, m); beam(o, b0, a1, w, m)

def deck(name, cap, cap2, post, floor, wall, fill):
    """Launch deck: parapet with a broad wet coping, floor, and the wall with its door behind the camera."""
    o = Obj(); o.box((1.5, 0, -.12), (3.1, 5.6, .24), floor, None, .02); o.box((1.45, 0, -.32), (2.8, 5.3, .16), cap2, None, .02)
    for i in range(6): o.box((.27+i*.49, 0, .006), (.47, 5.4, .012), floor)
    def rail(a, b):
        a, b = Vector(a), Vector(b); d = b-a; L = d.length; R0 = Matrix.Rotation(math.atan2(d.y, d.x), 4, 'Z'); m = (a+b)/2; e = d.normalized()
        o.box((m.x, m.y, 1.06), (L+.1, .56, .12), cap, R0, .03); o.box((m.x, m.y, .975), (L, .44, .06), cap2, R0, .01); o.box((m.x, m.y, .08), (L, .30, .16), cap2, R0, .02)
        n = max(2, round(L/.62))
        for i in range(n+1): p = a+d*(i/n); o.box((p.x, p.y, .53), (.07, .12, .86), post, R0, .008)
        fill(o, a, b, R0, n)
        nr = Vector((-e.y, e.x, 0))
        for i in range(int(L/.31)):          # rivet line along the coping
            for s in (-.235, .235): p = a+e*(.16+i*.31)+nr*s; o.cyl((p.x, p.y, 1.118), (p.x, p.y, 1.127), .013, .009, cap, 8)
    rail((2.85, -2.45, 0), (2.85, 2.45, 0)); rail((.05, -2.6, 0), (2.75, -2.6, 0)); rail((.05, 2.6, 0), (2.75, 2.6, 0))
    for y in (-2.6, 2.6): o.box((2.85, y, .62), (.40, .40, 1.24), post, None, .03); o.box((2.85, y, 1.27), (.48, .48, .06), cap, None, .02); o.cyl((2.85, y, 1.30), (2.85, y, 1.36), .10, .10, cap2, 14); o.cyl((2.85, y, 1.36), (2.85, y, 1.56), .085, .07, BULB, 14); o.cyl((2.85, y, 1.56), (2.85, y, 1.60), .10, .04, cap2, 14)
    o.box((.06, 0, 1.6), (.12, 5.6, 3.2), wall, None, .02); o.box((.14, 0, 1.25), (.06, 1.8, 2.5), post, None, .01)
    for s in (-1, 1): o.box((.18, s*.43, 1.35), (.02, .74, 2.0), WARM); o.box((.20, s*.08, 1.15), (.03, .03, .3), CHR)
    done(name, o)

def tokyo():
    OR = mat((.68, .075, .012), .42); WH = mat((.66, .64, .60), .45); GR = mat((.24, .25, .26), .6); DG = mat((.10, .105, .11), .6); WIN = mat((.05, .06, .07), .06, GLASS); ROOM = mat((.42, .30, .17), .5, SIGN)
    half = lambda z: lerp([(0, 39.6), (12, 35.0), (25, 30.6), (40, 26.2), (60, 21.4), (80, 17.4), (100, 14.2), (120, 11.9), (145, 9.8), (170, 7.6), (195, 5.8), (220, 4.2), (246, 2.9)], z)
    band = lambda z: OR if z < 82 else WH if z < 112 else OR if z < 160 else WH if z < 192 else OR if z < 222 else WH
    o = Obj(); zs = [0, 6, 12.5, 19, 25.5, 32, 40, 48, 56, 64, 72.5, 81, 89, 97, 105, 112, 120, 128, 136, 143]
    lattice(o, half, lambda z: lerp([(0, 6.6), (40, 4.6), (80, 3.0), (143, 2.0)], z), lambda z: 0 if z < 32 else lerp([(32, .62), (143, .34)], z), zs, band, 200)
    for k in range(4):              # arches between the feet
        pr = None
        for i in range(17):
            t = i/16; x = -1+2*t; h = 32*(1-abs(x)**2.4); w = half(h)-lerp([(0, 3.3), (40, 2.3)], h); p = quarter((x*w, half(h), h), k); q = quarter((x*(w+1.0)*.93, half(min(40, h+3)), h+3.0), k)
            if pr: beam(o, pr[0], p, .6, OR); beam(o, pr[1], q, .4, OR); beam(o, pr[0], q, .22, OR)
            beam(o, p, q, .22, OR); pr = (p, q)
    for sx in (-1, 1):
        for sy in (-1, 1): o.box((sx*39.6, sy*39.6, 1.6), (9.5, 9.5, 3.2), GR, None, .2)
    # FootTown: the five-storey hall between the legs
    o.box((0, 0, 9), (44, 34, 18), WH, None, .3); o.box((0, 0, 18.4), (45, 35, .8), GR)
    for f in range(5): o.box((0, 0, 2.3+f*3.4), (44.3, 34.3, 1.5), ROOM if f in (0, 2) else WIN)
    # lift shaft up to the main deck
    for x in (-2.6, 2.6): o.box((x, 0, 81), (3.6, 5.6, 126), mat((.36, .37, .38), .5))
    for z in range(22, 143, 5):
        for x in (-2.6, 2.6): o.box((x, 0, z), (3.75, 5.75, .35), WH)
    # main deck
    def storey(z0, z1, w, sill, m=WH):
        o.box((0, 0, z0+sill/2), (w, w, sill), m, None, .08); o.box((0, 0, (z0+sill+z1)/2), (w-.5, w-.5, z1-z0-sill), WIN); o.box((0, 0, z1-.25), (w-.2, w-.2, .5), ROOM); o.box((0, 0, z1+.2), (w+.4, w+.4, .5), m, None, .06)
        n = int(w/2.4)
        for k in range(4):
            for i in range(n+1): x = -w/2+w*i/n; beam(o, quarter((x, w/2-.12, z0+sill), k), quarter((x, w/2-.12, z1), k), .2, m)
    for i in range(4): o.box((0, 0, 142.2+i*.45), (22+i*2.2, 22+i*2.2, .5), GR)
    storey(144, 148.6, 30, 1.3); storey(148.8, 153.6, 30, 1.3); o.box((0, 0, 155.0), (24, 24, 1.8), WH, None, .2); o.box((0, 0, 156.2), (24.6, 24.6, .3), GR)
    # upper shaft
    zs = [156, 162, 168, 174, 180, 186, 192, 197.5, 203, 208, 213, 218, 222.5, 227, 231, 235, 239, 243]
    lattice(o, half, lambda z: lerp([(156, 1.0), (243, .55)], z), lambda z: lerp([(156, .30), (243, .18)], z), zs, band, 0)
    o.box((0, 0, 200), (3.0, 3.0, 92), GR)
    # top deck: an octagon with raked glass
    def oct_(z0, z1, r0, r1, m): o.cyl((0, 0, z0), (0, 0, z1), r0/math.cos(math.pi/8), r1/math.cos(math.pi/8), m, 8, smooth=False)
    oct_(243, 246.5, 3.0, 5.6, GR); oct_(246.5, 247.6, 6.1, 6.1, WH); oct_(247.6, 249.9, 5.9, 5.9, WH); oct_(249.9, 252.6, 5.7, 6.0, WIN); oct_(252.6, 253.0, 6.0, 6.0, ROOM); oct_(253.0, 253.8, 6.4, 6.2, WH); oct_(253.8, 255.6, 4.2, 3.6, WH); oct_(255.6, 257, 2.6, 2.2, OR)
    # antenna mast
    for z0, z1, r, m in ((257, 268, 1.45, OR), (268, 279, 1.35, WH), (279, 290, 1.2, OR), (290, 300, 1.0, WH), (300, 311, .8, OR), (311, 322, .42, WH), (322, 332.6, .2, OR)):
        if r > .7:
            for k in range(4): beam(o, quarter((r, r, z0), k), quarter((r, r, z1), k), .22, m)
            n = 5
            for i in range(n):
                a, b = z0+(z1-z0)*i/n, z0+(z1-z0)*(i+1)/n
                for k in range(4): beam(o, quarter((r, r, a), k), quarter((-r, r, b), k), .1, m); beam(o, quarter((r, r, b), k), quarter((-r, r, b), k), .12, m)
            o.cyl((0, 0, z0), (0, 0, z1), r*.5, r*.5, m, 8)
        else: o.cyl((0, 0, z0), (0, 0, z1), r, r*.8, m, 10)
    for i in range(16): a = i*2.4; z = 259+i*2.6; o.box((math.cos(a)*1.9, math.sin(a)*1.9, z), (.7, .16, 1.6), GR, Matrix.Rotation(a, 4, 'Z'))
    o.cyl((0, 0, 332.4), (0, 0, 333), .3, .3, mat((1, .06, .03), .4, TAIL), 8)
    # evening illumination: a lamp at every other joint
    for z in (12.5, 25.5, 40, 56, 72.5, 89, 105, 120, 136, 168, 180, 192, 203, 213, 222.5, 231):
        for k in range(4): p = quarter((half(z)+.2, half(z)+.2, z), k); lamp(o, 'tokyotower', p, .55, BULB)
    done('tokyotower', o)

    def mesh(o, a, b, R0, n):       # white rails and a fine wire screen
        m = (a+b)/2; L = (b-a).length
        for z in (.28, .50, .72, .88): o.box((m.x, m.y, z), (L, .035, .035), WH, R0)
    deck('balcony_tokyo', mat((.56, .55, .52), .5), mat((.50, .055, .012), .5), OR, GR, mat((.50, .49, .46), .6), mesh)

    # vertical shop signs, readable from the pavement on both sides
    font = bpy.data.fonts.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'raw', 'font', 'NotoSansJP.ttf'))
    def glyph(o, ch, c, size, m, flip):
        cu = bpy.data.curves.new('t', 'FONT'); cu.body = ch; cu.font = font; cu.size = size; cu.resolution_u = 1; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.offset = size*.012
        ob = bpy.data.objects.new('t', cu); bpy.context.collection.objects.link(ob); bpy.context.view_layer.update(); me = ob.to_mesh(); n0 = len(o.bm.verts); f0 = len(o.bm.faces); o.bm.from_mesh(me); o.bm.verts.ensure_lookup_table(); o.bm.faces.ensure_lookup_table()
        M = Matrix.Translation(c) @ Matrix.Rotation(math.pi if flip else 0, 4, 'Z') @ Matrix.Rotation(math.pi/2, 4, 'X')
        for v in o.bm.verts[n0:]: v.co = M @ v.co
        i = o.slot(m)
        for f in o.bm.faces[f0:]: f.material_index = i; f.smooth = False
        ob.to_mesh_clear(); bpy.data.objects.remove(ob)
    red, white, cream, blue, green, amber = (.42, .018, .012), (.62, .58, .50), (.55, .42, .24), (.02, .06, .34), (.015, .20, .07), (.60, .26, .03)
    ink = lambda c: mat(tuple(v*.12 for v in c), .6); glow = lambda c, k=1: mat(tuple(v*k for v in c), .5, SIGN)
    for i, (txt, bg, fg) in enumerate((('居酒屋', red, white), ('珈琲', cream, None), ('薬局', green, white), ('ホテル', blue, white), ('寿司', white, 'r'), ('カラオケ', amber, white), ('歯科', white, 'b'), ('本', blue, cream), ('焼肉', red, cream), ('書店', cream, None))):
        o = Obj(); n = len(txt); H = n*1.02+.24; o.box((.75, 0, H/2), (1.16, .30, H+.1), DG); face = glow(bg, .8); tm = glow(fg, 1.1) if isinstance(fg, tuple) else mat({'r': (.30, .01, .01), 'b': (.01, .03, .20)}.get(fg, (.05, .025, .012)), .6)
        for s in (-1, 1):
            o.box((.75, s*.155, H/2), (1.06, .02, H-.02), face)
            for k, ch in enumerate(txt): glyph(o, ch, (.75, s*.172, H-.63-k*1.02), 1.62, tm, s > 0)
        for z in (.3, H-.3): o.box((.09, 0, z), (.2, .08, .08), DG)
        done(f'sign{i}', o)
        o = Obj(); o.box((.75, 0, H/2), (1.16, .32, H), glow(bg, .62)); done(f'signfar{i}', o)
def paris():
    IR = mat((.235, .135, .066), .62); ID = mat((.16, .092, .046), .65); LT = mat((.30, .18, .09), .6); WIN = mat((.05, .055, .06), .06, GLASS); ROOM = mat((.46, .32, .17), .5, SIGN); STN = mat((.42, .38, .31), .85); GOLD = mat((1.0, .55, .20), .5, SIGN); TILE = mat((.33, .12, .06), .85); PL = mat((.46, .42, .34), .9)
    outer = lambda z: lerp([(0, 62.4), (14, 53.5), (28, 46.0), (42, 39.9), (57.6, 34.4), (72, 29.4), (86, 25.2), (100, 21.9), (115.7, 18.9), (130, 16.0), (145, 13.5), (160, 11.6), (175, 10.1), (190, 8.9), (210, 7.6), (230, 6.6), (250, 5.8), (276, 5.0)], z)
    width = lambda z: lerp([(0, 25), (28, 19.5), (57.6, 14.5), (86, 11.5), (115.7, 9.6), (145, 7.6), (175, 6.4), (190, 5.9)], z)
    o = Obj()
    def leg(z0, z1, cols):
        """One storey of the four legs: heavy corner girders, each face filled with crossed lattice."""
        w0, w1, h0, h1 = width(z0)/2, width(z1)/2, outer(z0), outer(z1); c0, c1 = h0-w0, h1-w1; g = max(.32, w0*.095)
        for k in range(4):
            P0 = [(c0+sx*w0, c0+sy*w0, z0) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; P1 = [(c1+sx*w1, c1+sy*w1, z1) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            for i in range(4):
                j = (i+1) % 4; A, Bq, Cq, Dq = (Vector(quarter(p, k)) for p in (P0[i], P0[j], P1[j], P1[i])); beam(o, A, Dq, g*1.5, IR); beam(o, Dq, Cq, g*.9, IR)
                for c in range(cols):
                    s, t = c/cols, (c+1)/cols; a, b, d, e = A.lerp(Bq, s), A.lerp(Bq, t), Dq.lerp(Cq, t), Dq.lerp(Cq, s); beam(o, a, d, g*.52, LT if i in (1, 2) else ID); beam(o, b, e, g*.52, LT if i in (1, 2) else ID)
                    if c: beam(o, a, e, g*.42, IR)
    for zs, cols in (([4, 11, 18, 25, 32, 39, 46, 52], 3), ([62, 69, 76, 83, 90, 97, 104, 110.5], 2), ([121, 127, 133, 139, 145, 151, 157, 163, 169, 175, 181, 187], 2)):
        for a, b in zip(zs, zs[1:]): leg(a, b, cols)
    for k in range(4):          # masonry footings
        x, y, _ = quarter((50, 50, 0), k); o.box((x, y, 1.6), (28, 28, 3.2), STN, None, .3); o.box((x, y, 3.6), (25.5, 25.5, 1.2), STN, None, .2)
        pr = None               # the great arches, a double rim with radial lattice
        for i in range(41):
            t = i/40*math.pi; R0, R1 = 37.5, 41.0; p, q = ((math.cos(t)*R, outer(min(56, 14+math.sin(t)*R))-.6, 13+math.sin(t)*R*.94) for R in (R0, R1)); p, q = quarter(p, k), quarter(q, k)
            if pr: beam(o, pr[0], p, .55, LT); beam(o, pr[1], q, .75, LT); beam(o, pr[0], q, .2, IR); beam(o, pr[1], p, .2, IR)
            beam(o, p, q, .26, IR); pr = (p, q)
        # lattice girders spanning between the legs under each floor
        for z0, z1, n in ((49, 54.5, 26), (108, 112.5, 16)):
            h = outer(z0)-.5
            for i in range(n):
                x0, x1 = -h+2*h*i/n, -h+2*h*(i+1)/n; a, b, c, d = (quarter(v, k) for v in ((x0, h, z0), (x1, h, z0), (x1, h, z1), (x0, h, z1))); beam(o, a, b, .5, IR); beam(o, d, c, .5, IR); beam(o, a, c, .24, LT); beam(o, b, d, .24, LT); beam(o, a, d, .24, IR)
    def floor(z, half, void, th, posts):
        for k in range(4):
            c = (half+void)/2; w = half-void; q = quarter((0, c, z), k); dim = (2*half, w, th) if k % 2 == 0 else (w, 2*half, th); o.box(q, dim, ID); q = quarter((0, half+.1, z+.4), k); o.box(q, (2*half+.8, .7, th+1.3) if k % 2 == 0 else (.7, 2*half+.8, th+1.3), LT, None, .06)
            for i in range(posts+1):          # arcade and railing
                x = -half+2*half*i/posts; beam(o, quarter((x, half-.1, z+.8), k), quarter((x, half-.1, z+4.6), k), .22, LT); beam(o, quarter((x, half+.35, z-2.6), k), quarter((x, half+.35, z-.3), k), .3, LT)
            o.box(quarter((0, half-.1, z+4.7), k), (2*half, 1.6, .5) if k % 2 == 0 else (1.6, 2*half, .5), LT, None, .05); o.box(quarter((0, half-.1, z+1.9), k), (2*half, .08, .09) if k % 2 == 0 else (.08, 2*half, .09), IR)
            o.box(quarter((0, half-.9, z+4.36), k), (2*half-2, .3, .12) if k % 2 == 0 else (.3, 2*half-2, .12), GOLD)
    floor(57.6, 35.3, 14, 1.4, 34)
    for k in range(3): x, y, _ = quarter((0, 24.5, 0), k); o.box((x, y, 61.2), (26, 13, 5.2) if k % 2 == 0 else (13, 26, 5.2), WIN); o.box((x, y, 64.0), (27, 14, .5) if k % 2 == 0 else (14, 27, .5), LT); o.box((x, y, 59.4), (26.2, 13.2, 1.0) if k % 2 == 0 else (13.2, 26.2, 1.0), ROOM)
    floor(115.7, 20.4, 3, 1.2, 22); o.box((0, 0, 118.6), (20, 20, 4), WIN); o.box((0, 0, 120.8), (24, 24, .5), LT); o.box((0, 0, 117.2), (20.3, 20.3, 1.0), ROOM)
    # upper shaft: the legs have met
    zs = [187, 193, 199, 205, 211, 217, 223, 229, 235, 241, 247, 253, 259, 265, 271]
    for a, b in zip(zs, zs[1:]):
        h0, h1 = outer(a), outer(b); g = lerp([(187, .62), (271, .40)], a)
        for k in range(4):
            beam(o, quarter((h0, h0, a), k), quarter((h1, h1, b), k), g*1.5, IR); beam(o, quarter((h1, h1, b), k), quarter((-h1, h1, b), k), g*.8, IR); beam(o, quarter((0, h0, a), k), quarter((0, h1, b), k), g*.7, IR)
            for s in (-1, 1): beam(o, quarter((s*h0, h0, a), k), quarter((0, h1, b), k), g*.55, LT); beam(o, quarter((0, h0, a), k), quarter((s*h1, h1, b), k), g*.55, LT)
    o.box((0, 0, 196), (3.6, 3.6, 152), ID)
    # third floor, cabin, lantern, aerials
    for i in range(4): o.box((0, 0, 271.5+i*1.0), (11+i*1.6, 11+i*1.6, 1.0), IR if i % 2 else LT)
    o.box((0, 0, 275.6), (17, 17, .7), LT, None, .1); o.box((0, 0, 277.4), (15.4, 15.4, 3.0), WIN); o.box((0, 0, 278.8), (15.6, 15.6, .3), ROOM); o.box((0, 0, 279.4), (17, 17, .8), LT, None, .1)
    for k in range(4):
        for i in range(13): x = -7.8+i*1.3; beam(o, quarter((x, 7.8, 276), k), quarter((x, 7.8, 279), k), .14, LT); beam(o, quarter((x, 8.1, 279.8), k), quarter((x, 7.0, 283), k), .09, IR)
    o.box((0, 0, 282), (9, 9, 4.4), ID, None, .2); o.box((0, 0, 284.4), (10.4, 10.4, .5), LT)
    pr = None
    for i in range(9): t = i/8*math.pi/2; q = (5.0*math.cos(t)+1.4, 285+9*math.sin(t)); (o.cyl((0, 0, pr[1]), (0, 0, q[1]), pr[0], q[0], LT, 16, caps=False) if pr else None); pr = q
    o.cyl((0, 0, 294), (0, 0, 297.5), 1.9, 1.9, WIN, 16); o.cyl((0, 0, 295), (0, 0, 296.4), 1.2, 1.2, GOLD, 12); o.cyl((0, 0, 297.5), (0, 0, 298.2), 2.3, 1.6, LT, 16)
    for z0, z1, w in ((298, 307, .9), (307, 316, .65), (316, 324, .4), (324, 330, .16)): o.cyl((0, 0, z0), (0, 0, z1), w, w*.85, IR, 10); o.cyl((0, 0, z0), (0, 0, z0+.3), w*1.8, w*1.8, LT, 12)
    for i in range(14): a = i*2.4; z = 300+i*1.5; o.box((math.cos(a)*1.4, math.sin(a)*1.4, z), (.8, .14, 1.1), LT, Matrix.Rotation(a, 4, 'Z'))
    o.cyl((0, 0, 329.8), (0, 0, 330.4), .25, .25, mat((1, .06, .03), .4, TAIL), 8)
    # evening illumination from inside the ironwork
    for z in (11, 25, 39, 52, 69, 83, 97, 110, 127, 139, 151, 163, 175, 187, 205, 223, 241, 259):
        h = outer(z); w = min(width(min(z, 190)), h*2)
        for k in range(4):
            for q in ((h, h, z), (h-w, h, z), (h, h-w, z)) if z < 188 else ((h, h, z),): v = quarter(q, k); lamp(o, 'eiffel', v, .42, GOLD)
    done('eiffel', o)
    def mesh(o, a, b, R0, n):       # riveted lattice panels
        d = b-a; e = d.normalized()
        for i in range(n):
            p, q = a+d*(i/n), a+d*((i+1)/n)
            for u, v in ((p, q), (q, p)): beam(o, (u.x, u.y, .16), (v.x, v.y, .94), .03, LT, .012)
            c = (p+q)/2; o.box((c.x, c.y, .55), (.09, .03, .09), LT, R0)
    deck('balcony_paris', mat((.30, .19, .105), .5), ID, IR, mat((.22, .19, .16), .7), mat((.26, .16, .08), .6), mesh)
    # chimney stack with its row of terracotta pots: unit size, stretched along the party wall
    o = Obj(); o.box((0, 0, .36), (1, 1, .72), PL); o.box((0, 0, .74), (1.03, 1.15, .06), STN)
    for i in range(7): x = -.42+i*.14; o.cyl((x, 0, .77), (x, 0, 1.0 if i % 3 else 1.1), .042, .034, TILE, 7)
    done('chimney', o)
    from arc import arc; arc('arc', True); arc('arcfar', False)
def glass_deck(name):
    """A modern deck: frameless glass with a slim steel rail."""
    ST = mat((.52, .54, .57), .28, METAL); SD = mat((.20, .22, .25), .4, METAL); GL = mat((.05, .06, .07), .06, GLASS)
    def panes(o, a, b, R0, n):
        m = (a+b)/2; L = (b-a).length; o.box((m.x, m.y, .55), (L, .02, .78), GL, R0)
        for z in (.18, .92): o.box((m.x, m.y, z), (L, .05, .04), ST, R0)
    deck(name, mat((.50, .50, .49), .4), SD, ST, mat((.46, .42, .36), .6), mat((.20, .22, .25), .4), panes)
def nyc(): glass_deck('balcony_wtc')
def dubai():
    ST = mat((.52, .54, .57), .28, METAL); SD = mat((.20, .22, .25), .4, METAL); WH = mat((.62, .62, .60), .4); GL = mat((.05, .06, .07), .06, GLASS)
    o = Obj()                # the pinnacle: telescoping steel tubes above the highest surveyed tier
    for z0, z1, r0, r1 in ((700, 742, 4.4, 3.6), (742, 764, 3.0, 2.6), (764, 782, 2.0, 1.7), (782, 798, 1.35, 1.1), (798, 812, .85, .65), (812, 823, .48, .32), (823, 829.8, .2, .08)):
        o.cyl((0, 0, z0), (0, 0, z1), r0, r1, ST, 20); o.cyl((0, 0, z1-.5), (0, 0, z1), r1*1.16, r1*1.16, SD, 20)
        n = max(5, int(r0*5))
        for i in range(n if r0 > .8 else 0): a = i/n*math.tau; beam(o, (math.cos(a)*r0*1.02, math.sin(a)*r0*1.02, z0), (math.cos(a)*r1*1.02, math.sin(a)*r1*1.02, z1), .13, ST)
    o.cyl((0, 0, 829.4), (0, 0, 830.0), .22, .22, mat((1, .06, .03), .4, TAIL), 8)
    # evening lamps along the tip of every terrace (height, reach, bearing from the survey)
    for z, r, az in ((405, 25.7, 304.6), (460, 25.9, 65.1), (520, 25.5, 186.3), (545, 18.6, 5.2), (560, 18.4, 125.1), (580, 18.4, 244.9), (605, 15.5, 67.6), (625, 15.1, 185.4), (645, 15.3, 302.5), (660, 11.6, 5), (680, 11.3, 125.4), (700, 11.4, 244.5), (360, 37, 186.3), (315, 37, 65.1), (270, 37, 304.6), (235, 47, 186.3), (200, 47, 65.1), (160, 47, 304.6)):
        for d in (-14, 0, 14) if r > 14 else (0,):
            a = math.radians(90-az+d); q = r-1.2-abs(d)*.09; lamp(o, 'burj', (math.cos(a)*q, math.sin(a)*q, z+.5), .35, BULB)
    done('burj', o)
    glass_deck('balcony_dubai')
    # date palms: ringed trunk, crown of arching fronds modelled leaf by leaf
    TR = mat((.20, .15, .105), .95, BARK); GRN = [mat(c, .5, BARK) for c in ((.075, .115, .030), (.095, .135, .038), (.060, .095, .032))]; DRY = mat((.24, .17, .085), .9, BARK); DATE = mat((.32, .13, .03), .8, BARK)
    def palm(name, seed, fronds, seg, leaf, sides):
        k = random.Random(seed); o = Obj(); H = 8.2+k.random()*1.6; lean = Vector((k.uniform(-.5, .5), k.uniform(-.5, .5), 0)); at = lambda t: lean*t*t+Vector((0, 0, H*t)); rings = 26 if leaf else 4
        for i in range(rings): o.cyl(at(i/rings), at((i+1)/rings), .20 if i % 2 or not leaf else .235, .215 if i % 2 or not leaf else .185, TR, sides, caps=False)
        top = at(1); o.cyl(top-Vector((0, 0, .5)), top+Vector((0, 0, .5)), .24, .34, TR, sides)
        if leaf:
            for i in range(5): a = i*1.3; p = top+Vector((math.cos(a)*.5, math.sin(a)*.5, -.55)); o.cyl(top, p, .03, .03, DATE, 4); o.cyl(p+Vector((0, 0, -.45)), p, .06, .17, DATE, 6)
        def tri_(ps, m):
            f = o.bm.faces.new([o.bm.verts.new(p) for p in ps]); f.material_index = o.slot(m)
        for i in range(fronds):
            f = i/fronds; a = i*2.39996; el = 1.35-2.0*f**.9+k.uniform(-.08, .08); L = (3.9 if f < .85 else 3.2)*k.uniform(.88, 1.1); d = Vector((math.cos(a), math.sin(a), 0)); s = Vector((-d.y, d.x, 0)); m = DRY if f > .93 else GRN[i % 3]; p = top+d*.18+Vector((0, 0, .35)); pts = [p]; e = el
            for j in range(seg): e -= (1.5+f*.4)/seg*(.5+j/seg); p = p+(d*math.cos(e)+Vector((0, 0, math.sin(e))))*(L/seg); pts.append(p)
            for j in range(seg):
                b, c = pts[j], pts[j+1]; t = (j+.5)/seg; w = 1.02*math.sin(min(1, .18+t*1.15)*math.pi)**.6 if t < .75 else 1.02*(1-t)*2.3+.12; w = max(.12, w)*.62; dn = Vector((0, 0, -w*.42)); fw = (c-b)
                if leaf:
                    if j < seg-1: beam(o, b, c, .035*(1-t)+.012, m)
                    for q in (.0, .5):
                        r = b.lerp(c, q)
                        for sd in (-1, 1): tri_([r, r+fw*.42, r+fw*1.15+s*sd*w+dn+Vector((0, 0, k.uniform(-.05, .05)))], m)
                else:
                    for sd in (-1, 1): tri_([b, c, c+s*sd*w*.75+dn*.8+fw*.2], m); tri_([b, c+s*sd*w*.75+dn*.8+fw*.2, b+s*sd*w*.75+dn*.8+fw*.3], m)
        done(name, o)
    for i in range(3): palm(f'tree{i}', 5+i*7, 34, 13, True, 9); palm(f'treefar{i}', 5+i*7, 13, 4, False, 4)
def helsinki():
    import helsinki as H; H.build()
globals().get(CITY, lambda: None)()
import monuments, events, downtown; [f() for m in (monuments, events, *([downtown] if CITY == 'nyc' else [])) for f in getattr(m, CITY.upper(), [])]
import signals, vans, furniture, boats; signals.build(CITY); vans.build(CITY); furniture.build(CITY); boats.build(CITY)
if CITY == 'nyc': import cars, rooftop; cars.emergency(); cars.helicopter(); rooftop.build()
import transit
if CITY != "nyc": transit.bus(CITY)          # takes the place of New York's, which is among the shared models
if CITY == 'dubai': transit.metro()
save(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'world', CITY, 'models'))
