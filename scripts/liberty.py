"""The Statue of Liberty, sculpted as a volume: a Rocketbox character (scripts/fetch_people.py) takes the pose, and the drapery, hair, tablet and torch are modelled around it at full size.
Run: $BLENDER --background --python scripts/liberty.py [-- preview out x,y,z:x,y,z:fov ...]. Writes data/raw/liberty.npz, which `liberty` in monuments.py puts on its pedestal.
Metres from the heel; the front is -y, her right hand with the torch at -x."""
import os, sys, math; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, openvdb
import numpy as np
from mathutils import Vector, Matrix
import crowd
OUT = os.path.join(crowd.RAW, '..', 'liberty.npz'); V = .11; LO = np.array([-9.5, -7.5, -.6]); HI = np.array([9.5, 7.0, 43.4]); N = np.ceil((HI-LO)/V).astype(int); f4 = np.float32

# ------------------------------------------------------------------ the body in its pose
arm, mesh = crowd.load('Female_Adult_01'); bpy.context.view_layer.objects.active = mesh; aim = lambda n, d, k=None: crowd.aim(arm, n, d, k)
aim('Neck', (0, -.20, 1), 'Head'); aim('Head', (0, -.42, 1))
aim('R Clavicle', (-.80, 0, .60), 'R UpperArm'); aim('R UpperArm', (-.40, -.10, 1), 'R Forearm'); aim('R Forearm', (.02, -.13, 1), 'R Hand'); aim('R Hand', (.05, -.15, 1), 'R Finger2')
aim('L UpperArm', (.26, .10, -1), 'L Forearm'); aim('L Forearm', (.10, -.88, -.30), 'L Hand'); aim('L Hand', (-.1, -1, .25), 'L Finger2')
W = arm.matrix_world; B = {b.name.replace(crowd.B, ''): W @ b.head for b in arm.pose.bones}
grip = B['R Hand']+(B['R Finger2']-B['R Hand'])*.95
def curl(side, axis, turns):      # the fingers close around whatever the hand holds
    for f in range(5):
        for j, s in enumerate(('', '1', '2')):
            pb = arm.pose.bones.get(f'{crowd.B}{side} Finger{f}{s}')
            if not pb: continue
            a = math.radians(turns[j]*(.45 if f == 0 else 1)); p = W @ pb.head; M = W @ pb.matrix; pb.matrix = W.inverted() @ (Matrix.Translation(p) @ Matrix.Rotation(a, 4, axis) @ Matrix.Translation(-p) @ M); bpy.context.view_layer.update()
palm = (W @ arm.pose.bones[crowd.B+'R Hand'].matrix).to_3x3(); across = (B['R Finger4']-B['R Finger1']).normalized() if 'R Finger4' in B else Vector((0, 1, 0))
print('across', [round(v, 2) for v in across], 'hand', [round(v, 2) for v in B['R Hand']])
curl('R', across, (55, 75, 45)); across_l = (B['L Finger4']-B['L Finger1']).normalized(); curl('L', across_l, (-35, -45, -30))
P, m = crowd.points(mesh); m.calc_loop_triangles(); T = np.array([t.vertices[:] for t in m.loop_triangles]); names = [q.name.lower() for q in mesh.data.materials]; mi = np.array([t.material_index for t in m.loop_triangles]); keep = np.array(['opacity' not in names[i] for i in mi]); T = T[keep]
skull = lambda P, c, r: (np.abs(P[:, 0]-c[0]) < r) & (P[:, 2] > c[2])      # of all that is above the neck, not the arm
top, foot = P[skull(P, B['Head'], .13), 2].max(), P[:, 2].min(); K = 33.3/(top-foot); mid = np.array([(B['L Thigh'].x+B['R Thigh'].x)/2, (B['L Thigh'].y+B['R Thigh'].y)/2, foot]); mid = mid+[0, 1.15/K, 0]; P = (P-mid)*K; J = {k: (np.array(v)-mid)*K for k, v in B.items()}; G_ = (np.array(grip)-mid)*K
q = skull(P, J['Head'], 2.6); P[q] += (P[q]-J['Head'])*.13*np.clip((P[q, 2:]-J['Head'][2])/.8, 0, 1)      # Bartholdi's head is a little larger than life
print('scale', round(K, 2), {k: [round(float(x), 1) for x in J[k]] for k in ('Head', 'Neck', 'R UpperArm', 'R Forearm', 'R Hand', 'L UpperArm', 'L Forearm', 'L Hand', 'L Calf', 'R Calf')})
g = openvdb.FloatGrid.createLevelSetFromPolygons(((P-LO)/V).astype(f4), triangles=T.astype(np.uint32), transform=openvdb.createLinearTransform(1), halfWidth=18.0)
body = np.full(N, 18., f4); g.copyToArray(body); body *= V

