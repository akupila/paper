"""Delivery vans, four companies per city, with the colours and names one meets there. Lettering in free fonts, no logo artwork. +x is forward, z up. Called from build_landmarks.py; src/traffic.ts drives them.
To look at them: $BLENDER --background --python scripts/vans.py -- <city> out.png"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helsinki import *
from trains import words
import cars
SHAPE = dict(      # side view, clockwise from the back; the windscreen is the edge named by `glass`
    step=dict(prof=[(-3.45, .42), (-3.45, 2.90), (-3.3, 3.0), (2.05, 3.0), (2.35, 2.82), (2.62, 1.62), (3.05, 1.45), (3.15, 1.2), (3.15, .42)], glass=4, w=1.08, win=(1.35, 2.25, 1.65, 2.55), axles=(2.2, -2.05), side=(-3.3, 1.1), face=(3.16, 1.0)),
    van=dict(prof=[(-3.05, .40), (-3.05, 2.45), (-2.9, 2.60), (.8, 2.66), (1.25, 2.50), (1.98, 1.52), (2.72, 1.22), (2.9, .95), (2.9, .40)], glass=4, w=1.0, win=(.62, 1.62, 1.55, 2.22), axles=(1.95, -1.95), side=(-2.9, .4), face=(2.91, .86)),
    box=dict(prof=[(1.32, .45), (1.32, 2.32), (1.5, 2.45), (2.1, 2.45), (2.35, 2.30), (2.72, 1.50), (3.05, 1.32), (3.12, 1.1), (3.12, .45)], glass=4, w=1.02, win=(1.55, 2.32, 1.55, 2.15), axles=(2.15, -2.05), side=(-3.5, 1.15), face=(3.13, .92)))
def paint(c, r=.32): return mat(tuple(c), r)
def shell(o, q, m, lo):
    w, c, P = q['w'], .09, q['prof']; cx = sum(p[0] for p in P)/len(P); cz = sum(p[1] for p in P)/len(P); inset = [(x+(c if x < cx else -c), z+(c if z < cz else -c)) for x, z in P]
    rings = [[(x, -w, z) for x, z in inset], [(x, -w+c, z) for x, z in P], [(x, w-c, z) for x, z in P], [(x, w, z) for x, z in inset]] if not lo else [[(x, -w, z) for x, z in P], [(x, w, z) for x, z in P]]
    V = [[o.v(p) for p in r] for r in rings]; n = len(P); mid = 1 if not lo else 0
    for i in range(len(V)-1):
        for j in range(n): f = o.bm.faces.new((V[i][j], V[i][(j+1) % n], V[i+1][(j+1) % n], V[i+1][j])); f.material_index = o.slot(GLS if j == q['glass'] and i == mid else m); f.smooth = False
    for r in (V[0][::-1], V[-1]): o.bm.faces.new(r).material_index = o.slot(m)
def van(name, shape, body, cab=None, text=(), bands=(), rear=None, lo=0):
    """`text`: (words, font, height, x, z, colour) and `bands`: (x0, x1, z0, z1, colour), on both sides."""
    q = SHAPE[shape]; o = K(); w = q['w']; m = paint(cab or body); shell(o, q, m, lo); side = w
    if shape == 'box': b = paint(body, .4); o.block(-3.6, 1.26, -1.18, 1.18, .82, 3.25, b, b); side = 1.18; o.block(-3.5, 2.6, -.45, .45, .42, .8, BLACK, BLACK)
    x0, x1, z0, z1 = q['win']
    for s in (-1, 1):
        y = lambda e: (s*w-e, s*w+e); a, b = sorted((s*(w-.02), s*(w+.008))); o.block(x0, x1, a, b, z0, z1, GLS, GLS); f = q['face']
        o.block(f[0]-.03, f[0]+.03, *sorted((s*(w-.42), s*(w-.10))), f[1]-.1, f[1]+.12, HL, HL); xb = -3.62 if shape == 'box' else q['prof'][0][0]; o.block(xb-.03, xb+.03, *sorted((s*(side-.26), s*(side-.06))), .95, 1.3, TL, TL)
        a, b = sorted((s*(side-.01), s*(side+.006)))
        for u0, u1, v0, v1, c in bands: o.block(u0, u1, a, b, v0, v1, paint(c), paint(c))
        if lo < 2:
            mid = (min(q_[3] for q_ in text)+max(q_[3] for q_ in text))/2
            for t, font, h, tx, tz, c in text: tx = 2*mid-tx if s > 0 else tx; words(o, t, font, h, lambda u, v: (tx-s*u, s*(side+.012), tz+v), paint(c))
        if not lo: o.block(x1-.1, x1+.05, *sorted((s*(w+.05), s*(w+.24))), z0-.02, z0+.32, BLACK, BLACK); o.block(x0-.06, x0-.05, a-(.0), b, .55, z1, BLACK, BLACK)
    if rear and lo < 2: xb = -3.63 if shape == 'box' else q['prof'][0][0]-.012; t, font, h, tz, c = rear; words(o, t, font, h, lambda u, v: (xb, -u, tz+v), paint(c))
    f = q['face'][0]; o.block(f-.02, f+.03, -.5, .5, q['face'][1]-.12, q['face'][1]+.1, BLACK, BLACK); o.block(f-.06, f+.09, -w+.05, w-.05, .42, .62, BLACK, BLACK); xb = -3.6 if shape == 'box' else q['prof'][0][0]; o.block(xb-.09, xb+.05, -w+.05, w-.05, .42, .56, BLACK, BLACK); o.block(xb-.02, xb-.005, -.012, .012, .62, 2.6, BLACK, BLACK)
    if not lo: cars.wheels(o, q['axles'], w, .37)
    else: [o.tube((x, s*(w-.25), .37), (x, s*(w+.01), .37), .37, .37, RUB, 8) for x in q['axles'] for s in (-1, 1)]
    o.finish(name+('', 'lo', 'far')[lo])
MO, AR, WS, FR, JP, SL, LB, KU = 'Montserrat-Heavy.ttf', 'Archivo.ttf', 'WorkSans-Heavy.ttf', 'Fredoka-Heavy.ttf', 'NotoSansJP-Heavy.ttf', 'Slab.ttf', 'Lobster.ttf', 'Kufi-Heavy.ttf'
W, Kk = (.68, .68, .67), (.02, .02, .022)
FLEET = dict(
    nyc=[('step', (.105, .045, .016), None, [('ups', FR, .62, -1.6, 1.75, (.80, .42, .01))], [], ('ups', FR, .4, 1.9, (.80, .42, .01))),
         ('box', W, W, [('Fed', AR, .60, -2.0, 1.75, (.075, .012, .26)), ('Ex', AR, .60, -.55, 1.75, (.85, .16, .01))], [], ('FedEx', AR, .3, 2.2, (.075, .012, .26))),
         ('step', W, None, [('U.S. MAIL', AR, .34, -1.3, 2.2, (.015, .05, .22))], [(-3.3, 1.2, 1.28, 1.46, (.015, .05, .22)), (-3.3, 1.2, 1.12, 1.22, (.55, .02, .03))], ('U.S. MAIL', AR, .2, 2.3, (.015, .05, .22))),
         ('van', (.17, .22, .26), None, [('prime', WS, .42, -1.3, 1.55, W)], [], ('prime', WS, .26, 1.7, W))],
    tokyo=[('step', (.62, .54, .36), None, [('クロネコヤマト', JP, .40, -1.2, 1.75, Kk)], [(-3.3, 2.5, .6, 1.25, (.02, .16, .075))], ('ヤマト運輸', JP, .24, 2.1, Kk)),
           ('box', W, (.03, .10, .36), [('佐川急便', JP, .55, -1.15, 1.75, (.03, .10, .36))], [(-3.5, 1.2, 1.0, 1.25, (.03, .10, .36))], ('SAGAWA', AR, .28, 2.2, (.03, .10, .36))),
           ('van', (.55, .015, .015), None, [('〒 郵便', JP, .46, -1.25, 1.55, W)], [], ('郵便', JP, .3, 1.7, W)),
           ('step', W, None, [('まいど便', JP, .42, -1.2, 1.9, (.62, .20, .01))], [(-3.3, 1.2, 1.2, 1.4, (.62, .20, .01))], None)],
    paris=[('van', (.80, .52, .005), None, [('LA POSTE', MO, .34, -1.2, 1.62, (.012, .035, .17))], [], ('LA POSTE', MO, .2, 1.8, (.012, .035, .17))),
           ('van', W, None, [('chronopost', MO, .34, -1.2, 1.7, (.012, .06, .26))], [(-2.9, .3, 1.25, 1.38, (.012, .32, .60))], ('chronopost', MO, .17, 1.8, (.012, .06, .26))),
           ('van', W, None, [('dpd', FR, .52, -1.4, 1.6, (.52, .0, .035))], [(-2.9, -2.2, .9, 2.3, (.52, .0, .035))], ('dpd', FR, .3, 1.7, (.52, .0, .035))),
           ('box', W, W, [('Franprix', MO, .5, -1.15, 1.9, (.82, .19, .01))], [(-3.5, 1.2, 1.0, 1.4, (.82, .19, .01))], None)],
    dubai=[('van', W, None, [('aramex', MO, .42, -1.25, 1.6, (.66, .02, .02))], [], ('aramex', MO, .24, 1.7, (.66, .02, .02))),
           ('van', (.80, .19, .005), None, [('talabat', FR, .46, -1.25, 1.58, W)], [], ('طلبات', KU, .3, 1.7, W)),
           ('van', (.85, .70, .01), None, [('noon', FR, .5, -1.25, 1.58, Kk)], [], ('نون', KU, .3, 1.7, Kk)),
           ('box', W, W, [('Emirates Post', SL, .40, -1.15, 2.0, (.012, .06, .26))], [(-3.5, 1.2, 1.1, 1.35, (.55, .02, .03))], None)],
    helsinki=[('van', (.85, .20, .005), None, [('posti', FR, .52, -1.3, 1.55, W)], [], ('posti', FR, .3, 1.7, W)),
              ('box', W, (.85, .20, .005), [('posti', FR, .8, -1.15, 1.7, (.85, .20, .005))], [], ('posti', FR, .4, 2.0, (.85, .20, .005))),
              ('van', W, None, [('DB SCHENKER', AR, .27, -1.2, 1.7, (.55, .015, .02))], [], ('SCHENKER', AR, .17, 1.8, (.55, .015, .02))),
              ('box', (.02, .11, .42), W, [('Valio', LB, .7, -1.15, 1.75, W)], [], ('Valio', LB, .4, 2.0, W))])
def build(city):
    for i, a in enumerate(FLEET[city]):
        for lo in range(3): van(f'van{i}', *a, lo=lo)
if __name__ == '__main__':
    import bpy; a = sys.argv[sys.argv.index('--')+1:]
    for i, q in enumerate([q for c in (FLEET if a[0] == 'all' else [a[0]]) for q in FLEET[c]]):
        van(f'van{i}', *q); ob = bpy.data.objects[f'van{i}']; ob.location = ((i % 4)*7.6, -(i//4)*9, 0); ob.rotation_euler = (0, 0, .5)
    for m in bpy.data.materials:
        if 'k' in m: k = m['k']; m.use_nodes = True; b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value = (*k[:3], 1); b.inputs['Roughness'].default_value = max(.2, k[3])
    for o in list(bpy.data.objects):
        if o.type in ('LIGHT', 'CAMERA') or o.name == 'Cube': bpy.data.objects.remove(o)
    sc = bpy.context.scene; sun = bpy.data.lights.new('s', 'SUN'); sun.energy = 3; s = bpy.data.objects.new('s', sun); s.rotation_euler = (.7, .2, .4); sc.collection.objects.link(s); w_ = bpy.data.worlds.new('w'); sc.world = w_; w_.use_nodes = True; bg = next((n for n in w_.node_tree.nodes if n.type == 'BACKGROUND'), None); bg and setattr(bg.inputs[1], 'default_value', .8)
    cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; n = (i//4)+1; cam.ortho_scale = 32; c = bpy.data.objects.new('c', cam); c.location = (11.4, -60-(n-1)*4.5, 28); c.rotation_euler = (math.radians(66), 0, 0); sc.collection.objects.link(c); sc.camera = c
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 24; sc.cycles.use_denoising = True; sc.render.resolution_x = 1800; sc.render.resolution_y = 260*n+140; sc.render.filepath = os.path.abspath(a[1]); bpy.ops.render.render(write_still=True)
