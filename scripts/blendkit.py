"""Small procedural modelling kit on top of headless Blender, shared by build_models.py and build_landmarks.py."""
import bpy, bmesh, json, math, os, random
from mathutils import Vector, Matrix
import numpy as np
MATTE, PAINT, GLASS, HEAD, TAIL, METAL, LEAF, BARK, SIGN, FLOOD, CARVED = range(11)      # the last two: monument stone that floodlights pick out in the evening; FLOOD shows its courses of blocks
mats = {}
def mat(rgb, rough=.8, code=MATTE):
    k = (tuple(rgb), rough, code)
    if k not in mats: mats[k] = bpy.data.materials.new(repr(k)); mats[k]['k'] = [*rgb, rough, code]
    return mats[k]
BLACK = mat((.012, .012, .013), .55); RUB = mat((.016, .016, .016), .9); PNT = mat((1, 1, 1), .28, PAINT); GLS = mat((.02, .025, .03), .05, GLASS); CHR = mat((.55, .55, .56), .22, METAL)
HL = mat((1, .93, .8), .2, HEAD); TL = mat((1, .05, .03), .25, TAIL); STEEL = mat((.30, .30, .31), .5, METAL); GALV = mat((.42, .43, .44), .55, METAL)

class Obj:
    def __init__(s): s.bm = bmesh.new(); s.m = []; s.uv = s.bm.loops.layers.uv.new('uv')
    def slot(s, m):
        if m not in s.m: s.m.append(m)
        return s.m.index(m)
    def add(s, verts, m, smooth=False):
        i = s.slot(m)
        for f in {f for v in verts for f in v.link_faces}: f.material_index = i; f.smooth = smooth
    def box(s, c, d, m, rot=None, bevel=0):
        M = Matrix.Translation(c) @ (rot or Matrix()) @ Matrix.Diagonal((*d, 1)); r = bmesh.ops.create_cube(s.bm, size=1, matrix=M); s.add(r['verts'], m)
        if bevel: 
            e = list({e for v in r['verts'] for e in v.link_edges}); q = bmesh.ops.bevel(s.bm, geom=e, offset=bevel, segments=2, affect='EDGES'); i = s.slot(m)
            for f in q['faces']: f.material_index = i; f.smooth = True
    def cyl(s, a, b, r0, r1, m, n=12, caps=True, smooth=True):
        a, b = Vector(a), Vector(b); d = b-a; M = Matrix.Translation((a+b)/2) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4()
        r = bmesh.ops.create_cone(s.bm, cap_ends=caps, segments=n, radius1=r0, radius2=max(r1, .0005), depth=d.length, matrix=M); s.add(r['verts'], m, smooth)
        for f in {f for v in r['verts'] for f in v.link_faces}:
            if len(f.verts) > 4: f.smooth = False
    def loft(s, secs, matf, smooth=True):
        V = [[s.bm.verts.new(p) for p in q] for q in secs]
        for i in range(len(V)-1):
            for j in range(len(V[i])-1):
                a = [V[i][j], V[i+1][j], V[i+1][j+1], V[i][j+1]]
                a = list(dict.fromkeys(a))
                try: f = s.bm.faces.new(a)
                except ValueError: continue
                f.material_index = s.slot(matf(i, j)); f.smooth = smooth
        return V
OUT = {}; blob = bytearray()
def put(a):
    o = len(blob); b = a.tobytes(); blob.extend(b); blob.extend(b'\0'*(-len(b) % 4)); return [o, int(a.size)]
def done(name, o, subsurf=0, extra=None):
    bmesh.ops.recalc_face_normals(o.bm, faces=o.bm.faces)
    me = bpy.data.meshes.new(name); o.bm.to_mesh(me); ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    for m in o.m: me.materials.append(m)
    if subsurf: md = ob.modifiers.new('s', 'SUBSURF'); md.levels = md.render_levels = subsurf
    objs = [ob] + (extra or []); P, N, C, U, A = [], [], [], [], []
    dg = bpy.context.evaluated_depsgraph_get()
    for x in objs:
        ev = x.evaluated_get(dg); m = ev.to_mesh(); m.calc_loop_triangles(); uv = m.uv_layers.active; dirt = m.attributes.get('dirt'); cn = m.corner_normals; k = [list(q['k']) for q in x.data.materials]
        for t in m.loop_triangles:
            q = k[t.material_index]
            for li in t.loops:
                v = m.vertices[m.loops[li].vertex_index].co; n = cn[li].vector
                P.append((v.x, v.z, -v.y)); N.append((n.x, n.z, -n.y)); C.append(q[:3]); U.append((q[4], q[3])); A.append((dirt.data[m.loops[li].vertex_index].value, 0) if dirt else tuple(uv.data[li].uv) if uv else (0, 0))
    D = np.hstack([np.array(P, np.float32), np.array(N, np.float32), np.array(C, np.float32), np.array(U, np.float32), np.array(A, np.float32)])
    q, inv = np.unique(np.round(D, 4), axis=0, return_inverse=True); q = q.astype(np.float32)
    OUT[name] = dict(pos=put(q[:, 0:3]), nor=put(q[:, 3:6]), col=put(q[:, 6:9]), mat=put(q[:, 9:11]), uv=put(q[:, 11:13]), idx=put(inv.reshape(-1).astype(np.uint32)))
    print(name, len(q), 'verts', len(inv)//3, 'tris'); return ob

LIGHTS = {}
def lamp(o, name, p, d, m):
    """A small glowing box that also gets a halo in the game (src/lamps.ts)."""
    o.box(p, (d, d, d), m); LIGHTS.setdefault(name, []).extend((round(p[0], 2), round(p[2], 2), round(-p[1], 2)))
def save(path):
    if LIGHTS: OUT['_lights'] = LIGHTS
    os.makedirs(os.path.dirname(path), exist_ok=True); open(path + '.bin', 'wb').write(blob); json.dump(OUT, open(path + '.json', 'w'), separators=(',', ':')); print(path, len(blob)/1e6, 'MB')