# ------------------------------------------------------------------ tools
X, Y, Z = np.meshgrid(*[(LO[i]+np.arange(N[i])*V).astype(f4) for i in range(3)], indexing='ij', sparse=True)
smin = lambda a, b, k: np.minimum(a, b)-np.maximum(k-np.abs(a-b), 0)**2/(4*k)
smax = lambda a, b, k: -smin(-a, -b, k)
step = lambda a, b, x: (lambda t: t*t*(3-2*t))(np.clip((x-a)/(b-a), 0, 1))
ip = lambda x, pts: np.interp(x, [p[0] for p in pts], [p[1] for p in pts]).astype(f4)
ridge = lambda a, p=.7: (1-np.abs(np.sin(a/2))**p*2)       # soft valleys and rounded crests, as cloth hangs: +1 to -1, period 2 pi
def capsule(a, b, r0, r1):
    a, b = np.asarray(a, f4), np.asarray(b, f4); d = b-a; L2 = float(d @ d); h = np.clip(((X-a[0])*d[0]+(Y-a[1])*d[1]+(Z-a[2])*d[2])/L2, 0, 1)
    return np.sqrt((X-a[0]-d[0]*h)**2+(Y-a[1]-d[1]*h)**2+(Z-a[2]-d[2]*h)**2)-(r0+(r1-r0)*h), h
def ellipsoid(c, r): q = np.sqrt(((X-c[0])/r[0])**2+((Y-c[1])/r[1])**2+((Z-c[2])/r[2])**2); return (q-1)*min(r)
def wob(x, y, z, s=1.): return (np.sin(x*1.3*s+z*.31*s)+np.sin(y*1.7*s-z*.23*s+1.3)+np.sin((x+y)*.9*s+z*.41*s+4))/3

soft = body.copy()       # the features of the face, cut deeper to be read from a boat
for ax in (0, 1, 2)*5: soft = (np.roll(soft, 1, ax)+soft*2+np.roll(soft, -1, ax))/4
body = body+(body-soft)*1.5*step(.9, 1.6, Z-J['Head'][2])*step(.6, -.3, Y)*(X > -2.4); neck, _ = capsule([0, .45, 25.5], J['Head']+[0, .1, .3], 1.42, 1.2);   # what the model wears gives way to a neck and the gown
body = np.where((Z < J['Head'][2]-.55) & (np.abs(X) < 3.3), 2., body).astype(f4); body = smin(body, neck, .35)
for h_, e_ in (('R Hand', 'R Forearm'), ('L Hand', 'L Forearm')): d = J[h_]-J[e_]; d /= np.linalg.norm(d); body = smax(body, np.where(X*np.sign(J[h_][0]) > 2.6, (X-J[h_][0])*d[0]+(Y-J[h_][1])*d[1]+(Z-J[h_][2])*d[2]-.15, -9), .1)       # her own hands are modelled below

# ------------------------------------------------------------------ the gown: vertical folds to the ground
rx = ip(Z, [(-1, 4.9), (0, 4.75), (3, 4.45), (8, 4.15), (13, 4.0), (17.5, 3.95), (20.5, 3.45), (23, 3.55), (25, 3.65), (26.4, 3.0), (27.4, 1.75), (28.2, 1.25), (30, .9)]); ry = ip(Z, [(-1, 4.2), (0, 4.05), (3, 3.75), (8, 3.45), (13, 3.2), (17.5, 3.0), (20.5, 2.45), (23, 2.6), (25, 2.2), (26.4, 1.75), (27.4, 1.35), (28.2, 1.1), (30, .8)])
cy = ip(Z, [(0, -.1), (10, -.25), (18, 0), (24, .05), (28, -.05)]); th = np.arctan2((Y-cy)/ry, X/rx).astype(f4); rho = np.sqrt((X/rx)**2+((Y-cy)/ry)**2); Rm = np.minimum(rx, ry)*.55+np.maximum(rx, ry)*.45
base = (rho-1)*Rm; front = step(.2, -.9, np.sin(th)*1.)
knee = np.exp(-((X+1.7)/1.35)**2-((Z-9.6)/3.6)**2)*(Y < 0)*.95+np.exp(-((X+1.5)/1.3)**2-((Z-15)/3.5)**2)*(Y < 0)*.55; bust = sum(np.exp(-((X-s*1.55)/1.05)**2-((Z-23.1)/1.25)**2) for s in (-1, 1))*(Y < 0)*.75
base = base-knee-bust; warp = th+.045*np.sin(th*3+Z*.21)+.03*np.sin(th*7-Z*.13)
fold = ridge(warp*23+.5*np.sin(Z*.17+th*4))*.6+ridge(warp*41+Z*.09)*.25
gown = base-fold*ip(Z, [(0, .42), (6, .36), (14, .24), (20, .12), (24, .13), (27, .05)])*(1-.55*np.clip(knee+bust, 0, 1)); gown = smax(gown, .02-Z+.12*np.sin(th*23), .15); gown = smax(gown, (Z-26.9-.40*np.abs(X))*.8, .4)

