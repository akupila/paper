"""People of the summer evening, from the Rocketbox characters (scripts/fetch_people.py): each is posed twice and the game sways between the two. Colours are taken from the textures into the vertices.
Run: $BLENDER --background --python scripts/crowd.py [-- preview out.png name ...]. Writes data/world/crowd/models.{bin,json}; pack with node scripts/pack.mjs crowd.
Layout of a model: pos, nor, col as usual; `uv` = way to the second pose in x and y, `mat` = way in z, 1 for cloth and 0 for skin and hair."""
import bpy, os, sys, math
import numpy as np
from mathutils import Vector, Matrix, Quaternion
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import blendkit as bk
RAW = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'raw', 'people')
B = 'Bip01 '
def ground(knee, back, splay, arms, twist=0):
    """Sitting on the grass. knee: thigh's angle above level; back: lean of the trunk; arms: 'back' (propped) or 'knees'."""
    return dict(knee=knee, back=back, splay=splay, arms=arms, twist=twist)
# name: character, motion, two moments of it (share of its length), or a sitting position on the ground
CAST = {
    'table0': ('Female_Adult_03', 'f_sit_table_gestic_thoughtful', .30, .42), 'table1': ('Male_Adult_08', 'm_sit_table_idle_relaxed_01', .2, .5), 'table2': ('Female_Adult_17', 'f_sit_table_idle_relaxed_01', .2, .5), 'table3': ('Male_Adult_01', 'm_sit_table_gestic_shrug_01', .25, .45),
    'table4': ('Female_Party_02', 'f_sit_chair_idle_relaxed_01', .2, .6), 'table5': ('Male_Adult_12', 'm_sit_chair_idle_relaxed_01', .2, .6),
    'lawn0': ('Female_Adult_12', ground(48, 18, 10, 'back'), 0, 1), 'lawn1': ('Male_Adult_16', ground(55, -8, 14, 'knees'), 0, 1), 'lawn2': ('Female_Adult_08', ground(8, 22, 7, 'back'), 0, 1), 'lawn3': ('Male_Adult_09', ground(40, 20, 16, 'back'), 0, 1), 'lawn4': ('Female_Adult_01', ground(58, -6, 6, 'knees'), 0, 1), 'lawn5': ('Male_Adult_06', ground(12, 16, 12, 'back'), 0, 1),
    'fan0': ('Female_Adult_08', 'f_cheer_01', .35, .5), 'fan1': ('Male_Adult_11', 'm_claphands_01', .40, .43), 'fan2': ('Female_Adult_03', 'f_dancing_neutral', .3, .33), 'fan3': ('Male_Adult_16', 'm_cheer_01', .35, .5), 'fan4': ('Male_Adult_12', 'm_dancing_cool', .3, .33), 'fan5': ('Female_Adult_17', 'f_claphands_01', .40, .43),
    'stand0': ('Female_Party_02', 'f_drink_idle', .2, .6), 'stand1': ('Male_Adult_08', 'm_gestic_talk_relaxed_01', .3, .42), 'stand2': ('Female_Adult_01', 'f_gestic_talk_relaxed_01', .3, .42), 'stand3': ('Male_Adult_09', 'm_take_picture', .45, .6),
    'gulf0': ('Male_Adult_21', 'm_gestic_talk_relaxed_01', .5, .6), 'gulf1': ('Female_Adult_10', 'f_gestic_talk_relaxed_01', .5, .6),
}
LEVELS = (('', .62, 256), ('mid', .16, 128), ('lo', .026, 64))      # share of the triangles, size of the texture colours are read from

def load(char):
    bpy.ops.wm.read_factory_settings(use_empty=True); d = f'{RAW}/{char}'; bpy.ops.import_scene.fbx(filepath=f'{d}/{char}.fbx')
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE'); mesh = max((o for o in bpy.data.objects if o.type == 'MESH'), key=lambda o: len(o.data.polygons))
    arm.animation_data_clear(); return arm, mesh
