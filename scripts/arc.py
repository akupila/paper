"""Arc de Triomphe. Architecture to the real dimensions (49.5 x 44.8 x 22.2 m; vaults 29.19 x 14.62 and 18.68 x 8.44 m); the sculpture is posed from simple bodies
and fused by a voxel remesh, which gives it the soft, weathered look of carved limestone. Called from build_landmarks.py.
Axes: x along the wide faces, -y towards the Champs-Elysees, +y towards the Avenue de la Grande Armee, z up.
preview: $BLENDER --background --python scripts/arc.py -- preview out.png"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blendkit import *
from mathutils import noise
from mathutils.bvhtree import BVHTree
HX, HY = 22.41, 11.105      # half width and depth of the body
AW, AS, BW, BS = 7.31, 21.88, 4.22, 14.46      # half widths and spring lines of the great vault and the side vaults
STN = mat((.50, .445, .345), .86, FLOOD); STD = mat((.43, .38, .295), .88, FLOOD); CUT = mat((.50, .445, .35), .88, CARVED); SHADE = mat((.30, .262, .20), .9, CARVED); LEAD = mat((.24, .25, .25), .7); IRON = mat((.05, .05, .05), .5); BRZ = mat((.16, .11, .055), .45, METAL); FIRE = mat((1, .42, .10), .5, SIGN)

class Fast(Obj):
    """Writes round bodies straight into the mesh: a bmesh operator scans everything built so far on every call, which takes minutes with this many parts."""
    def cyl(s, a, b, r0, r1, m, n=12, caps=True, smooth=True):
        a, b = Vector(a), Vector(b); q = (b-a).to_track_quat('Z', 'Y'); r1 = max(r1, .0005); i_ = s.slot(m); new = s.bm.verts.new
        R = [[new(c+q @ Vector((r*math.cos(math.tau*i/n), r*math.sin(math.tau*i/n), 0))) for i in range(n)] for c, r in ((a, r0), (b, r1))]
        for i in range(n): f = s.bm.faces.new((R[0][i], R[0][(i+1) % n], R[1][(i+1) % n], R[1][i])); f.material_index = i_; f.smooth = smooth
        if caps:
            for c in (R[0][::-1], R[1]): s.bm.faces.new(c).material_index = i_

# ---------------------------------------------------------------- mouldings
def sweep(o, path, prof, m, closed=False, smooth=False):
    """Runs a profile [(out, z), ...] along a path in plan; `out` points to the right of the direction of travel, corners are mitred."""
    n = len(path); P = [Vector(p) for p in path]; rings = []
    for i, p in enumerate(P):
        a = P[i-1] if closed or i else None; b = P[(i+1) % n] if closed or i < n-1 else None; N = []
        for u, v in ((a, p), (p, b)):
            if u is not None and v is not None: d = (v-u).normalized(); N.append(Vector((d.y, -d.x)))
        w = sum(N, Vector((0, 0))); w = w/w.length_squared*len(N) if len(N) > 1 else N[0]
        rings.append([o.bm.verts.new((p.x+w.x*u, p.y+w.y*u, z)) for u, z in prof])
    i_ = o.slot(m)
    for i in range(n if closed else n-1):
        A, B = rings[i], rings[(i+1) % n]
        for j in range(len(prof)-1): f = o.bm.faces.new((A[j], B[j], B[j+1], A[j+1])); f.material_index = i_; f.smooth = smooth
RECT = lambda hx, hy, cx=0, cy=0: [(cx-hx, cy-hy), (cx-hx, cy+hy), (cx+hx, cy+hy), (cx+hx, cy-hy)]      # clockwise seen from above, so that `right` is outwards... see check() below
def bead(z, r, out, n=5): return [(out+r*math.sin(math.pi*i/n), z-r*math.cos(math.pi*i/n)) for i in range(n+1)]
def cove(o0, z0, o1, z1, n=5): return [(o0+(o1-o0)*(1-math.cos(math.pi/2*i/n)), z0+(z1-z0)*math.sin(math.pi/2*i/n)) for i in range(n+1)]
def quadblock(o, M, u0, u1, z0, z1, d0, d1, m):
    """Block on a face: u along it, d out of it. No back: it stands against the wall."""
    V = [o.bm.verts.new(M @ Vector((u, d, z))) for d in (d0, d1) for u, z in ((u0, z0), (u1, z0), (u1, z1), (u0, z1))]; i = o.slot(m)
    for q in ((4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)): o.bm.faces.new([V[k] for k in q]).material_index = i
FACE = {'S': (math.pi, HY), 'N': (0, HY), 'E': (-math.pi/2, HX), 'W': (math.pi/2, HX)}      # S looks down the Champs-Elysees
def face(k, u=0, z=0, d=0): a, r = FACE[k]; return Matrix.Rotation(a, 4, 'Z') @ Matrix.Translation((u, r+d, z))
HALF = {'S': HX, 'N': HX, 'E': HY, 'W': HY}

def body(o, seg):
    """The block with both vaults cut through it."""
    def solid(name, prism):
        bm = bmesh.new(); prism(bm); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob); return ob
    def tunnel(w, spring, L, along):
        pts = [(-w, -5), (w, -5)] + [(w*math.cos(t), spring+w*math.sin(t)) for t in (math.pi*i/seg for i in range(seg+1))]
        def f(bm):
            R = [[bm.verts.new((s*L, u, z) if along == 'x' else (u, s*L, z)) for u, z in pts] for s in (-1, 1)]; n = len(pts); bm.faces.new(R[0]); bm.faces.new(R[1][::-1])
            for i in range(n): bm.faces.new((R[0][i], R[0][(i+1) % n], R[1][(i+1) % n], R[1][i]))
        return f
    def block(bm): r = bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation((0, 0, 23.5)) @ Matrix.Diagonal((HX*2, HY*2, 47, 1)))
    b = solid('body', block); cut = [solid('great', tunnel(AW, AS, 20, 'y')), solid('side', tunnel(BW, BS, 40, 'x'))]
    for c in cut: q = b.modifiers.new('c', 'BOOLEAN'); q.object = c; q.operation = 'DIFFERENCE'; q.solver = 'EXACT'
    ev = b.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); tmp = bmesh.new(); tmp.from_mesh(me); V = {v: o.bm.verts.new(v.co) for v in tmp.verts}; i = o.slot(STN)
    for f in tmp.faces:
        c = f.calc_center_median(); vault = abs(f.normal.z) > .02 and c.z < 40
        try: g = o.bm.faces.new([V[v] for v in f.verts])
        except ValueError: continue
        g.material_index = i; g.smooth = vault
    tmp.free(); ev.to_mesh_clear()
    for x in (b, *cut): bpy.data.objects.remove(x)

def archivolt(o, M, w, spring, seg, prof, m):
    """Moulding around the head of a vault: profile [(outwards from the opening, out of the wall), ...]"""
    R = [[o.bm.verts.new(M @ Vector(((w+r)*math.cos(t), d, spring+(w+r)*math.sin(t)))) for r, d in prof] for t in (math.pi*i/seg for i in range(seg+1))]; i_ = o.slot(m)
    for a, b in zip(R, R[1:]):
        for j in range(len(prof)-1): f = o.bm.faces.new((a[j], b[j], b[j+1], a[j+1])); f.material_index = i_; f.smooth = False

def coffers(o, along, w, spring, a0, a1, nl, na, fine):
    """Ribs across and along a vault between a0 and a1, leaving square coffers, each with a rosette."""
    t0 = .16; at = lambda s, t, r: Vector((s, r*math.cos(t), spring+r*math.sin(t))) if along == 'x' else Vector((r*math.cos(t), s, spring+r*math.sin(t))); d = .22; i_ = o.slot(STD); seg = 36 if fine else 12
    def rib(P):       # P: list of cross sections (4 points: wall, lip, lip, wall)
        V = [[o.bm.verts.new(p) for p in q] for q in P]
        for a, b in zip(V, V[1:]):
            for j in range(3): f = o.bm.faces.new((a[j], b[j], b[j+1], a[j+1])); f.material_index = i_
    L = a1-a0; hw = min(.2, L/nl*.13)
    for k in range(nl+1): s = a0+L*k/nl; rib([[at(s-hw, t, w), at(s-hw, t, w-d), at(s+hw, t, w-d), at(s+hw, t, w)] for t in (math.pi*i/seg for i in range(seg+1))])
    span = math.pi-2*t0; ha = hw/w
    for k in range(na+1): t = t0+span*k/na; rib([[at(s, t-ha, w), at(s, t-ha, w-d), at(s, t+ha, w-d), at(s, t+ha, w)] for s in (a0, a1)])
    if not fine: return
    for k in range(nl):
        for j in range(na):
            s, t = a0+L*(k+.5)/nl, t0+span*(j+.5)/na; c = at(s, t, w); n = (at(s, t, w-1)-c).normalized(); r = min(L/nl, span*w/na)*.29; u = Vector((1, 0, 0)) if along == 'x' else Vector((0, 1, 0)); v = n.cross(u)
            top = o.bm.verts.new(c+n*.26); ring = [o.bm.verts.new(c+(u*math.cos(q)+v*math.sin(q))*r*(1 if h % 2 else .66)+n*.07) for h, q in enumerate(math.tau*h/12 for h in range(12))]
            for h in range(12): f = o.bm.faces.new((top, ring[h], ring[(h+1) % 12])); f.material_index = o.slot(CUT)

# ---------------------------------------------------------------- sculpture
def _ball(): b = bmesh.new(); bmesh.ops.create_icosphere(b, subdivisions=2, radius=1); return [v.co.copy() for v in b.verts], [[v.index for v in f.verts] for f in b.faces]
BALL = _ball()
class Clay(Fast):
    """Closed solids to be fused. Local axes: x along the wall, y out of it, z up."""
    def ball(s, c, r, rot=None): r = (r, r, r) if isinstance(r, (int, float)) else r; M = Matrix.Translation(c) @ (rot or Matrix()) @ Matrix.Diagonal((*r, 1)); V = [s.bm.verts.new(M @ p) for p in BALL[0]]; [s.bm.faces.new([V[i] for i in f]) for f in BALL[1]]
    def limb(s, a, b, r0, r1):
        a, b = Vector(a), Vector(b)
        if (b-a).length < 1e-4: return
        s.cyl(a, b, r0, r1, CUT, 9); s.ball(a, r0); s.ball(b, r1)
    def rope(s, P, r0, r1):
        n = len(P)-1
        for i in range(n): s.limb(P[i], P[i+1], r0+(r1-r0)*i/n, r0+(r1-r0)*(i+1)/n)
def bent(a, b, l1, l2, hint):
    """Elbow or knee between a and b."""
    d = b-a; L = min(d.length, (l1+l2)*.995); e = d.normalized(); x = (l1*l1-l2*l2+L*L)/(2*L); h = math.sqrt(max(0, l1*l1-x*x)); q = hint-e*hint.dot(e); q = q.normalized() if q.length > 1e-4 else Vector((0, 0, 0)); return a+e*x+q*h, a+e*L

def figure(c, at, S, hands=((-.2, .05, .0), (.2, .05, .0)), feet=((-.08, .05, -.48), (.08, 0, -.48)), lean=(0, 0), turn=0, robe=0, wings=0, helm=0, cloak=0, hold=None, seed=0, look=0, sweepx=0):
    """A person S tall with the pelvis at `at`. Hands and feet are targets in body lengths from the pelvis; pairs run left to right as seen from outside."""
    k = random.Random(seed); up = Vector((lean[0], lean[1], 1)).normalized(); R = Matrix.Rotation(turn, 3, 'Z'); rt = (R @ Vector((1, 0, 0))); rt = (rt-up*rt.dot(up)).normalized(); fw = up.cross(rt); O = Vector(at)
    B = lambda x, y, z: O+(rt*x+fw*y+up*z)*S; F = lambda p: O+Vector(p)*S; Q = Matrix((rt, fw, up)).transposed().to_4x4()
    c.ball(B(0, -.004, .0), (.098*S, .076*S, .080*S), Q); c.limb(B(0, .004, .05), B(0, .008, .16), .078*S, .092*S); c.ball(B(0, .008, .225), (.128*S, .084*S, .100*S), Q)
    for s in (-1, 1): c.ball(B(s*.052, .066, .238), (.052*S, .032*S, .042*S), Q); c.ball(B(s*.07, -.01, .30), (.062*S, .046*S, .034*S), Q)                 # chest and shoulders
    c.limb(B(0, 0, .29), B(look*.01, .012, .36), .046*S, .042*S); hd = B(look*.022, .026, .415); c.ball(hd, (.056*S, .066*S, .076*S), Q)
    fx = B(look*.052, .072, .405); c.ball(fx, .024*S); c.ball(B(look*.050, .086, .412), .013*S); c.ball(B(look*.044, .070, .366), .024*S); c.ball(B(look*.044, .074, .436), (.040*S, .018*S, .012*S), Q)      # face, nose, chin, brow
    if helm: c.ball(B(0, .012, .452), (.072*S, .084*S, .054*S), Q); c.rope([B(look*.03, .10, .475), B(0, .06, .525), B(0, -.02, .535), B(0, -.08, .49), B(0, -.10, .42)], .022*S, .020*S)
    elif robe: c.ball(B(0, -.012, .445), (.068*S, .076*S, .062*S), Q); c.ball(B(-look*.03, -.075, .43), .036*S); c.rope([B(-.05, .02, .44), B(-.055, -.01, .38)], .024*S, .020*S); c.rope([B(.05, .02, .44), B(.055, -.01, .38)], .024*S, .020*S)      # hair in a knot
    else: c.ball(B(0, -.006, .445), (.066*S, .074*S, .064*S), Q)
    for s, h, f in ((-1, hands[0], feet[0]), (1, hands[1], feet[1])):
        sh = B(s*.128, 0, .292); el, ha = bent(sh, F(h), .165*S, .155*S, Vector((s*.5, -.2, -1))); c.ball(sh, .056*S); c.limb(sh, el, .050*S, .037*S); c.ball(sh.lerp(el, .5)+fw*.012*S, .045*S); c.limb(el, el.lerp(ha, .35), .038*S, .040*S); c.limb(el.lerp(ha, .35), ha, .040*S, .024*S); c.ball(ha, (.028*S, .034*S, .034*S))
        hp = B(s*.054, 0, -.02); kn, an = bent(hp, F(f), .245*S, .235*S, Vector((s*.25, 1, .1))); c.limb(hp, hp.lerp(kn, .4), .076*S, .070*S); c.limb(hp.lerp(kn, .4), kn, .070*S, .046*S); c.ball(kn+fw*.012*S, .046*S); c.limb(kn, kn.lerp(an, .35), .045*S, .053*S); c.limb(kn.lerp(an, .35), an, .053*S, .029*S); c.limb(an, an+Vector((s*.02, .095, -.012))*S, .031*S, .022*S)
        if robe == 2:       # thin cloth blown against a striding leg
            for i in range(9):
                a = i/9*math.tau; q = Vector((math.cos(a), math.sin(a)*.9, 0)); c.rope([B(q.x*.09, q.y*.07, .04), hp.lerp(kn, .5)+q*.072*S, kn+q*.066*S, kn.lerp(an, .5)+(q*.075+Vector((sweepx*.18, 0, 0)))*S, an+(q*.085+Vector((sweepx*.4, 0, .03+.02*math.sin(i*2))))*S], .022*S, .027*S)
        if hold and hold[0] == s:
            d = Vector(hold[1]).normalized(); a, b = hold[2:4]; c.limb(ha-d*a*S, ha+d*b*S, .017*S, .015*S)
            if len(hold) > 4 and hold[4] == 'trumpet': c.limb(ha+d*b*S, ha+d*(b+.07)*S, .016*S, .046*S)
            if len(hold) > 4 and hold[4] == 'flag':
                tp = ha+d*b*S; sd = Vector((-s, 0, .1))
                for i in range(9): q = tp-d*i*.042*S; c.rope([q, q+sd*.13*S+Vector((0, .03*math.sin(i*1.3), -.03))*S, q+sd*.27*S+Vector((0, -.02*math.sin(i*1.3), -.09))*S], .025*S, .020*S)
    def swirl(n, a, b, L, z0, z1):      # cloth streaming away: a fan of folds that widens and flutters
        for i in range(n): t = i/(n-1); q = B(a, b, z0+(z1-z0)*t*.35); e = Vector((L, 0, z0-.05+(z1-z0)*t)); c.rope([q, O+(Vector((a, b, 0))*.5+e*.5+Vector((0, .05*math.sin(i*1.9), .05)))*S, O+(e+Vector((.03*math.sin(i*2.3), .05*math.cos(i*1.7), 0)))*S], .030*S, .030*S)
    if robe == 1:       # a long robe: straight folds of uneven depth from the girdle to the floor
        hem = (F(feet[0])+F(feet[1]))/2; hem.z = min(F(feet[0]).z, F(feet[1]).z)+.02*S; w = min(.20, .13+abs(feet[0][0]-feet[1][0])*.22); n = 21; c.limb(B(0, 0, -.03), hem+Vector((0, 0, .12*S)), .098*S, w*.60*S)
        for i in range(n):
            a = -.5+(math.pi+1.0)*i/(n-1); ca, sa = math.cos(a), math.sin(a); dp = (1.0, .80, .93)[i % 3]; wob = k.uniform(-.012, .012); top = B(ca*.094, sa*.074, .07); e = hem+Vector((ca*w*dp+sweepx*.5+wob, sa*w*.72*dp, k.uniform(-.01, .02)))*S; md = top.lerp(e, .45)+Vector((ca*.028*dp+sweepx*.08, sa*.040*dp, 0))*S; c.rope([top, md, e], .018*S, .030*S)
    if robe:
        for i in range(6): c.rope([B(-.115, .045, .275-i*.032), B(-.03, .098, .205-i*.035), B(.105, .050, .10-i*.026)], .014*S, .014*S)       # across the breast
        c.rope([B(-.098, .03, .055), B(0, .086, .045), B(.098, .03, .055)], .020*S, .020*S)
        if sweepx: swirl(8, math.copysign(.06, sweepx), -.02, sweepx*1.5, .02, -.36)
    if cloak: swirl(8, cloak*.08, -.05, cloak*.30, .26, -.30)
    if wings:           # overlapping rows of feathers on a raised arm bone
        for s in (-1, 1):
            r0, el, wr = B(s*.06, -.06, .27), B(s*.19, -.09, .27+.20*wings), B(s*.34, -.08, .27+.36*wings); c.rope([r0, el, wr], .048*S, .034*S); bone = lambda t: r0.lerp(el, t*2) if t < .5 else el.lerp(wr, t*2-1)
            for row, L, w, m in ((0, .46, .034, 17), (1, .28, .032, 14), (2, .15, .030, 12)):
                for i in range(m):
                    t = i/(m-1); a = -1.50+t**1.5*(1.05+.75*wings); d = (rt*s*math.cos(a)+up*math.sin(a)).normalized(); L_ = L*(.66+.40*math.sin(t*2.3))*S; side = fw.cross(d); M = Matrix((side, fw, d)).transposed().to_4x4(); c.ball(bone(t)+d*L_*.5+fw*(.012*(i % 2)+.024*row)*S, (w*S, .020*S, L_*.56), M)
def horse(c, at, S, d=1, gait=0):
    """Side view, S = length of the body; d = direction it faces."""
    O = Vector(at); P = lambda x, y, z: O+Vector((x*d, y, z))*S
    c.ball(P(0, 0, 0), (.50*S, .17*S, .20*S)); c.ball(P(.36, 0, .04), (.20*S, .17*S, .22*S)); c.ball(P(-.36, 0, .05), (.21*S, .18*S, .21*S)); c.rope([P(.42, 0, .10), P(.60, 0, .34), P(.68, 0, .50)], .15*S, .09*S); c.rope([P(.68, 0, .52), P(.84, 0, .44), P(.94, 0, .33)], .085*S, .045*S)
    for s in (-1, 1): c.limb(P(.66, s*.04, .58), P(.67, s*.045, .68), .025*S, .01*S)
    for i in range(5): c.limb(P(.40+i*.055, 0, .22+i*.09), P(.33+i*.05, 0, .12+i*.09), .03*S, .02*S)
    g = gait
    for x, y, fx, kz in ((.36, .10, .62+g, .35), (.34, -.10, .30-g, 0), (-.40, .10, -.52-g, 0), (-.36, -.10, -.18+g, .12)): k = P(x+(fx-x)*.55, y, -.40+kz*.3); c.limb(P(x, y, -.08), k, .10*S, .05*S); c.limb(k, P(fx, y, -.80+kz*.5), .045*S, .035*S); c.ball(P(fx+.03, y, -.82+kz*.5), .05*S)
    c.rope([P(-.55, 0, .12), P(-.70, 0, -.05), P(-.74, 0, -.36)], .05*S, .03*S)

BAKED = {}
def fuse(key, build, voxel, wall=True, rough=.02):
    """Melts the clay into one skin and returns it as a datablock with a `dirt` value per vertex: how enclosed the spot is, where rain does not wash and soot stays."""
    if key in BAKED: return BAKED[key]
    c = Clay(); build(c); bmesh.ops.recalc_face_normals(c.bm, faces=c.bm.faces); me = bpy.data.meshes.new(key); c.bm.to_mesh(me); c.bm.free(); ob = bpy.data.objects.new(key, me); bpy.context.collection.objects.link(ob)
    r = ob.modifiers.new('r', 'REMESH'); r.mode = 'VOXEL'; r.voxel_size = voxel; s = ob.modifiers.new('s', 'SMOOTH'); s.factor = .5; s.iterations = 3
    out = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(ob)
    V = np.empty(len(out.vertices)*3, np.float32); out.vertices.foreach_get('co', V); V = V.reshape(-1, 3)
    for i, v in enumerate(out.vertices): v.co = v.co+v.normal*noise.noise(Vector(V[i])/voxel*.16)*rough
    print('sculpted', key, len(out.vertices)); BAKED[key] = out; return out
def place(o, me, tris, Ms, reach=1.1, wallz=None, tint=CUT):
    """Reduces a sculpture to about `tris` triangles and sets a copy at every matrix."""
    ob = bpy.data.objects.new('p', me); bpy.context.collection.objects.link(ob); d = ob.modifiers.new('d', 'DECIMATE'); d.ratio = min(1, tris/max(1, sum(len(p.vertices)-2 for p in me.polygons)))
    m = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(ob); lay = o.bm.verts.layers.float.get('dirt') or o.bm.verts.layers.float.new('dirt')
    b = bmesh.new(); b.from_mesh(m); T = BVHTree.FromBMesh(b); b.verts.ensure_lookup_table(); b.normal_update(); R = random.Random(1); dirs = []
    while len(dirs) < 28:
        v = Vector((R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(-1, 1)))
        if .1 < v.length < 1: dirs.append(v.normalized())
    dirt = []
    for v in b.verts:
        hit = 0; tot = 0; p = v.co+v.normal*.03
        for q in dirs:
            w = q.dot(v.normal)
            if w <= .08: continue
            tot += w; h = T.ray_cast(p, q, reach)
            if h[0] is not None: hit += w*(1-h[3]/reach*.6)
            elif q.y < 0 and p.y+q.y*reach < 0: hit += w*.6         # the wall behind
        dirt.append(min(1, hit/max(tot, 1e-3))*.9)
    i_ = o.slot(tint)
    for M in Ms:
        W = []
        for v, q in zip(b.verts, dirt): x = o.bm.verts.new(M @ v.co); x[lay] = q; W.append(x)
        for f in b.faces:
            try: g = o.bm.faces.new([W[v.index] for v in f.verts])
            except ValueError: continue         # reduction can fold two faces onto each other
            g.material_index = i_; g.smooth = True
    b.free()

def rock(c, w, h, d, seed):
    k = random.Random(seed)
    for i in range(16): c.ball((k.uniform(-w, w), k.uniform(0, d*.7), k.uniform(-.1, h)), (k.uniform(.5, 1.1), k.uniform(.4, .8), k.uniform(.25, .6)))
def backdrop(c, w, h, seed, n=8):
    """The uncut mass behind a group: hanging flags and cloth, lances rising out of it."""
    k = random.Random(seed); c.box((0, -.25, h*.34), (w*1.7, .9, h*.68), CUT)
    for i in range(11): x = -w*.82+1.64*w*i/10; t = h*(.70+.20*math.sin(i*1.7+seed)*(1-abs(x)/w*.5)); c.limb((x, .05, .5), (x+k.uniform(-.2, .2), .05, t), .50, .36)
    for i in range(30): x = k.uniform(-w*.86, w*.86); z = k.uniform(h*.25, h*.78); b = k.uniform(-.5, .5); c.rope([(x, .35, z+1.3), (x+b*.4, .58, z+.5), (x+b, .50, z-.9)], .13, .10)
    for i in range(n): x = -w*.8+1.6*w*i/(n-1); t = k.uniform(-.09, .09); c.limb((x, .35, 2), (x+t*h, .40, h*k.uniform(.84, 1.0)), .085, .065)
def marseillaise(c):        # Rude: the winged genius of Liberty calls the volunteers forward
    backdrop(c, 3.4, 9.2, 3); rock(c, 3.4, .5, 1.6, 1)
    figure(c, (.35, 1.05, 8.1), 6.6, hands=((-.36, .12, .60), (.42, .16, .16)), feet=((-.34, .10, -.34), (.30, .02, -.40)), lean=(-.20, .12), wings=1.0, helm=1, robe=2, sweepx=.24, hold=(1, (.95, .2, -.25), .04, .34), look=1, seed=1)
    figure(c, (.35, 1.45, 3.35), 6.1, hands=((-.26, .16, .56), (.30, .14, .05)), feet=((-.20, .16, -.50), (.16, -.02, -.50)), lean=(-.06, .05), helm=0, cloak=1, look=-1, seed=2)
    figure(c, (-1.30, 1.45, 2.75), 5.1, hands=((-.14, .14, .10), (.22, .10, .22)), feet=((-.14, .14, -.50), (.10, 0, -.50)), lean=(.06, .02), look=1, seed=3)
    figure(c, (-2.65, 1.0, 3.0), 5.7, hands=((-.12, .16, .30), (.16, .16, .18)), feet=((-.12, .05, -.50), (.12, .12, -.50)), lean=(.10, .04), helm=1, cloak=-1, hold=(-1, (-.05, 0, 1), .5, .55), seed=4)
    figure(c, (2.15, 1.25, 3.1), 5.8, hands=((-.18, .16, .20), (.20, .12, -.05)), feet=((-.14, .14, -.50), (.18, 0, -.50)), lean=(-.10, .03), helm=1, hold=(1, (.1, .1, 1), .35, .5), seed=5)
    figure(c, (3.0, .85, 3.0), 5.4, hands=((-.16, .12, .24), (.12, .10, .36)), lean=(-.08, .02), robe=1, seed=6)
    figure(c, (-2.0, 1.75, 1.35), 4.6, hands=((-.26, .16, .12), (.14, .20, .20)), feet=((-.30, .08, -.24), (.20, .14, -.24)), lean=(-.12, .10), helm=1, seed=7)
    c.ball((3.0, 1.55, 1.7), (.95, .22, .95)); c.ball((-3.1, 1.6, 1.4), (.75, .2, .85))      # shields
def triumph(c):             # Cortot: Napoleon crowned by Victory, Fame above
    backdrop(c, 3.3, 9.0, 5); rock(c, 3.3, .45, 1.5, 2)
    figure(c, (.0, .95, 9.0), 5.6, hands=((-.30, .16, .36), (.26, .14, .30)), feet=((-.34, .04, -.28), (-.16, .02, -.38)), lean=(.22, .08), wings=.8, robe=2, sweepx=-.26, hold=(-1, (-.9, .1, .35), .02, .30, 'trumpet'), seed=11)
    figure(c, (.0, 1.45, 3.45), 6.4, hands=((-.18, .16, .14), (.20, .12, .02)), feet=((-.10, .10, -.50), (.12, 0, -.50)), robe=1, cloak=1, seed=12)
    figure(c, (-2.05, 1.15, 3.35), 6.0, hands=((-.20, .10, .0), (.30, .14, .52)), feet=((-.12, .06, -.50), (.12, .05, -.50)), lean=(.08, .03), wings=.45, robe=1, seed=13)
    figure(c, (2.25, 1.1, 3.1), 5.7, hands=((-.14, .18, .18), (.14, .18, .26)), lean=(-.05, .03), robe=1, seed=14); c.box((2.1, 1.75, 4.2), (1.3, .25, 1.9), CUT, Matrix.Rotation(-.2, 4, 'X'))
    figure(c, (-1.35, 1.75, 1.3), 4.4, hands=((-.10, .20, .16), (.20, .20, .22)), feet=((-.24, .10, -.24), (.20, .14, -.24)), lean=(.16, .12), robe=1, seed=15)
    figure(c, (3.1, .8, 2.2), 4.6, hands=((-.2, .1, -.05), (.1, .1, -.05)), lean=(-.1, .05), seed=16)
def resistance(c):          # Etex: the soldier between his kneeling father and his wife and child, the spirit of the future above
    backdrop(c, 3.2, 8.8, 7); rock(c, 3.3, .5, 1.5, 3)
    figure(c, (-.2, .95, 8.9), 5.8, hands=((-.36, .12, .46), (.34, .16, .44)), feet=((-.16, .10, -.42), (.24, 0, -.36)), lean=(.10, .10), wings=.95, cloak=1, hold=(1, (.5, .2, .8), .1, .35), seed=21)
    figure(c, (.0, 1.45, 3.5), 6.6, hands=((-.30, .14, .10), (.26, .18, .12)), feet=((-.20, .12, -.50), (.18, 0, -.50)), lean=(0, .04), hold=(1, (.3, .3, 1), .12, .42), seed=22)
    figure(c, (-1.95, 1.4, 1.9), 5.2, hands=((.04, .20, .26), (.26, .16, .30)), feet=((-.28, .06, -.30), (.16, .16, -.30)), lean=(.16, .08), robe=1, seed=23)
    figure(c, (2.1, 1.15, 3.0), 5.7, hands=((-.16, .18, .26), (.10, .20, .20)), lean=(-.10, .05), robe=1, seed=24); figure(c, (1.85, 1.7, 4.3), 2.5, feet=((-.1, .1, -.36), (.1, .1, -.36)), seed=25)
    horse(c, (-2.3, .35, 5.3), 2.6, -1)
def peace(c):               # Etex: Minerva behind the man who sheathes his sword, the ox back in the furrow
    backdrop(c, 3.2, 8.6, 9); rock(c, 3.3, .5, 1.5, 4)
    figure(c, (.0, .85, 7.5), 6.6, hands=((-.34, .14, .22), (.30, .14, .10)), feet=((-.10, .06, -.50), (.12, .02, -.50)), helm=1, robe=1, hold=(-1, (.02, 0, 1), .75, .32), seed=31); c.ball((2.3, 1.0, 7.2), (1.05, .25, 1.25))
    figure(c, (.1, 1.5, 3.3), 6.2, hands=((-.10, .20, .08), (.16, .20, .16)), feet=((-.16, .10, -.50), (.16, .04, -.50)), hold=(1, (-.75, .1, -.55), .1, .36), helm=1, cloak=-1, seed=32)
    figure(c, (-2.15, 1.3, 2.4), 5.2, hands=((.02, .22, .18), (.20, .20, .16)), feet=((-.16, .22, -.42), (.12, .24, -.42)), robe=1, lean=(.04, .04), seed=33); figure(c, (-1.75, 1.8, 3.1), 2.4, feet=((-.1, .16, -.3), (.1, .16, -.3)), seed=34)
    figure(c, (3.0, .8, 3.0), 5.5, hands=((-.26, .16, -.10), (.10, .16, -.05)), lean=(-.12, .06), seed=35); horse(c, (2.2, 1.35, 1.75), 2.5, -1, .06)

def victory(c):             # spandrel: a flying Fame with trumpet and wreath, head towards the keystone
    figure(c, (0, .12, 0), 5.2, hands=((-.20, .10, .26), (.36, .10, .44)), feet=((-.30, .04, -.40), (-.18, .04, -.46)), lean=(.62, .05), robe=1, wings=.35, hold=(1, (.8, .1, .5), .04, .24, 'trumpet'), seed=41)
def marcher(i):
    def f(c):
        k = random.Random(50+i); s = 1 if i % 2 else -1; g = k.uniform(.08, .16)
        if i in (2, 6): horse(c, (0, 0, 1.18), 1.35, 1, .05*(i-4)/2); figure(c, (-.02, .0, 1.5), 1.35, hands=((-.05, .2, .1), (.24, .1, .28)), feet=((-.02, .22, -.36), (.06, .22, -.36)), helm=1, hold=(1, (.2, 0, 1), .2, .35), seed=i, cloak=-1); return
        kw = [dict(hold=(1, (.12, 0, 1), .35, .5)), dict(robe=1), {}, dict(hold=(-1, (-.1, 0, 1), .4, .52, 'flag')), dict(robe=1, wings=0), dict(cloak=-1, hold=(1, (.5, 0, .8), .1, .4)), {}, dict(helm=1, cloak=1)][i]
        figure(c, (0, 0, .99), 2.0, hands=((-.2, .1, k.uniform(-.05, .3)), (.2, .1, k.uniform(0, .4))), feet=((-g, .03, -.49), (g, .02, -.49)), lean=(.05*s, 0), seed=i, look=s, **kw)
    return f
def battle(seed, w, h):     # a crowded relief: a leader in the middle, riders, fallen men, standards
    def f(c):
        k = random.Random(seed); c.box((0, -.2, h/2), (w, .44, h), CUT)
        for i in range(8): x = -w*.45+w*.9*i/7; c.limb((x, .1, h*.45), (x+k.uniform(-.5, .5), .12, h*.96), .055, .045)
        for i in range(int(w*.95)): figure(c, (-w*.46+w*.92*(i+.5)/int(w*.95), .10, h*.54+k.uniform(-.15, .25)), h*.62, hands=((-.22, .1, k.uniform(-.05, .45)), (.22, .1, k.uniform(-.05, .5))), lean=(k.uniform(-.12, .12), .02), helm=k.random() < .5, hold=(k.choice((-1, 1)), (k.uniform(-.5, .5), 0, 1), .2, .4), seed=seed+i)
        for x, d in ((-w*.27, 1), (w*.30, -1)): horse(c, (x, .42, h*.40), h*.46, d, .08); figure(c, (x, .52, h*.62), h*.50, hands=((-.2, .12, .14), (.24, .12, .42)), feet=((-.06, .2, -.34), (.08, .2, -.34)), helm=1, cloak=-d, hold=(1, (.5, 0, .7), .05, .35), seed=seed+60)
        figure(c, (0, .55, h*.50), h*.76, hands=((-.26, .12, .20), (.30, .14, .42)), feet=((-.16, .08, -.50), (.14, .02, -.50)), cloak=1, hold=(1, (.5, .1, .8), .05, .34), seed=seed+70)
        for x in (-w*.38, -.9, w*.16, w*.42): figure(c, (x, .50, h*.12), h*.55, hands=((-.3, .1, .05), (.2, .1, .3)), feet=((-.42, .06, -.10), (-.30, .1, -.06)), lean=(.9, 0), seed=seed+80)
    return f

# ---------------------------------------------------------------- the monument
def arc(name, fine):
    o = Fast(); o.bm.verts.layers.float.new('dirt'); seg = 56 if fine else 20; body(o, seg); ring = RECT(HX, HY)
    base = [(.0, 1.75), (.12, 1.55), (.30, 1.45), (.42, 1.2), (.42, .55), (.62, .45), (.62, -.2)]
    piers = [[(sx*HX, sy*BW), (sx*HX, sy*HY), (sx*AW, sy*HY), (sx*AW, sy*BW)][::(1 if sx*sy > 0 else -1)] for sx in (-1, 1) for sy in (-1, 1)]
    out = lambda path: path if (lambda A: A > 0)(sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(path, path[1:]+path[:1]))) else path[::-1]      # anticlockwise: right of travel is outwards
    ring = out(ring); piers = [out(p) for p in piers]
    for p in piers: sweep(o, p, base[::-1], STD, True)
    # string course where the side vaults spring: along the ends and through the passage, not across the wide faces
    imp = lambda z, h, d: [(0, z), (d*.35, z+h*.08), (d*.35, z+h*.32), (d*.55, z+h*.36), *cove(d*.55, z+h*.36, d*.92, z+h*.66, 3), (d, z+h*.70), (d, z+h*.94), (0, z+h)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            p = [(sx*HX, sy*(HY-.02)), (sx*HX, sy*BW), (sx*AW, sy*BW), (sx*AW, sy*(HY-.02))]; sweep(o, p if sx*sy > 0 else p[::-1], imp(BS-1.05, 1.05, .34), STN)
        q = out([(sx*AW, -HY), (sx*HX, -HY), (sx*HX, HY), (sx*AW, HY)]); sweep(o, q, imp(AS-1.35, 1.35, .52), STN, True)      # and the great one
    # entablature: architrave in three steps, frieze, cornice; then the attic
    sweep(o, ring, [(0, 30.9), (.16, 30.95), (.16, 31.5), (.24, 31.53), (.24, 32.12), (.32, 32.15), (.32, 32.66), *bead(32.76, .09, .34, 3), (.50, 32.88), (.50, 33.0), (.06, 33.02), (.06, 35.12), (.30, 35.2), (.42, 35.42), (.50, 35.46), (.50, 36.02), (.62, 36.06), (1.55, 36.10), (1.62, 36.2), (1.62, 36.62), *cove(1.64, 36.66, 2.02, 37.12, 4), (2.08, 37.16), (2.08, 37.34), (.9, 37.62), (.62, 37.64), (.62, 38.55), (.50, 38.66), (.30, 38.74), (.06, 38.8)], STN, True)
    sweep(o, ring, [(.0, 45.2), (.14, 45.25), (.14, 45.55), (.34, 45.6), (.40, 45.78), (.92, 45.82), (.98, 45.9), (.98, 46.2), *cove(.98, 46.22, 1.24, 46.52, 3), (1.28, 46.55), (1.28, 46.7), (.55, 46.95), (.42, 46.97), (.42, 48.05), (.52, 48.1), (.52, 48.35), (-.45, 48.38), (-.45, 46.9)], STN, True)
    o.box((0, 0, 46.93), (HX*2-.8, HY*2-.8, .1), LEAD); o.box((0, 0, 47.75), (22.6, 13.4, 1.7), STD, None, .12 if fine else 0); o.cyl((0, 0, 48.6), (0, 0, 49.1), 6.3, 5.9, STD, 40 if fine else 14); o.cyl((0, 0, 49.1), (0, 0, 49.5), 5.7, .4, LEAD, 40 if fine else 14)
    for k, r in HALF.items():
        n = round(r*2/(.98 if fine else 3.2))
        if fine:
            for i in range(n+1): u = -r+2*r*i/n; quadblock(o, face(k), u-.21, u+.21, 35.50, 36.02, .45, 1.42, STN); quadblock(o, face(k), u-.13, u+.13, 45.32, 45.76, .1, .82, STN)      # modillions
            m = round(r*2/.46)
            for i in range(m): u = -r+2*r*(i+.5)/m; quadblock(o, face(k), u-.14, u+.14, 35.17, 35.42, .2, .46, STN)                          # dentils
        m = round((r*2+.8)/(1.38 if fine else 2.76))           # palmettes along the skyline
        for i in range(m+1):
            u = -r-.42+(2*r+.84)*i/m; M = face(k, u, 48.36, .28)
            for a, L, w in (((0, 1.12, .24), (-.55, .86, .18), (.55, .86, .18), (-1.05, .62, .15), (1.05, .62, .15)) if fine else ((0, 1.1, .5),)): o.cyl(M @ Vector((0, 0, 0)), M @ Vector((math.sin(a)*L, 0, math.cos(a)*L)), .09, w*.75, CUT, 6 if fine else 4)
        # attic: a shield for every battle, with bundled swords between them
        n = 10 if r > 15 else 5; w = 2*(r-.3)/n
        for i in range(n):
            u = -r+.3+w*(i+.5); M = face(k, u, 41.95); L = Matrix.Rotation(-math.pi/2, 4, 'X')
            quadblock(o, face(k), u-w*.5+.52, u+w*.5-.52, 39.25, 39.42, 0, .16, STN); quadblock(o, face(k), u-w*.5+.52, u+w*.5-.52, 44.55, 44.75, 0, .16, STN)
            for r0, r1, d0, d1 in ((1.42, 1.36, .02, .26), (1.18, 1.12, .2, .30), (1.12, .35, .28, .46)): o.cyl(M @ Vector((0, d0, 0)), M @ Vector((0, d1, 0)), r0, r1, CUT, 32 if fine else 12, smooth=False)
            if fine:
                for j in range(20): a = j/20*math.tau; p = M @ Vector((math.cos(a)*1.56, .14, math.sin(a)*1.56)); q = M @ Vector((math.cos(a+.24)*1.68, .20, math.sin(a+.24)*1.68)); o.cyl(p, q, .13, .05, CUT, 5)      # laurel
                for j in range(3): quadblock(o, M, -.62+.1*abs(j-1), .62-.1*abs(j-1), .22-j*.26, .30-j*.26, .3, .47, SHADE)
        for i in range(n+1):
            u = max(-r+.32, min(r-.32, -r+.3+w*i)); quadblock(o, face(k), u-.30, u+.30, 38.8, 45.2, 0, .20, STN)
            if fine: quadblock(o, face(k), u-.42, u+.42, 44.3, 45.2, 0, .3, STN); quadblock(o, face(k), u-.42, u+.42, 38.8, 39.4, 0, .28, STN); M = face(k, u, 0, .24); o.cyl(M @ Vector((0, 0, 39.7)), M @ Vector((0, 0, 43.0)), .06, .15, CUT, 7); o.cyl(M @ Vector((-.24, 0, 43.05)), M @ Vector((.24, 0, 43.05)), .07, .07, CUT, 6); o.cyl(M @ Vector((0, 0, 43.05)), M @ Vector((0, 0, 43.75)), .07, .1, CUT, 6)
    # heads of the vaults
    great = [(0, 0), (0, .30), (.42, .30), (.46, .38), (.92, .38), (.96, .46), (1.34, .46), (1.42, .60), (1.62, .60), (1.70, 0)]; small = [(a*.62, b*.72) for a, b in great]
    for k in 'SN': archivolt(o, face(k), AW, AS, seg, great, STN); quadblock(o, face(k), -.78, .78, 28.7, 30.95, 0, .95, STN); quadblock(o, face(k), -.98, .98, 30.5, 30.95, 0, 1.12, STN)
    for k in 'EW': archivolt(o, face(k), BW, BS, seg, small, STN); quadblock(o, face(k), -.5, .5, 18.45, 20.0, 0, .62, STN)
    for s in (-1, 1): archivolt(o, Matrix.Rotation(s*math.pi/2, 4, 'Z') @ Matrix.Translation((0, -AW, 0)), BW, BS, seg, small, STN)
    coffers(o, 'y', AW, AS, -HY+.35, HY-.35, 14, 13, fine)
    for s in (-1, 1): a = sorted((s*(AW+.3), s*(HX-.3))); coffers(o, 'x', BW, BS, *a, 10, 9, fine)
    # inner walls: framed tables with the names of generals and battles
    if fine:
        k = random.Random(9)
        for sx in (-1, 1):
            for sy in (-1, 1):
                M = Matrix.Rotation(sx*math.pi/2, 4, 'Z') @ Matrix.Translation((-sx*sy*(BW+HY)/2, -AW, 0)); M = M if (M @ Vector((0, 1, 0))).x*sx < AW*0+sx*0+(M @ Vector((0, 0, 0))).x*sx else M
                for z0, z1 in ((3.0, 12.6), (15.9, 20.0)):
                    for u0, u1, a, b in ((-2.6, 2.6, z0, z0+.12), (-2.6, 2.6, z1-.12, z1), (-2.6, -2.48, z0+.12, z1-.12), (2.48, 2.6, z0+.12, z1-.12)): quadblock(o, M, u0, u1, a, b, 0, .09, STN)
                    for c in range(3):
                        for r in range(int((z1-z0-.7)/.30)): w = k.uniform(.42, .72); u = -1.62+c*1.62; quadblock(o, M, u-w, u+w, z1-.55-r*.30, z1-.40-r*.30, 0, .012, SHADE)
    # pedestals of the four groups and their tops
    for k in 'SN':
        for s in (-1, 1):
            u = s*14.86; M = face(k); quadblock(o, M, u-4.3, u+4.3, 0, .9, .3, 2.25, STD); quadblock(o, M, u-4.05, u+4.05, .9, 5.3, .0, 1.95, STN)
            for a, b, d, w in ((5.3, 5.5, 2.05, 4.15), (5.5, 5.75, 2.25, 4.35), (5.75, 5.95, 2.1, 4.2)): quadblock(o, M, u-w, u+w, a, b, 0, d, STN)
            if fine:
                for j in range(26): a = j/26*math.tau; p = M @ Vector((u+math.cos(a)*1.15, 2.0, 3.1+math.sin(a)*1.15)); q = M @ Vector((u+math.cos(a+.3)*1.32, 2.12, 3.1+math.sin(a+.3)*1.32)); o.cyl(p, q, .17, .06, CUT, 5)
                for x0, x1, z0, z1 in ((-3.7, 3.7, 1.25, 1.35), (-3.7, 3.7, 4.85, 4.95), (-3.7, -3.6, 1.35, 4.85), (3.6, 3.7, 1.35, 4.85)): quadblock(o, M, u+x0, u+x1, z0, z1, 1.9, 2.02, STN)
    # sculpture. On a wide face u runs to the left as seen from outside, so mirror the figures' x to read them as drawn
    for key, k, u, f, sc in (('marseillaise', 'S', -14.86, marseillaise, 1), ('triumph', 'S', 14.86, triumph, 1), ('resistance', 'N', -14.86, resistance, 1), ('peace', 'N', 14.86, peace, 1)):
        place(o, fuse(key, f, .068, rough=.02), 20000 if fine else 900, [face(k, u, 5.9, .05)])
    place(o, fuse('victory', victory, .05), 3600 if fine else 260, [face(k, s*8.35, 27.0, .0) @ Matrix.Scale(-s*.80, 4, (1, 0, 0)) @ Matrix.Diagonal((1, .8, .80, 1)) for k in 'SN' for s in (-1, 1)], .7)
    place(o, fuse('victory', victory, .05), 2200 if fine else 160, [face(k, s*5.35, 17.9, .0) @ Matrix.Scale(-s*.50, 4, (1, 0, 0)) @ Matrix.Diagonal((1, .6, .50, 1)) for k in 'EW' for s in (-1, 1)], .7)
    for i, (k, u, w) in enumerate((('S', -14.86, 9.6), ('S', 14.86, 9.6), ('N', -14.86, 9.6), ('N', 14.86, 9.6), ('E', 0, 15.4), ('W', 0, 15.4))):
        if k in 'SN' or fine or True:
            place(o, fuse(f'battle{i}', battle(100+i*37, w-.7, 4.3), .055 if w < 12 else .07), 9000 if fine else 500, [face(k, u, 23.75, -.02)], .6)
            for u0, u1, a, b in ((-w/2, w/2, 23.35, 23.7), (-w/2, w/2, 28.1, 28.45), (-w/2, -w/2+.33, 23.7, 28.1), (w/2-.33, w/2, 23.7, 28.1)): quadblock(o, face(k), u+u0, u+u1, a, b, 0, .5, STN)
    # the frieze: armies leaving and coming home, all the way round
    row = [[] for _ in range(8)]; k_ = random.Random(4)
    for k, r in HALF.items():
        u = -r+.4; last = -1
        while u < r-.3:
            i = k_.choice([j for j in range(8) if j != last]); last = i; row[i].append(face(k, u, 33.05, .07) @ Matrix.Diagonal((1 if u < 0 else -1, .55, .99, 1))); u += 1.75 if i in (2, 6) else k_.uniform(.72, .95)
    for i, Ms in enumerate(row): place(o, fuse(f'march{i}', marcher(i), .034, rough=.008), (330 if i in (2, 6) else 250) if fine else 26, Ms, .4)
    # around it: granite bollards and chains, and the flame on the tomb of the unknown soldier
    if fine:
        n = 72; pr = None
        for i in range(n+1):
            a = i/n*math.tau; p = Vector((math.cos(a)*37, math.sin(a)*27, 0))
            if i < n: o.cyl(p, p+Vector((0, 0, .95)), .24, .19, STD, 9); o.cyl(p+Vector((0, 0, .95)), p+Vector((0, 0, 1.12)), .19, .05, STD, 9)
            if pr is not None and i % 6: 
                for j in range(4): q = [pr.lerp(p, t)+Vector((0, 0, .85-1.6*t*(1-t))) for t in (j/4, (j+1)/4)]; o.cyl(q[0], q[1], .035, .035, IRON, 4, caps=False)
            pr = p
        o.box((0, -6.6, .24), (2.6, 4.2, .16), STD, None, .03); o.cyl((0, -8.0, .3), (0, -8.0, .42), .72, .66, BRZ, 24); o.cyl((0, -8.0, .42), (0, -8.0, .95), .16, .02, FIRE, 9)
    o.box((0, 0, .06), (HX*2+5, HY*2+5, .24), STD); done(name, o)

if __name__ == '__main__' and 'preview' in sys.argv:
    a = sys.argv[sys.argv.index('preview')+1:]; fine = 'far' not in a;
    for x in list(bpy.data.objects): bpy.data.objects.remove(x)
    arc('arc' if fine else 'arcfar', fine); sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 20; sc.cycles.use_denoising = True; sc.render.resolution_x, sc.render.resolution_y = 1000, 900
    ob = bpy.data.objects['arc' if fine else 'arcfar']
    for m in ob.data.materials:
        m.use_nodes = True; k = m['k']; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = k[3]; b.inputs['Base Color'].default_value = (*list(k[:3]), 1)
        at = m.node_tree.nodes.new('ShaderNodeAttribute'); at.attribute_name = 'dirt'; mx = m.node_tree.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.inputs[6].default_value = (*list(k[:3]), 1); mx.inputs[7].default_value = (*[v*.25 for v in k[:3]], 1); m.node_tree.links.new(at.outputs['Fac'], mx.inputs[0]); m.node_tree.links.new(mx.outputs[2], b.inputs['Base Color'])
    L = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); L.data.energy = 3.4; L.data.angle = .02; L.rotation_euler = (.95, 0, -.75); sc.collection.objects.link(L); w = bpy.data.worlds.new('w'); w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.55, .68, .9, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .75; sc.world = w
    g = bpy.data.objects.new('g', bpy.data.meshes.new('g')); bm = bmesh.new(); bmesh.ops.create_grid(bm, size=300); bm.to_mesh(g.data); sc.collection.objects.link(g)
    cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam
    for n, p, t, f in (('front', (-26, -78, 14), (0, 0, 23), 40), ('group', (17.5, -38, 13), (14.6, -11, 12.2), 28), ('group2', (-17.5, -38, 13), (-14.6, -11, 12.2), 28), ('back', (34, 62, 30), (2, 0, 24), 42), ('group3', (17.5, 38, 13), (14.6, 11, 12.2), 28), ('group4', (-17.5, 38, 13), (-14.6, 11, 12.2), 28), ('vic', (4, -40, 27), (4, -11, 26), 32), ('top', (17, -34, 36), (11, -11, 35), 40), ('under', (3, -20, 3), (-3, 8, 19), 75)):
        if len(a) > 1 and n not in a[1:] and a[1:] != ['far']: continue
        cam.location = p; cam.rotation_euler = (Vector(t)-Vector(p)).to_track_quat('-Z', 'Y').to_euler(); cam.data.angle = math.radians(f); sc.render.filepath = a[0]+f'_{n}.png'; bpy.ops.render.render(write_still=True)