# ------------------------------------------------------------------ the mantle: from her left shoulder across to the right hip, gathered under the left arm
s = np.sin(th); side = np.cos(th)       # side: +1 at her left
arc = np.where(s < 0, th+np.pi/2, 0)*4.0                       # metres from the middle of the front
Gs, Gz = 5.0, 20.4; ang = np.arctan2(Z-Gz, arc-Gs-.8); dist = np.hypot(Z-Gz, arc-Gs-.8)
fan = ridge(ang*34+.8*np.sin(dist*.35)+.35*np.sin(ang*9), .8)*.62+ridge(ang*61+dist*.12)*.22
backf = ridge(th*15+Z*.16+.5*np.sin(Z*.2), .8)*.6+ridge(th*29-Z*.1)*.2
f2 = fan*front+backf*(1-front); amp = ip(Z, [(4, .55), (12, .52), (18, .40), (24, .26), (27, .10)])*np.where(s < 0, step(.3, 5, dist), 1)*(1-.45*np.clip(knee, 0, 1))
mant = base-.46-f2*amp
upper = np.where(s < 0, 21.9+X*1.15+.25*X*np.abs(X)*.15, 27.2+0*X)            # its upper edge on the chest
hem = np.where(s < 0, 5.4+side*-1.9+.55*np.sin(arc*1.9)+.25*np.sin(arc*4.7), 5.0+.6*np.sin(th*9))
mant = smax(mant, (Z-upper)*.62, .35); mant = smax(mant, (hem-Z)*.95, .2)
roll = np.abs((Z-upper)*.62+.35)-.42; roll = smax(np.hypot(np.maximum(roll, -.42), base-.55-.12*np.sin(arc*2+Z*1.5))-.55, (s > .05)*2.-0., .3)*1.; roll = np.where((s < 0) & (Z < 26.6), roll, 9.)
robe = np.minimum(gown, mant); robe = smin(robe, roll, .3)

# what hangs over the left forearm
el, ha = J['L Forearm'], J['L Hand']; lx, ly = float(el[0])+.1, float((el[1]+ha[1])/2)+.4
a2 = np.arctan2((Y-ly)/2.5, (X-lx)/1.25); q = np.hypot((X-lx)/(1.2+.02*(el[2]-Z)), (Y-ly)/(2.3+.02*(el[2]-Z))); hang = (q-1)*1.5-ridge(a2*11+.4*np.sin(Z*.4), .8)*.34; low = 7.6+1.5*np.sin(a2*2+.6)+.8*np.abs(((a2*5/np.pi) % 1)-.5)
hang = smax(smax(hang, Z-float(el[2])-.35, .5), low-Z, .15); robe = smin(robe, hang, .45)
up, _ = capsule(J['L UpperArm']+[0, 0, -.2], el, 1.75, 1.45); robe = smin(robe, up-.16*ridge(Z*2.3+a2*2), .8); fo, h = capsule(el, el+(ha-el)*.72, 1.42, 1.18); robe = smin(robe, fo-.15*ridge(h*22+a2*2), .5)

# the sleeve that slid down the raised arm
sh, re, rh = J['R UpperArm'], J['R Forearm'], J['R Hand']; e1 = sh+(re-sh)*.86; slv, h = capsule(sh+[.5, .1, -1.1], e1, 2.15, 1.38); w = np.arctan2(Y-sh[1], X-sh[0]-(Z-sh[2])*.35)
slv = slv-ridge(h*15+w*1.6+.6*np.sin(w*2), .8)*.24*(1.15-h*.4); d = (re-sh)/np.linalg.norm(re-sh); slv = smax(slv, (X-e1[0])*d[0]+(Y-e1[1])*d[1]+(Z-e1[2])*d[2]-.2-.14*np.sin(w*5), .12); robe = smin(robe, slv, 1.1)
drop, h = capsule(sh+[-.7, .5, .2], [sh[0]-.45, .3, 15.5], 1.55, .75); robe = smin(robe, drop-ridge(w*7+h*2, .8)*.22, .9)       # its loose end down her side