def texture(char, name, size):
    """Linear colours and opacity, averaged down."""
    f = [n for n in os.listdir(f'{RAW}/{char}') if n.endswith('_color.tga')]; key = next((k for k in ('keffiyeh', 'opacity', 'head', 'body') if k in name.lower()), 'body'); f = next((n for n in f if key in n), next(n for n in f if 'body' in n))
    im = bpy.data.images.load(f'{RAW}/{char}/{f}', check_existing=True); w, h = im.size; a = np.empty(w*h*4, np.float32); im.pixels.foreach_get(a); a = a.reshape(h, w, 4); s = max(1, w//size); t = h//s
    srgb = im.colorspace_settings.name == 'sRGB'; c = a[..., :3]; c = np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4) if srgb else c
    w_ = a[..., 3:] if key == 'opacity' else np.ones_like(a[..., 3:]); m = lambda v: v[:t*s, :(w//s)*s].reshape(t, s, w//s, s, -1).mean((1, 3)); al = m(w_); return m(c*w_)/np.maximum(al, 1e-3), al[..., 0]
def aim(arm, name, d, keep=None):
    """Turns a bone so that it points along d (world), taking the rest of the limb with it."""
    pb = arm.pose.bones[B+name]; bpy.context.view_layer.update(); W = arm.matrix_world; kids = [c for c in pb.children if keep is None or c.name == B+keep]; a = W @ pb.head; b = W @ (kids[0].head if kids else pb.tail)
    q = (b-a).normalized().rotation_difference(Vector(d).normalized()); M = W @ pb.matrix; R = Matrix.Translation(a) @ q.to_matrix().to_4x4() @ Matrix.Translation(-a); pb.matrix = W.inverted() @ (R @ M); bpy.context.view_layer.update()
def motion(arm, move):
    f = f'{RAW}/moves/{move}.fbx'; old = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=f); src = next(o for o in bpy.data.objects if o not in old and o.type == 'ARMATURE'); return src
def follow(arm, src, t):
    """Takes over the turn of every bone (as seen in the world) from the motion's own skeleton."""
    r = src.animation_data.action.frame_range; bpy.context.scene.frame_set(int(r[0]+(r[1]-r[0])*t)); bpy.context.view_layer.update()
    S, A = src.matrix_world, arm.matrix_world; todo = [b for b in arm.pose.bones if b.parent is None]
    while todo:
        b = todo.pop(0); todo += b.children; s = src.pose.bones.get(b.name)
        if s is None: continue
        b.matrix = A.inverted() @ Matrix.LocRotScale(A @ b.head, (S @ s.matrix).to_quaternion(), (A @ b.matrix).to_scale()); bpy.context.view_layer.update()
def sit(arm, p, k):
    """The front is -y. k = 0 or 1: the second position differs a little."""
    r = math.radians; lean = r(p['back']+k*4); up = (0, math.sin(lean), math.cos(lean)); fwd = lambda a, s: (s*math.sin(r(p['splay'])), -math.cos(r(a)), math.sin(r(a)))
    aim(arm, 'Spine', up, 'Spine1'); aim(arm, 'Neck', (0, math.sin(lean*.3), 1), 'Head')
    for side, s in (('L ', 1), ('R ', -1)):
        a = p['knee']-(12 if s > 0 and p['knee'] > 30 else 0)+k*2*s; th = fwd(a, s); aim(arm, side+'Thigh', th, side+'Calf'); L = [(arm.matrix_world @ arm.pose.bones[B+side+n].head) for n in ('Thigh', 'Calf', 'Foot')]; l0, l1 = (L[1]-L[0]).length, (L[2]-L[1]).length
        drop = min(.98, max(-.2, (l0*math.sin(r(a))+.03)/l1)); aim(arm, side+'Calf', (s*.03, -math.sqrt(1-drop*drop), -drop), side+'Foot'); aim(arm, side+'Foot', (s*.15, -1, -.35 if p['knee'] > 30 else .8), side+'Toe0')
        if p['arms'] == 'back': aim(arm, side+'UpperArm', (s*.42, .62, -.72), side+'Forearm'); aim(arm, side+'Forearm', (s*.12, .28, -.95), side+'Hand'); aim(arm, side+'Hand', (s*.3, .75, -.3))
        else: aim(arm, side+'UpperArm', (s*.22, -.62, -.60), side+'Forearm'); aim(arm, side+'Forearm', (-s*.42, -.86, .10+k*.08), side+'Hand'); aim(arm, side+'Hand', (-s*.6, -.7, -.25))
def points(mesh):
    dg = bpy.context.evaluated_depsgraph_get(); ev = mesh.evaluated_get(dg); m = ev.to_mesh(); n = len(m.vertices); co = np.empty(n*3, np.float32); m.vertices.foreach_get('co', co); W = np.array(mesh.matrix_world); return co.reshape(-1, 3) @ W[:3, :3].T + W[:3, 3], m
def build(only=None):
    for name, (char, how, t0, t1) in CAST.items():
        if only and name not in only: continue
        for lod, share, size in LEVELS:
            arm, mesh = load(char); bpy.context.view_layer.objects.active = mesh; me = mesh.data
            # hair cards and lashes that are mostly air are left out
            uv = np.empty(len(me.loops)*2, np.float32); me.uv_layers.active.data.foreach_get('uv', uv); uv = uv.reshape(-1, 2); T = [texture(char, m.name, 512) for m in me.materials]
            at = lambda t, q: (np.clip(((q[:, 1] % 1)*t.shape[0]).astype(int), 0, t.shape[0]-1), np.clip(((q[:, 0] % 1)*t.shape[1]).astype(int), 0, t.shape[1]-1)); airy = []
            for p in me.polygons:
                t = T[p.material_index][1]; q = uv[list(p.loop_indices)]; q = np.vstack([q, q.mean(0)]); airy.append(t[at(t, q)].mean() < .38)
            import bmesh
            bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[bm.faces[i] for i, a in enumerate(airy) if a], context='FACES'); bm.to_mesh(me); bm.free()
            d = mesh.modifiers.new('d', 'DECIMATE'); d.ratio = share; bpy.ops.object.modifier_move_to_index(modifier='d', index=0); bpy.ops.object.modifier_apply(modifier='d')
            src = motion(arm, how) if isinstance(how, str) else None; pose = []
            if src and 'clap' in how:      # hands together, hands apart
                def gap(t): bpy.context.scene.frame_set(int(1+(src.animation_data.action.frame_range[1]-1)*t)); bpy.context.view_layer.update(); return (src.matrix_world @ src.pose.bones[B+'L Hand'].head-src.matrix_world @ src.pose.bones[B+'R Hand'].head).length
                q = sorted(np.linspace(.25, .7, 90), key=gap); t0, t1 = q[0], q[-6]
            for k, t in enumerate((t0, t1)):
                if src: follow(arm, src, t)
                else:
                    for b in arm.pose.bones: b.matrix_basis = Matrix()
                    sit(arm, how, k)
                bpy.context.view_layer.update(); P, m = points(mesh)
                if k == 0: m.calc_loop_triangles(); tri = np.array([t.loops[:] for t in m.loop_triangles]); tm = np.array([t.material_index for t in m.loop_triangles]); lv = np.array([l.vertex_index for l in m.loops]); N = np.array([v.normal[:] for v in m.vertices]); uv = np.array([u.uv[:] for u in m.uv_layers.active.data]); hip = np.array(arm.matrix_world @ arm.pose.bones[B+'Pelvis'].head)
                pose.append(P)
            # origin: under the hips, for those at a table where the chair stands; feet or seat on the ground
            z = min(p[:, 2].min() for p in pose); o = np.array([hip[0], hip[1], z if src else np.percentile(pose[0][:, 2], .5)]); A, C = pose[0]-o, pose[1]-o
            if src and 'sit' not in how: C[:, 2] += A[:, 2].min()-C[:, 2].min()
            g = lambda v: np.stack([-v[:, 1], v[:, 2], -v[:, 0]], 1)            # the game's axes: x forwards, y up
            col = np.zeros((len(tri)*3, 3), np.float32); T = [texture(char, m.name, size)[0] for m in me.materials]; L = tri.reshape(-1); M = np.repeat(tm, 3); ctr = np.repeat(uv[tri].mean(1), 3, 0)
            for i, t in enumerate(T):
                s = M == i; q = uv[L[s]]*.86+ctr[s]*.14; col[s] = t[at(t, q)]
            key = lv[L].astype(np.int64)*8+M; _, inv = np.unique(key, return_inverse=True); inv = inv.reshape(-1); n = np.bincount(inv); col = np.stack([np.bincount(inv, col[:, c])/n for c in range(3)], 1)[inv]
            r_, g_, b_ = col.T; skin = (r_ > g_*1.22) & (g_ > b_*1.12) & (r_ > b_*1.7) & (r_ < g_*3.2); body = np.array(['body' in me.materials[i].name.lower() for i in range(len(me.materials))])[M]; dress = (body & ~skin).astype(np.float32)[:, None]
            a, b, nn = g(A)[lv[L]], g(C-A)[lv[L]], g(N)[lv[L]]; D = np.hstack([a, nn, col, b[:, 2:], dress, b[:, :2]]).astype(np.float32); q, ix = np.unique(np.round(D, 4), axis=0, return_inverse=True); q = q.astype(np.float32)
            bk.OUT[name+lod] = dict(pos=bk.put(q[:, 0:3]), nor=bk.put(q[:, 3:6]), col=bk.put(q[:, 6:9]), mat=bk.put(q[:, 9:11]), uv=bk.put(q[:, 11:13]), idx=bk.put(ix.reshape(-1).astype(np.uint32)))
            KEEP[name+lod] = (q, ix.reshape(-1, 3)); print(name+lod, len(q), 'verts', len(tri), 'tris; way', round(float(np.abs(b).max()), 2), 'top', round(float(a[:, 1].max()), 2), 'hip', round(float(hip[2]-o[2]), 2), flush=True)
