"""Cars, and what New York sends out when somebody calls for help: police cars, ambulances and a helicopter. +x is forward, z up."""
from blendkit import *
def car(name, st, W, wb, wr, glassTop, sideGlass, pillars, sign=False, rails=False, lo=True, stripe=None, top=None):
    """st: stations front to back = (x, zlow, zbelt, ztop, halfwidth scale, roof halfwidth)"""
    b = Obj(); secs = []
    for x, lo, be, to, ws, rw in st:
        w = W/2*ws; tall = to-be > .12
        secs.append([(x, 0, lo), (x, w*.86, lo), (x, w*.985, lo+.13), (x, w, lo+(be-lo)*.55), (x, w*.965, be-.03), (x, w*.94, be), (x, w*rw+.035, to-(.055 if tall else .012)), (x, w*rw-.05, to-.008), (x, 0, to+.02)])
    def mf(i, j):
        if j < 2: return BLACK
        if stripe and j == 3 and 0 < i < len(st)-2: return stripe
        if j == 5 and i in sideGlass and i not in pillars: return GLS
        if j >= 7 and i in glassTop: return GLS
        return PNT
    V = b.loft(secs, mf)
    for end in (V[0], V[-1]):
        f = b.bm.faces.new(end + []); f.material_index = b.slot(PNT); f.smooth = True
    cl = b.bm.edges.layers.float.get('crease_edge') or b.bm.edges.layers.float.new('crease_edge')
    for e in b.bm.edges:
        ms = {f.material_index for f in e.link_faces}
        if len(ms) > 1: e[cl] = .85
    g = bmesh.ops.mirror(b.bm, geom=b.bm.verts[:]+b.bm.edges[:]+b.bm.faces[:], matrix=Matrix(), merge_dist=.0005, axis='Y'); bmesh.ops.remove_doubles(b.bm, verts=b.bm.verts[:], dist=.0005)
    bmesh.ops.delete(b.bm, geom=[f for f in b.bm.faces if all(abs(v.co.y) < 1e-4 for v in f.verts)], context='FACES_ONLY')
    bmesh.ops.recalc_face_normals(b.bm, faces=b.bm.faces[:]); me = bpy.data.meshes.new(name+'_b'); b.bm.to_mesh(me); body = bpy.data.objects.new(name+'_b', me); bpy.context.collection.objects.link(body)
    for m in b.m: me.materials.append(m)
    if lo:
        q = Obj()
        for sx in wb:
            for sy in (-1, 1): q.cyl((sx, sy*(W/2-.2), wr), (sx, sy*(W/2+.02), wr), wr, wr, RUB, 8)
        for sy in (-1, 1): q.box((st[0][0]-.12, sy*(W/2-.32), st[1][2]-.10), (.24, .42, .13), HL); q.box((st[-1][0]+.08, sy*(W/2-.27), st[-1][2]-.14), (.2, .42, .15), TL)
        if sign: q.box((-.25, 0, st[4][3]+.13), (.26, .72, .17), mat((1, .82, .45), .5, SIGN))
        if top: top(q)
        done(name+'lo', q, 0, [body])
    md = body.modifiers.new('s', 'SUBSURF'); md.levels = md.render_levels = 2
    o = Obj(); f, r = st[0], st[-1]; L = f[0]; w = W/2
    for sx in wb:
        for sy in (-1, 1):
            o.cyl((sx, sy*(w-.30), wr), (sx, sy*(w+.004), wr), wr+.075, wr+.075, BLACK, 24); o.cyl((sx, sy*(w-.24), wr), (sx, sy*(w+.018), wr), wr, wr, RUB, 24)
            o.cyl((sx, sy*(w-.1), wr), (sx, sy*(w+.026), wr), wr*.66, wr*.60, CHR, 20); o.cyl((sx, sy*w, wr), (sx, sy*(w+.034), wr), wr*.18, wr*.16, BLACK, 10)
            for k in range(5):
                a = k*math.tau/5; o.box((sx+math.cos(a)*wr*.38, sy*(w+.024), wr+math.sin(a)*wr*.38), (wr*.16, .008, wr*.30), BLACK, Matrix.Rotation(-a+math.pi/2, 4, 'Y'))
    zb = st[1][2]
    for sy in (-1, 1):
        o.box((L-.16, sy*(w-.32), zb-.10), (.20, .42, .11), HL, Matrix.Rotation(sy*-.22, 4, 'Z'), .02); o.box((r[0]+.09, sy*(w-.27), r[2]-.14), (.16, .40, .13), TL, Matrix.Rotation(sy*.16, 4, 'Z'), .02)
        o.box((st[3][0]-.30, sy*(w+.07), st[3][2]+.09), (.13, .20, .13), PNT, None, .03)
        o.box(((wb[0]+wb[1])/2+.05, sy*(w-.012), .55*zb+.17), (2.1, .012, .012), BLACK)
        for dx in (.72, -.22, -1.02): o.box((dx+(wb[0]+wb[1])/2+.2, sy*(w-.022), zb*.66), (.012, .03, .50), BLACK)
        for dx in (.05, -.86): o.box((dx+(wb[0]+wb[1])/2+.2, sy*(w-.006), zb-.03), (.18, .03, .028), CHR)
        if rails: o.box((-.5, sy*(w*.66), st[5][3]+.05), (2.0, .04, .04), CHR)
    o.box((L-.03, 0, zb-.13), (.12, .84, .16), BLACK, None, .02); o.box((L-.03, 0, .36), (.14, 1.25, .16), BLACK, None, .02); o.box((L+.03, 0, zb-.12), (.03, .16, .06), CHR)
    o.box((r[0]-.02, 0, r[2]-.28), (.05, .52, .15), mat((.75, .52, .10), .5)); o.box((r[0]+.05, 0, .38), (.16, W*.8, .16), BLACK, None, .02)
    if sign: o.box((-.25, 0, st[4][3]+.13), (.26, .72, .17), mat((1, .82, .45), .5, SIGN), None, .03)
    if top: top(o)
    done(name, o, 0, [body])