# ------------------------------------------------------------------ head: hair parted in the middle, waves to a knot behind
hd = P[skull(P, J['Head'], 2.4)]; tz = hd[:, 2].max(); hc = np.array([float((hd[:, 0].min()+hd[:, 0].max())/2), float(hd[:, 1].min())+2.45, tz-2.2]); hc[0] = J['Head'][0]; print('head', hc.round(2), 'top', round(tz, 2), 'face y', round(hd[:, 1].min(), 2))
wave = np.sin((Z-hc[2])*3.2+np.abs(X-hc[0])*3.4+(Y-hc[1])*1.5)*.07+np.sin((Y-hc[1])*5.5+np.abs(X-hc[0])*2)*.04
hair = ellipsoid(hc+[0, .25, .35], (2.2, 2.5, 2.25))-wave; line = (hc[1]-.95-.35*np.abs(X-hc[0])**1.3*.5)-Y+np.maximum(0, (hc[2]+.55-Z))*.75; hair = smax(hair, line, .25); hair = smax(hair, hc[2]-1.7-Z, .3)
knot = ellipsoid(hc+[0, 2.35, -.75], (.95, .85, .95))-np.sin(Z*6+X*3)*.05; hair = smin(hair, knot, .45)
for s_ in (-1, 1): lock, h = capsule(hc+[s_*1.05, 1.5, -1.2], [hc[0]+s_*1.25, .55, 26.3], .42, .30); hair = smin(hair, lock-np.sin(Z*5)*.05, .3)

# ------------------------------------------------------------------ all together
for ax in (0, 1, 2)*2: robe = (np.roll(robe, 1, ax)+robe*2+np.roll(robe, -1, ax))/4
fig = smin(body, hair, .12); fig = smin(fig, robe, .12)
def box(c, half, R, r=.06):
    c = np.asarray(c, f4); R = np.asarray(R, f4); q = [np.abs((X-c[0])*R[0, i]+(Y-c[1])*R[1, i]+(Z-c[2])*R[2, i])-half[i]+r for i in range(3)]
    return np.sqrt(sum(np.maximum(v, 0)**2 for v in q))+np.minimum(np.maximum(np.maximum(q[0], q[1]), q[2]), 0)-r
R = (Matrix.Rotation(math.radians(34), 3, 'Z') @ Matrix.Rotation(math.radians(-17), 3, 'X') @ Matrix.Rotation(math.radians(9), 3, 'Y')); tab = np.array([ha[0]+.25, ha[1]+.45, ha[2]+3.75]); tablet = box(tab, (2.07, .31, 3.6), R)
frame_ = np.maximum(box(tab-np.array(R @ Vector((0, .30, 0)))*1., (1.78, .10, 3.3), R, .02), -99); tablet = np.maximum(tablet, -frame_); fig = np.minimum(fig, tablet)
rh = J['R Hand']; G_ = rh+np.array([.15, -.42, 1.2]); ax_ = Vector((.03, -.07, 1)).normalized(); A_ = np.array(ax_); hand, _ = capsule(rh-[0, 0, .5], G_+[-.12, .42, -.45], .62, .72); palm_, _ = capsule(G_+[-.15, .50, -.75], G_+[-.12, .48, .85], .62, .56); hand = smin(hand, palm_, .4)
for i, (rad, th_) in enumerate(((.74, .33), (.78, .36), (.76, .35), (.70, .30))):       # four fingers around the shaft, the thumb across them
    c = G_+A_*(-.95+i*.62); a = (X-c[0])*A_[0]+(Y-c[1])*A_[1]+(Z-c[2])*A_[2]; r2 = np.sqrt(np.maximum((X-c[0])**2+(Y-c[1])**2+(Z-c[2])**2-a*a, 0)); hand = smin(hand, np.hypot(r2-rad, a)-th_, .10)