KEEP = {}
def preview(out, names):
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; x = 0
    for n in names:
        for lod, *_ in LEVELS:
            for second in ((0, 1) if not lod else (0,)):
                q, ix = KEEP[n+lod]; p = q[:, :3]+(np.stack([q[:, 11], q[:, 12], q[:, 9]], 1) if second else 0); me = bpy.data.meshes.new(n); me.from_pydata(np.stack([p[:, 0], -p[:, 2], p[:, 1]], 1).tolist(), [], ix.tolist()); at = me.color_attributes.new('c', 'FLOAT_COLOR', 'POINT'); at.data.foreach_set('color', np.hstack([q[:, 6:9], np.ones((len(q), 1))]).astype(np.float32).ravel())
                for f in me.polygons: f.use_smooth = True
                ob = bpy.data.objects.new(n, me); ob.location = (0, x, 0); ob.rotation_euler = (0, 0, -.6); sc.collection.objects.link(ob); x += 1.15
    m = bpy.data.materials.new('m'); m.use_nodes = True; t = m.node_tree; c = t.nodes.new('ShaderNodeVertexColor'); c.layer_name = 'c'; t.links.new(c.outputs[0], t.nodes['Principled BSDF'].inputs[0])
    for ob in sc.objects: ob.data.materials.append(m)
    cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = 'ORTHO'; per = 12; rows = math.ceil(len(sc.objects)/per)
    for i, ob in enumerate(o for o in sc.objects if o.type == 'MESH'): ob.location = (0, (i % per)*1.15, -(i//per)*2.2)
    cam.data.ortho_scale = per*1.15; cam.location = (10, (per-1)*1.15/2, 1-(rows-1)*1.1); cam.rotation_euler = (math.pi/2, 0, math.pi/2); s = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN')); s.data.energy = 3; s.rotation_euler = (.6, .7, 0); sc.collection.objects.link(s)
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.5, .55, .6, 1); sc.render.engine = 'CYCLES'; sc.cycles.samples = 24; sc.render.resolution_x = 2400; sc.render.resolution_y = int(2400*rows*2.2/(per*1.15)); sc.view_settings.view_transform = 'Standard'; sc.render.filepath = out; bpy.ops.render.render(write_still=True)
if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if a and a[0] == 'preview': build(a[2:]); preview(a[1], a[2:])
    else: build(); bk.save(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'world', 'crowd', 'models'))