sed = [(2.40,.38,.60,.62,.78,.7),(2.22,.24,.70,.735,.94,.75),(1.45,.19,.86,.91,1,.78),(.92,.19,.95,1.0,1,.80),(.12,.19,.97,1.40,1,.70),(-.42,.19,.98,1.455,1,.70),(-.50,.19,.98,1.455,1,.70),(-1.18,.19,1.0,1.39,1,.69),(-1.86,.19,1.02,1.09,1,.76),(-2.28,.25,.99,1.03,.95,.76),(-2.42,.42,.90,.93,.84,.72)]
suv = [(2.38,.45,.78,.80,.82,.7),(2.24,.30,.92,.95,.96,.76),(1.5,.24,1.05,1.10,1,.80),(1.05,.24,1.10,1.15,1,.82),(.40,.24,1.12,1.70,1,.74),(-.38,.24,1.13,1.76,1,.75),(-.46,.24,1.13,1.76,1,.75),(-1.55,.24,1.14,1.75,1,.74),(-1.64,.24,1.14,1.74,1,.74),(-2.18,.28,1.14,1.62,.98,.72),(-2.42,.44,1.06,1.12,.92,.74)]
def wheels(o, xs, w, r):
    for x in xs:
        for sy in (-1, 1): o.cyl((x, sy*(w-.34), r), (x, sy*(w+.004), r), r+.07, r+.07, BLACK, 22); o.cyl((x, sy*(w-.3), r), (x, sy*(w+.015), r), r, r, RUB, 22); o.cyl((x, sy*w, r), (x, sy*(w+.024), r), r*.55, r*.4, GALV, 14)