t0 = G_+[-.75, -.1, .75]; t1 = G_+[-.45, -1.0, 1.05]; thumb, _ = capsule(t0, t1, .38, .32); hand = smin(hand, thumb, .12); fig = smin(fig, hand, .25)
TL = lambda x, y, z: tab+np.array(R @ Vector((x, y, z))); lh = J['L Hand']; hand, _ = capsule(lh, TL(-.5, .35, -4.15), .66, .85)
for i in range(4): x = -1.35+i*.66; a, _ = capsule(TL(-.4+(x+.4)*.8, .3, -4.1), TL(x, -.62, -3.75), .36, .34); b, _ = capsule(TL(x, -.62, -3.75), TL(x+.05, -.62, -2.75+.22*(i in (1, 2))), .34, .28); hand = smin(hand, smin(a, b, .1), .12)
fig = smin(fig, hand, .15).astype(f4)

G = openvdb.FloatGrid(); G.copyFromArray(np.clip(fig, -.4, .4), tolerance=0); G.background = .4 if hasattr(G, 'background') else None
pts, tri, quad = G.convertToPolygons(isovalue=0., adaptivity=0.)
F = [tuple(int(i) for i in f[::-1]) for f in quad]+[tuple(int(i) for i in f[::-1]) for f in tri]; me = bpy.data.meshes.new('lib'); me.from_pydata([tuple(p) for p in (pts*V+LO)], [], F); me.update(); ob = bpy.data.objects.new('lib', me); bpy.context.collection.objects.link(ob)
import bmesh
bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table(); seen, best = set(), []       # only the figure itself, not bits that float inside it
for v in bm.verts:
    if v.index in seen: continue
    st, comp = [v], []; seen.add(v.index)
    while st:
        u = st.pop(); comp.append(u)
        for e in u.link_edges:
            w_ = e.other_vert(u)
            if w_.index not in seen: seen.add(w_.index); st.append(w_)
    if len(comp) > len(best): best = comp
keep = set(best); bmesh.ops.delete(bm, geom=[v for v in bm.verts if v not in keep], context='VERTS'); bm.to_mesh(me); bm.free(); print('surface', len(me.polygons), 'faces')

def occlusion(p, n):      # how much of the surroundings a point in a fold cannot see
    o = 0
    for d, k in ((.3, .3), (.8, .4), (1.8, .3)): i = np.clip(((p+n*d-LO)/V).round().astype(int), 0, N-1); o = o+k*np.clip(1-fig[i[:, 0], i[:, 1], i[:, 2]]/d, 0, 1)
    return o
save = {}
for name, tris in (('near', 64000), ('far', 5000)):
    ob.modifiers.clear(); tm = ob.modifiers.new('t', 'TRIANGULATE'); md = ob.modifiers.new('d', 'DECIMATE'); md.ratio = tris/(len(me.polygons)*2); dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg); q = ev.to_mesh(); q.calc_loop_triangles()
    p = np.array([v.co[:] for v in q.vertices], f4); n = np.array([v.normal[:] for v in q.vertices], f4); save[name+'_p'] = p; save[name+'_o'] = occlusion(p, n).astype(f4); save[name+'_i'] = np.array([t.vertices[:] for t in q.loop_triangles], np.int32); print(name, len(p), len(save[name+'_i']))
np.savez_compressed(OUT, **save, grip=G_.astype(f4), hand=rh.astype(f4), head=hc.astype(f4), top=f4(tz))

if 'preview' in sys.argv:
    a = sys.argv[sys.argv.index('preview')+1:]; sc = bpy.context.scene
    for o in list(bpy.data.objects):
        if o is not ob: bpy.data.objects.remove(o)
    ob.modifiers.clear(); [setattr(f, 'use_smooth', True) for f in me.polygons]; mt = bpy.data.materials.new('c'); mt.use_nodes = True; mt.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.27, .42, .35, 1); mt.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .7; me.materials.append(mt)
    L = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN')); L.data.energy = 3.5; L.rotation_euler = (.9, 0, -.7); sc.collection.objects.link(L); w = bpy.data.worlds.new('w'); w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.5, .6, .8, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .6; sc.world = w
    cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam; sc.render.resolution_x, sc.render.resolution_y = 700, 1000; sc.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in [e.identifier for e in type(sc.render).bl_rna.properties['engine'].enum_items] else 'BLENDER_EEVEE_NEXT'
    for i, v in enumerate(a[1:]): p, t, f = v.split(':'); p, t = [Vector([float(q) for q in s.split(',')]) for s in (p, t)]; cam.location = p; cam.rotation_euler = (t-p).to_track_quat('-Z', 'Y').to_euler(); cam.data.angle = math.radians(float(f)); sc.render.filepath = f'{a[0]}_{i}.png'; bpy.ops.render.render(write_still=True)
