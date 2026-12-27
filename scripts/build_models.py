"""Builds every prop procedurally in headless Blender and writes data/world/models.{json,bin}.
Run: $BLENDER --background --python scripts/build_models.py
Vertex data: position (y up, +z = right of travel, +x = forward), normal, colour, and uv2 = (material code, roughness); foliage cards also carry atlas uvs."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blendkit import *

# ------------------------------------------------------------------ cars
def car(name, st, W, wb, wr, glassTop, sideGlass, pillars, sign=False, rails=False, lo=True):
    """st: stations front to back = (x, zlow, zbelt, ztop, halfwidth scale, roof halfwidth)"""
    b = Obj(); secs = []
    for x, lo, be, to, ws, rw in st:
        w = W/2*ws; tall = to-be > .12
        secs.append([(x, 0, lo), (x, w*.86, lo), (x, w*.985, lo+.13), (x, w, lo+(be-lo)*.55), (x, w*.965, be-.03), (x, w*.94, be), (x, w*rw+.035, to-(.055 if tall else .012)), (x, w*rw-.05, to-.008), (x, 0, to+.02)])
    def mf(i, j):
        if j < 2: return BLACK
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
    done(name, o, 0, [body])
sed = [(2.40,.38,.60,.62,.78,.7),(2.22,.24,.70,.735,.94,.75),(1.45,.19,.86,.91,1,.78),(.92,.19,.95,1.0,1,.80),(.12,.19,.97,1.40,1,.70),(-.42,.19,.98,1.455,1,.70),(-.50,.19,.98,1.455,1,.70),(-1.18,.19,1.0,1.39,1,.69),(-1.86,.19,1.02,1.09,1,.76),(-2.28,.25,.99,1.03,.95,.76),(-2.42,.42,.90,.93,.84,.72)]
car('sedan', sed, 1.86, (1.45, -1.42), .335, (3, 7), (3, 4, 5, 6, 7), (5,))
car('taxi', sed, 1.86, (1.45, -1.42), .335, (3, 7), (3, 4, 5, 6, 7), (5,), sign=True)
suv = [(2.38,.45,.78,.80,.82,.7),(2.24,.30,.92,.95,.96,.76),(1.5,.24,1.05,1.10,1,.80),(1.05,.24,1.10,1.15,1,.82),(.40,.24,1.12,1.70,1,.74),(-.38,.24,1.13,1.76,1,.75),(-.46,.24,1.13,1.76,1,.75),(-1.55,.24,1.14,1.75,1,.74),(-1.64,.24,1.14,1.74,1,.74),(-2.18,.28,1.14,1.62,.98,.72),(-2.42,.44,1.06,1.12,.92,.74)]
car('suv', suv, 1.95, (1.45, -1.42), .375, (3, 9), (3, 4, 5, 6, 7, 8), (5, 7), rails=True)
car('suvtaxi', suv, 1.95, (1.45, -1.42), .375, (3, 9), (3, 4, 5, 6, 7, 8), (5, 7), sign=True)

for name, L, w, z1, z2, cx, cl in (('sedanfar', 4.8, 1.84, .95, 1.42, -.3, 2.5), ('suvfar', 4.8, 1.93, 1.1, 1.74, -.5, 3.3)):
    q = Obj(); q.box((0, 0, (z1+.22)/2), (L, w, z1-.22), PNT); q.box((cx, 0, (z1+z2)/2-.03), (cl, w*.8, z2-z1-.06), GLS); q.box((cx-.05, 0, z2-.03), (cl*.72, w*.76, .06), PNT)
    for sy in (-1, 1): q.box((L/2, sy*w*.34, z1-.15), (.05, .4, .13), HL); q.box((-L/2, sy*w*.36, z1-.14), (.05, .4, .15), TL)
    done(name, q)
def wheels(o, xs, w, r):
    for x in xs:
        for sy in (-1, 1): o.cyl((x, sy*(w-.34), r), (x, sy*(w+.004), r), r+.07, r+.07, BLACK, 22); o.cyl((x, sy*(w-.3), r), (x, sy*(w+.015), r), r, r, RUB, 22); o.cyl((x, sy*w, r), (x, sy*(w+.024), r), r*.55, r*.4, GALV, 14)
WHT = mat((.72, .73, .74), .35, METAL); BLU = mat((.02, .07, .22), .35)
import transit, people; transit.bus('nyc'); people.build()      # other cities bring their own bus
o = Obj()                                   # delivery box truck
o.box((-1.15, 0, 2.05), (4.9, 2.35, 2.5), WHT, None, .04); o.box((-.4, 0, .62), (6.2, .9, .25), BLACK); o.box((2.15, 0, 1.15), (1.75, 2.05, 1.1), PNT, None, .12); o.box((1.85, 0, 1.95), (1.1, 1.9, .8), PNT, None, .16)
o.box((2.38, 0, 1.95), (.12, 1.66, .58), GLS, Matrix.Rotation(-.22, 4, 'Y')); o.box((1.9, 0, 1.93), (.72, 1.95, .5), GLS); o.box((3.05, 0, .95), (.06, 1.2, .45), BLACK); o.box((3.05, 0, .55), (.2, 2.1, .25), CHR, None, .04)
for sy in (-1, 1): o.box((3.02, sy*.82, .98), (.08, .3, .22), HL, None, .02); o.box((-3.6, sy*.98, .75), (.08, .18, .18), TL)
for i in range(9): o.box((-3.4+i*.58, 0, 2.05), (.02, 2.37, 2.4), GALV)
wheels(o, (2.1, -2.1), 1.1, .42); done('truck', o)

# ------------------------------------------------------------------ roof and street furniture
R = random.Random(5); o = Obj()              # wooden water tank
WD = [mat((.15*k, .095*k, .058*k), .9) for k in (.7, .85, 1, 1.15)]
for i in range(26):
    a = i*math.tau/26; o.box((math.cos(a)*1.72, math.sin(a)*1.72, 4.3), (.07, .425, 3.4), R.choice(WD), Matrix.Rotation(a, 4, 'Z'))
for z in (2.75, 3.05, 3.4, 3.8, 4.3, 4.9, 5.5): o.cyl((0, 0, z), (0, 0, z+.035), 1.785, 1.785, STEEL, 26)
o.cyl((0, 0, 6.0), (0, 0, 7.15), 1.98, .06, mat((.10, .085, .075), .85), 18, smooth=False); o.cyl((0, 0, 2.45), (0, 0, 2.6), 1.8, 1.8, WD[0], 20)
for sx in (-1, 1):
    for sy in (-1, 1): o.box((sx*1.15, sy*1.15, 1.22), (.13, .13, 2.45), STEEL)
    o.box((sx*1.15, 0, 2.38), (.14, 2.9, .16), STEEL); o.box((0, sx*1.15, 1.2), (3.25, .04, .06), STEEL, Matrix.Rotation(.78*1, 4, 'Y')); o.box((sx*1.15, 0, 1.2), (.04, 3.25, .06), STEEL, Matrix.Rotation(.78, 4, 'X'))
o.cyl((0, 0, 0), (0, 0, 2.5), .13, .13, GALV, 8)
for i in range(16): o.box((1.92, 0, .3+i*.36), (.03, .36, .03), STEEL)
for sy in (-1, 1): o.box((1.92, sy*.18, 3.1), (.03, .03, 6), STEEL)
done('tank', o)
o = Obj(); o.cyl((0, 0, 2.5), (0, 0, 6.0), 1.76, 1.76, WD[1], 12); o.cyl((0, 0, 6.0), (0, 0, 7.15), 1.98, .06, mat((.10, .085, .075), .85), 12, smooth=False)
for sx in (-1, 1):
    for sy in (-1, 1): o.box((sx*1.15, sy*1.15, 1.22), (.15, .15, 2.45), STEEL)
done('tankfar', o)
o = Obj(); o.box((0, 0, .56), (1, 1, .88), GALV, None, .02); o.box((0, 0, .06), (.9, .9, .12), BLACK); o.cyl((0, 0, 1.0), (0, 0, 1.08), .36, .36, BLACK, 18); o.cyl((0, 0, 1.0), (0, 0, 1.1), .40, .40, STEEL, 18, caps=False)
for i in range(7): o.box((.502, 0, .24+i*.1), (.012, .86, .055), BLACK); o.box((-.502, 0, .24+i*.1), (.012, .86, .055), BLACK)
done('hvac', o)
BRK = mat((.24, .13, .095), .9); o = Obj(); o.box((0, 0, .47), (1, 1, .94), BRK); o.box((0, 0, .965), (1.06, 1.06, .07), mat((.33, .31, .28), .8)); o.box((.503, .12, .33), (.02, .24, .62), mat((.12, .13, .13), .6)); o.box((-.1, .503, .6), (.3, .02, .3), GLS); done('bulkhead', o)
o = Obj(); o.cyl((0, 0, 0), (0, 0, .8), .09, .09, GALV, 8); o.cyl((0, 0, .8), (0, 0, .95), .2, .05, GALV, 8); done('vent', o)
POLE = mat((.10, .105, .10), .5, METAL); o = Obj()      # cobra-head lamp: +x reaches over the road
o.cyl((0, 0, 0), (0, 0, .9), .13, .1, POLE, 8); o.cyl((0, 0, .9), (0, 0, 8.4), .085, .055, POLE, 8); pr = (0, 0, 8.4)
for i in range(1, 6): t = i/5; q = (2.2*t, 0, 8.4+.75*math.sin(t*1.4)); o.cyl(pr, q, .035, .035, POLE, 6); pr = q
o.box((2.5, 0, 9.12), (.72, .28, .13), POLE, None, .04); o.box((2.55, 0, 9.045), (.45, .2, .03), mat((1, .78, .5), .5, SIGN)); done('lamp', o)
YEL = mat((.62, .40, .03), .5); o = Obj(); o.cyl((0, 0, 0), (0, 0, 5.2), .09, .06, POLE, 8); o.cyl((0, 0, 5.0), (4.2, 0, 5.5), .05, .035, POLE, 6)
for p in ((4.0, 0, 5.05), (.22, 0, 3.4)):
    o.box(p, (.3, .3, .95), YEL, None, .02)
    for k, c in enumerate(((1, .06, .03), (.18, .12, .02), (.02, .10, .06))):
        for sy in (-1, 1): o.cyl((p[0], sy*.15, p[2]+.3-k*.3), (p[0], sy*.17, p[2]+.3-k*.3), .1, .1, mat(c, .4, TAIL if k == 0 else MATTE), 10); o.cyl((p[0], sy*.15, p[2]+.3-k*.3), (p[0], sy*.33, p[2]+.31-k*.3), .125, .125, YEL, 10, caps=False)
o.box((2.0, 0, 5.02), (1.2, .03, .28), mat((.015, .16, .07), .5)); done('signal', o)

# ------------------------------------------------------------------ Empire State Building mast (base at 320 m deck, origin at its floor)
LS = mat((.50, .45, .375), .7); AL = mat((.42, .43, .44), .35, METAL); DK = mat((.05, .05, .055), .4, METAL); WG = mat((.05, .05, .055), .08, GLASS); o = Obj()
for i in range(44):       # 86th floor observation deck fence
    pass
o.cyl((0, 0, 10), (0, 0, 13), 6.8, 6.6, LS, 32)
for k in range(16):       # mooring mast: glazed shaft with aluminium fins
    a = k*math.tau/16; o.box((math.cos(a)*4.75, math.sin(a)*4.75, 29), (.55, .5, 33), AL, Matrix.Rotation(a, 4, 'Z'))
o.cyl((0, 0, 12), (0, 0, 46), 4.7, 4.7, WG, 32)
for z in range(13, 46, 3): o.cyl((0, 0, z), (0, 0, z+.7), 4.86, 4.86, AL, 32)
for k in range(4):        # winged buttresses, stepped like the originals
    a = k*math.pi/2+math.pi/4; M = Matrix.Rotation(a, 4, 'Z')
    for i, (r, z0, z1, w) in enumerate(((6.9, 10, 25, 2.6), (6.3, 25, 33, 2.2), (5.8, 33, 40, 1.8), (5.4, 40, 44.5, 1.4))): o.box(M @ Vector((r-1.5, 0, (z0+z1)/2)), (3, w, z1-z0), AL, M, .12); o.box(M @ Vector((r-.03, 0, (z0+z1)/2)), (.12, w*.35, z1-z0-.6), DK, M)
for r, z0, z1, m in ((5.9, 45.5, 46.6, AL), (5.6, 46.6, 49.6, WG), (5.95, 49.6, 50.5, AL), (4.9, 50.5, 53.4, WG), (5.2, 53.4, 54.2, AL), (4.3, 54.2, 56.4, AL)): o.cyl((0, 0, z0), (0, 0, z1), r, r, m, 36)
for k in range(24): a = k*math.tau/24; o.box((math.cos(a)*5.65, math.sin(a)*5.65, 48.1), (.2, .16, 3), AL, Matrix.Rotation(a, 4, 'Z'))
pr = (4.3, 56.4)
for i in range(1, 7): t = i/6*math.pi/2; q = (4.3*math.cos(t)*.92+.3, 56.4+4.6*math.sin(t)); o.cyl((0, 0, pr[1]), (0, 0, q[1]), pr[0], q[0], AL, 32, caps=False); pr = q
o.cyl((0, 0, 60.8), (0, 0, 66), 1.5, 1.3, AL, 20)
for z0, z1, r in ((66, 78, .95), (78, 92, .62), (92, 106, .4), (106, 118, .2), (118, 123.5, .07)): o.cyl((0, 0, z0), (0, 0, z1), r, r*.92, STEEL, 12); o.cyl((0, 0, z0), (0, 0, z0+.35), r*1.7, r*1.7, AL, 14)
for i in range(18):
    z = 67+i*2.1; a = i*1.9; r = 1.25 if z < 78 else .95
    o.box((math.cos(a)*r, math.sin(a)*r, z), (.9, .12, 1.3), GALV, Matrix.Rotation(a, 4, 'Z'))
o.cyl((0, 0, 123.4), (0, 0, 123.9), .22, .22, mat((1, .06, .03), .4, TAIL), 8); done('mast', o)

# ------------------------------------------------------------------ launch balcony: +x is outwards, origin at the wall, floor level
o = Obj(); ST = mat((.33, .30, .255), .85); ST2 = mat((.27, .24, .20), .88); BZ = mat((.13, .105, .07), .5, METAL); LEAFG = mat((.045, .075, .022), .9); WARM = mat((.62, .36, .15), .5, SIGN); TER = mat((.33, .13, .07), .85); PAP = mat((.62, .60, .55), .95)
o.box((1.5, 0, -.17), (3.1, 5.6, .34), ST, None, .03); o.box((1.45, 0, -.42), (2.8, 5.3, .16), ST2, None, .03)
for y in (-2.1, -.7, .7, 2.1):
    for k in range(4): o.box((1.15-k*.24, y, -.60-k*.24), (2.2-k*.5, .34, .26), ST2, None, .03)
for i in range(6):
    for j in range(11): o.box((.27+i*.49, -2.45+j*.49, .004), (.475, .475, .014), ST if (i+j) % 2 else mat((.17, .165, .16), .55))
def rail(a, b):
    a, b = Vector(a), Vector(b); d = b-a; L = d.length; R0 = Matrix.Rotation(math.atan2(d.y, d.x), 4, 'Z'); m = (a+b)/2
    o.box((m.x, m.y, .12), (L, .26, .24), ST, R0, .02); o.box((m.x, m.y, 1.06), (L+.1, .56, .12), ST, R0, .035); o.box((m.x, m.y, .965), (L, .40, .07), ST2, R0, .015)
    n = max(2, round(L/.62))
    for i in range(n):          # bronze sunburst panels
        c = a+d*((i+.5)/n); w = L/n; e = d.normalized()
        for s in (-.5, .5): p = c+e*w*s; o.box((p.x, p.y, .585), (.035, .035, .70), BZ, R0)
        for z in (.27, .90): o.box((c.x, c.y, z), (w, .03, .03), BZ, R0)
        for k in range(-3, 4): t = c+e*(k*w*.145); o.cyl((c.x, c.y, .27), (t.x, t.y, .90-abs(k)*.045), .009, .009, BZ, 6)
        o.cyl((c.x, c.y, .27), (c.x, c.y, .30), .07, .05, BZ, 10)
rail((2.85, -2.45, 0), (2.85, 2.45, 0)); rail((.05, -2.6, 0), (2.75, -2.6, 0)); rail((.05, 2.6, 0), (2.75, 2.6, 0))
for y in (-2.6, 2.6):
    o.box((2.85, y, .62), (.44, .44, 1.24), ST, None, .03); o.box((2.85, y, 1.27), (.54, .54, .09), ST, None, .03); o.cyl((2.85, y, 1.31), (2.85, y, 1.62), .15, .22, TER, 18)
    r9 = random.Random(int(y*10))
    for k in range(230): v = Vector((r9.gauss(0, 1), r9.gauss(0, 1), r9.gauss(0, 1))).normalized()*(.27+r9.random()*.03); o.box((2.85+v.x, y+v.y, 1.83+v.z), (.05, .035, .008), LEAFG, Matrix.Rotation(r9.random()*6, 4, v.orthogonal()) @ Matrix.Rotation(r9.random()*6, 4, 'Z'))
# doors
o.box((.10, 0, 1.55), (.24, 3.0, 3.1), ST, None, .03); o.box((.16, 0, 3.22), (.40, 3.4, .28), ST2, None, .04)
for k in range(5): o.box((.23, 0, 2.72+k*.07), (.06, 1.9-k*.34, .05), BZ)
for s in (-1, 1):
    o.box((.235, s*.46, 1.25), (.05, .86, 2.44), BZ); o.box((.262, s*.46, 1.36), (.012, .66, 1.98), WARM); 
    for z in (.72, 1.36, 2.0): o.box((.272, s*.46, z), (.02, .68, .025), BZ)
    o.box((.272, s*.46, 1.36), (.02, .025, 1.98), BZ); o.cyl((.30, s*.09, 1.15), (.30, s*.09, 1.42), .014, .014, CHR, 8)
    o.box((.30, s*1.27, 2.05), (.12, .15, .42), WARM, None, .02); o.box((.30, s*1.27, 2.29), (.17, .2, .05), BZ); o.box((.30, s*1.27, 1.81), (.17, .2, .05), BZ)
# a cafe table with a stack of paper, a pencil and an earlier attempt
T = Vector((1.75, -1.75, 0)); o.cyl(T, T+Vector((0, 0, .02)), .2, .2, BZ, 20); o.cyl(T, T+Vector((0, 0, .72)), .022, .022, BZ, 10); o.cyl(T+Vector((0, 0, .72)), T+Vector((0, 0, .75)), .34, .34, ST, 32)
for k in range(7): o.box(T+Vector((.05, .04, .753+k*.004)), (.297, .21, .003), PAP, Matrix.Rotation(.5+random.Random(k).uniform(-.12, .12), 4, 'Z'))
o.cyl(T+Vector((-.08, .13, .79)), T+Vector((.08, .17, .79)), .004, .004, mat((.62, .36, .03), .6), 6); o.cyl(T+Vector((-.17, -.12, .75)), T+Vector((-.17, -.12, .84)), .032, .042, PAP, 16)
done('balcony', o)

# ------------------------------------------------------------------ autumn street trees
def tree(name, seed, cards, size, depth, sides, h=9.5):
    R = random.Random(seed); o = Obj(); BK = mat((.13, .10, .075), .95, BARK); LF = mat((1, 1, 1), .7, LEAF); tips = []
    def grow(p, d, r, L, k):
        n = 3 if k < 2 else 2
        for _ in range(n):
            q = p + d*(L/n); d = (d + Vector((R.gauss(0, .13), R.gauss(0, .13), R.gauss(.05, .06)))).normalized(); o.cyl(p, q, r, r*.88, BK, max(3, sides-k), caps=False); p = q; r *= .88
            if k >= 2: tips.append((p.copy(), d.copy()))
        if k >= depth: tips.append((p.copy(), d.copy())); return
        for i in range(3 if k < 2 else R.choice((2, 3))):
            a = R.uniform(0, math.tau) if i == 0 else a + math.tau/3 + R.uniform(-.4, .4); t = d.orthogonal().normalized(); t.rotate(Matrix.Rotation(a, 3, d)); s = R.uniform(.45, .95)
            grow(p, (d + t*s).normalized(), r*.66, L*R.uniform(.62, .82), k+1)
    grow(Vector((0, 0, 0)), Vector((0, 0, 1)), .17, 2.9, 0)
    top = max(t[0].z for t in tips); sc = h/top; c = Vector((0, 0, sum(t[0].z for t in tips)/len(tips)*.92)); i = o.slot(LF)
    for k in range(cards):
        p, d = R.choice(tips); p = p + Vector((R.gauss(0, .3), R.gauss(0, .3), R.gauss(0, .24))); nn = ((p-c).normalized() + Vector((R.gauss(0, .55), R.gauss(0, .55), R.gauss(.2, .5)))).normalized(); x = nn.orthogonal().normalized(); x.rotate(Matrix.Rotation(R.uniform(0, 6.28), 3, nn)); y = nn.cross(x); s = size*R.uniform(.7, 1.25)
        V = [o.bm.verts.new(p + x*sx*s + y*sy*s + nn*(-.18*s if sx*sy > 0 else .1*s)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; f = o.bm.faces.new(V); f.material_index = i; f.smooth = True; u, v = R.randrange(2)*.5, R.randrange(2)*.5
        for l, (a, b) in zip(f.loops, ((0, 0), (.5, 0), (.5, .5), (0, .5))): l[o.uv].uv = (u+a, v+b)
    bmesh.ops.scale(o.bm, vec=(sc, sc, sc), verts=o.bm.verts)
    n = len(blob); done(name, o); q = OUT[name]          # canopy normals point away from the crown centre: reads as volume, not cards
    P = np.frombuffer(bytes(blob[q['pos'][0]:q['pos'][0]+q['pos'][1]*4]), np.float32).reshape(-1, 3); M = np.frombuffer(bytes(blob[q['mat'][0]:q['mat'][0]+q['mat'][1]*4]), np.float32).reshape(-1, 2); N = np.frombuffer(bytes(blob[q['nor'][0]:q['nor'][0]+q['nor'][1]*4]), np.float32).reshape(-1, 3).copy()
    cc = np.array([c.x, c.z, -c.y])*sc; v = P-cc; v /= np.linalg.norm(v, axis=1, keepdims=True)+1e-6; L = M[:, 0] == LEAF; m = v*.8+N*np.sign((N*v).sum(1, keepdims=True))*.35; m /= np.linalg.norm(m, axis=1, keepdims=True); N[L] = m[L]; blob[q['nor'][0]:q['nor'][0]+q['nor'][1]*4] = N.astype(np.float32).tobytes()
for i in range(3): tree(f'tree{i}', 11+i*7, 620, .52, 4, 6)
for i in range(3): tree(f'treefar{i}', 11+i*7, 130, .92, 2, 3)
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'world')
open(os.path.join(root, 'models.bin'), 'wb').write(blob); json.dump(OUT, open(os.path.join(root, 'models.json'), 'w'), separators=(',', ':')); print('models', len(blob)/1e6, 'MB')