RED = mat((.55, .015, .01), .3); NAVY = mat((.012, .05, .24), .3); LR = mat((.42, .012, .01), .3, SIGN); LB = mat((.012, .05, .55), .3, SIGN); LW = mat((.5, .5, .52), .3, SIGN); WH = mat((.66, .67, .68), .32)
def bar(o, x, z, w, a=LR, b=LB):
    """Light bar across the roof."""
    o.box((x, 0, z), (.30, w, .05), BLACK, None, .01)
    for s, m in ((-1, a), (1, b)): o.box((x, s*w*.29, z+.07), (.26, w*.36, .10), m, None, .02)
    o.box((x, 0, z+.07), (.22, w*.2, .08), WH)
def emergency():
    car('police', suv, 1.95, (1.45, -1.42), .375, (3, 9), (3, 4, 5, 6, 7, 8), (5, 7), stripe=NAVY, top=lambda o: bar(o, -.05, 1.80, 1.25))
    q = Obj(); q.box((0, 0, .66), (4.8, 1.93, .88), PNT); q.box((0, 0, .74), (4.0, 1.95, .22), NAVY); q.box((-.5, 0, 1.39), (3.3, 1.54, .6), GLS); q.box((-.55, 0, 1.71), (2.4, 1.46, .06), PNT); bar(q, -.05, 1.76, 1.25)
    for sy in (-1, 1): q.box((2.4, sy*.65, .95), (.05, .4, .13), HL); q.box((-2.4, sy*.69, .96), (.05, .4, .15), TL)
    done('policefar', q)
    for name, near in (('ambulance', True), ('ambulancefar', False)):      # a van's nose with a box behind it
        o = Obj(); b = lambda v: v if near else 0
        o.box((-1.25, 0, 1.72), (4.5, 2.36, 2.30), WH, None, b(.06)); o.box((-.4, 0, .52), (6.0, 1.0, .25), BLACK); o.box((2.35, 0, 1.02), (1.7, 2.02, .92), WH, None, b(.14)); o.box((1.55, 0, 1.75), (1.3, 1.92, 1.0), WH, None, b(.16))
        o.box((2.12, 0, 1.80), (.10, 1.62, .66), GLS, Matrix.Rotation(-.42, 4, 'Y')); o.box((1.62, 0, 1.82), (.74, 1.94, .52), GLS)
        for sy in (-1, 1):
            o.box((-1.25, sy*1.185, 1.42), (4.42, .012, .34), RED); o.box((-1.25, sy*1.185, 1.17), (4.42, .012, .06), RED); o.box((2.2, sy*1.012, 1.05), (1.35, .012, .22), RED); o.box((3.18, sy*.80, 1.05), (.08, .3, .22), HL); o.box((-3.52, sy*1.0, .95), (.05, .2, .2), TL)
            o.box((-1.7, sy*1.19, 2.3), (.62, .012, .62), NAVY); [o.box((-1.7, sy*1.198, 2.3), (.10, .012, .52), WH, Matrix.Rotation(k*math.pi/3, 4, 'Y')) for k in range(3)]; o.box((.2, sy*1.19, 2.45), (.8, .012, .42), GLS)
            for x in (-3.3, .8): o.box((x, sy*1.19, 2.68), (.36, .05, .16), LR)
            o.box((-3.51, sy*.55, 1.75), (.012, .9, 1.7), mat((.5, .51, .52), .3)); o.box((-3.52, sy*.55, 2.2), (.012, .55, .55), GLS)
        o.box((3.2, 0, .98), (.05, 1.15, .32), BLACK); o.box((3.22, 0, .55), (.2, 2.0, .24), CHR); o.box((-3.6, 0, .5), (.3, 2.2, .12), GALV); bar(o, 1.45, 2.27, 1.55, LR, LR); o.box((1.02, 0, 2.62), (.06, 1.9, .22), LR)
        if near: wheels(o, (2.15, -2.0), 1.1, .40)
        else: [o.cyl((x, s*.8, .4), (x, s*1.1, .4), .4, .4, RUB, 8) for x in (2.15, -2.0) for s in (-1, 1)]
        done(name, o)
def helicopter():
    """A twin-engined police helicopter, 13 m long, without the main rotor, which the game draws as a blur. The mast tops out at 3.42 m."""
    BL = mat((.012, .045, .19), .22); W = mat((.70, .71, .72), .22); GY = mat((.10, .105, .11), .45); o = Obj(); secs = []; n = 28
    prof = [(3.55, .04, 1.02, 1.10), (3.42, .36, .82, 1.34), (3.0, .70, .62, 1.66), (2.35, .94, .52, 2.08), (1.6, 1.04, .48, 2.36), (.8, 1.08, .47, 2.44), (-.4, 1.08, .47, 2.46), (-1.4, 1.02, .52, 2.44), (-2.3, .78, .82, 2.36), (-3.1, .42, 1.34, 2.22), (-4.2, .29, 1.55, 2.13), (-5.8, .22, 1.70, 2.10), (-7.3, .15, 1.80, 2.08)]
    for x, w, z0, z1 in prof:
        c, h = (z0+z1)/2, (z1-z0)/2; ring = []
        for i in range(n+1): a = i/n*math.tau; q = lambda v: math.copysign(abs(v)**.82, v); ring.append((x, w*q(math.sin(a)), c+h*q(math.cos(a))))
        secs.append(ring)
    def mf(i, j):
        a = abs(((j+.5)/n*360+180) % 360-180)       # degrees from the top
        if i < 4 and 28 < a < 100 and i > 0: return GLS
        if i in (4, 5) and 52 < a < 96: return GLS
        if i == 6 and 56 < a < 92: return GLS
        return BL if a > 100 or i > 8 and a > 60 else W
    V = o.loft(secs, mf); o.bm.faces.new(V[0][:-1]); o.bm.faces.new(V[-1][:-1]); bmesh.ops.remove_doubles(o.bm, verts=o.bm.verts[:], dist=.0005)
    for x in (1.95, .95, -.35): [o.box((x, s*1.045, 1.72), (.07, .05, .84), W) for s in (-1, 1)]
    o.box((3.0, 0, 1.55), (.9, .06, .05), W, Matrix.Rotation(.6, 4, 'Y'))
    o.box((-.55, 0, 2.62), (3.3, 1.25, .52), W, None, .20); o.box((1.02, 0, 2.55), (.5, .9, .34), GY, None, .12); [o.cyl((-2.0, s*.42, 2.66), (-2.75, s*.58, 2.74), .17, .19, GY, 12) for s in (-1, 1)]
    o.cyl((-.1, 0, 2.8), (-.1, 0, 3.42), .11, .09, GALV, 12); o.cyl((-.1, 0, 3.30), (-.1, 0, 3.46), .34, .28, GY, 14)
    o.box((-7.25, 0, 2.75), (1.05, .10, 1.75), BL, Matrix.Rotation(-.55, 4, 'Y'), .04); o.box((-6.95, 0, 1.55), (.7, .08, .9), BL, Matrix.Rotation(.5, 4, 'Y'), .03); o.box((-5.9, 0, 1.95), (.55, 2.5, .06), W, None, .02); [o.box((-6.0, s*1.25, 1.95), (.75, .05, .5), BL, None, .02) for s in (-1, 1)]
    o.cyl((-7.55, .14, 2.95), (-7.55, .26, 2.95), .10, .10, GY, 10); o.cyl((-7.55, .22, 2.95), (-7.55, .235, 2.95), .82, .82, mat((.035, .035, .037), .5), 26)
    for s in (-1, 1):
        o.cyl((2.35, s*1.12, .10), (-2.2, s*1.12, .10), .055, .055, GY, 8); o.cyl((2.35, s*1.12, .10), (2.85, s*1.12, .34), .055, .05, GY, 8)
        for x in (1.35, -1.25): o.cyl((x, s*1.12, .10), (x, s*.55, .60), .045, .045, GY, 8)
    o.cyl((2.45, -.42, .36), (2.75, -.42, .30), .19, .22, GY, 14); o.cyl((2.75, -.42, .30), (2.77, -.42, .296), .19, .19, mat((1, .97, .9), .2, HEAD), 14); o.cyl((2.9, .3, .42), (2.9, .3, .66), .20, .20, GY, 14)
    done('helicopter', o)
