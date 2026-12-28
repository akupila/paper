"""Renders the rooms behind the shop windows: twelve kinds, two of each, seen straight through the opening. usage: $BLENDER --background --python scripts/rooms.py
A room is 6 m wide, 3.3 m high and 5 m deep; the camera stands 5 m outside, so that the opening fills the picture exactly. src/shops.ts finds where a line of sight meets the walls of the room and looks that point up in the picture."""
import bpy, math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
W, H, D = 6.0, 3.3, 5.0; CW, CH, COLS, ROWS = 640, 352, 4, 6; tau = math.tau
import people
from helsinki import K
for i in range(4): people.walker(i, False); people.sitter(i, False)
FIG = {o.name: o.data for o in bpy.data.objects if o.name.startswith(('walk', 'guest', 'sit'))}; print('figures', list(FIG))
def material(rgb, rough=.6, glow=0, metal=0):
    m = bpy.data.materials.new('r'); m.use_nodes = True; b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value = (*rgb, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if glow: b.inputs['Emission Color'].default_value = (*rgb, 1); b.inputs['Emission Strength'].default_value = glow
    return m
class Room:
    def __init__(s, seed): s.r = random.Random(seed); s.m = {}; s.g = {}
    def mat(s, *a):
        if a not in s.m: s.m[a] = material(*a); s.g[a] = ([], [])
        return s.g[a]
    def box(s, x0, x1, y0, y1, z0, z1, rgb, rough=.6, glow=0, metal=0):
        V, F = s.mat(tuple(round(c, 3) for c in rgb), rough, glow, metal); o = len(V); V += [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]; F += [tuple(o+i for i in f) for f in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5))]
    def can(s, x, y, z0, z1, r0, r1, rgb, rough=.5, glow=0, metal=0, n=12):
        V, F = s.mat(tuple(round(c, 3) for c in rgb), rough, glow, metal); o = len(V)
        for z, r in ((z0, r0), (z1, r1)): V += [(x+r*math.cos(tau*i/n), y+r*math.sin(tau*i/n), z) for i in range(n)]
        F += [(o+i, o+(i+1) % n, o+n+(i+1) % n, o+n+i) for i in range(n)]+[tuple(o+i for i in range(n))[::-1], tuple(o+n+i for i in range(n))]
    def ball(s, x, y, z, r, rgb, rough=.5, glow=0, sq=1):
        V, F = s.mat(tuple(round(c, 3) for c in rgb), rough, glow, 0); o = len(V); n, k = 12, 7
        for j in range(k+1): a = math.pi*j/k; V += [(x+r*math.sin(a)*math.cos(tau*i/n), y+r*math.sin(a)*math.sin(tau*i/n), z+r*sq*math.cos(a)) for i in range(n)]
        F += [(o+j*n+i, o+(j+1)*n+i, o+(j+1)*n+(i+1) % n, o+j*n+(i+1) % n) for j in range(k) for i in range(n)]
    def pick(s, L): return s.r.choice(L)
    def shell(s, wall, floor, ceil=(.75, .74, .71), planks=False):
        s.box(-W/2-.1, -W/2, 0, D, 0, H, wall, .8); s.box(W/2, W/2+.1, 0, D, 0, H, wall, .8); s.box(-W/2, W/2, D, D+.1, 0, H, wall, .8); s.box(-W/2, W/2, 0, D, H, H+.1, ceil, .9); s.box(-W/2, W/2, 0, D, -.1, 0, floor, .28)
        if planks:
            for i in range(30): x = -3+i*.2; f = s.r.uniform(.8, 1.2); s.box(x+.004, x+.196, 0, D, 0, .004, tuple(c*f for c in floor), .32)
    def downlights(s, tone=(1, .86, .66), nx=4, ny=3, p=26):
        for i in range(nx):
            for j in range(ny): s.can(-3+6*(i+.5)/nx, D*(j+.5)/ny, H-.02, H-.004, .09, .09, tone, .5, p)
    def panels(s, tone=(1, .96, .90), p=7):
        for x in (-1.9, 0, 1.9):
            for y in (1, 2.6, 4.2): s.box(x-.55, x+.55, y-.14, y+.14, H-.03, H-.004, tone, .5, p)
    def pendant(s, x, y, z, rgb=(.05, .05, .05), p=30, r=.17):
        s.can(x, y, z, H, .006, .006, (.02, .02, .02)); s.can(x, y, z-.16, z, r, .04, rgb, .4); s.ball(x, y, z-.15, .06, (1, .74, .42), .5, p)
    def shelf(s, x0, x1, y0, y1, z0, z1, rows, goods, frame=(.25, .16, .10), face='y', back=True):
        """Shelves full of things. `goods(room, a, b, y, z, height)` fills one board; face says which way they look."""
        t = .025
        for i in range(rows+1): z = z0+(z1-z0)*i/rows; s.box(x0, x1, y0, y1, z-t/2, z+t/2, frame)
        (s.box(x0, x1, y1-.02, y1, z0, z1, frame) if face == 'y' else s.box(*((x0, x0+.02) if face == 'x' else (x1-.02, x1)), y0, y1, z0, z1, frame)) if back else None
        a0, a1 = (x0, x1) if face == 'y' else (y0, y1); n = max(1, round((a1-a0)/1.1))
        for i in range(n+1): a = a0+(a1-a0)*i/n; s.box(*((a-t/2, a+t/2, y0, y1) if face == 'y' else (x0, x1, a-t/2, a+t/2)), z0, z1, frame)
        for i in range(rows):
            z = z0+(z1-z0)*i/rows+t/2; h = (z1-z0)/rows-t; a = a0+.03
            while a < a1-.05:
                w, hh, rgb, kind = goods(s, h); w = min(w, a1-.03-a); d = min(.24, (y1-y0 if face == 'y' else x1-x0)-.05)
                if face == 'y': B = (a, a+w*.94, y0+.015, y0+.015+d)
                elif face == 'x': B = (x1-.015-d, x1-.015, a, a+w*.94)
                else: B = (x0+.015, x0+.015+d, a, a+w*.94)
                if rgb: s.can((B[0]+B[1])/2, (B[2]+B[3])/2, z, z+hh, w*.42, w*.42 if kind == 1 else w*.16, rgb, .3, 0, 0, 8) if kind else s.box(*B, z, z+hh, rgb, .5)
                a += w
    def person(s, name, x, y, yaw, z=0):
        me = FIG[name].copy(); cl = s.pick([(.03, .035, .05), (.30, .06, .06), (.55, .52, .46), (.06, .14, .22), (.02, .02, .02), (.25, .22, .12), (.62, .6, .58)])
        for i, q in enumerate(me.materials): k = list(q['k']); me.materials[i] = material(cl if int(k[4]) == 7 or k[:3] == [.8, .8, .8] else tuple(k[:3]), max(.4, k[3]))
        o = bpy.data.objects.new('fig', me); o.location = (x, y, z); o.rotation_euler = (0, 0, yaw); bpy.context.collection.objects.link(o)
    def table(s, x, y, top=(.36, .22, .12), r=.36, laid=True):
        s.can(x, y, .72, .75, r, r, top, .35, 0, 0, 20); s.can(x, y, 0, .72, .03, .03, (.03, .03, .03)); s.can(x, y, 0, .02, .22, .22, (.03, .03, .03))
        if laid: s.can(x+.1, y-.08, .75, .83, .04, .03, (1, .62, .25), .5, 9); s.can(x-.14, y+.1, .75, .765, .12, .12, (.8, .78, .74), .3); s.can(x-.02, y+.16, .75, .92, .03, .036, (.5, .55, .55), .1)
    def chair(s, x, y, dx, dy, rgb=(.12, .07, .04)):
        s.box(x-.2, x+.2, y-.2, y+.2, .43, .47, rgb)
        for a in (-.17, .17):
            for b in (-.17, .17): s.box(x+a-.015, x+a+.015, y+b-.015, y+b+.015, 0, .44, rgb)
        if dx: s.box(x+dx*.18-.02, x+dx*.18+.02, y-.2, y+.2, .47, .88, rgb)
        else: s.box(x-.2, x+.2, y+dy*.18-.02, y+dy*.18+.02, .47, .88, rgb)
    def plant(s, x, y, h=1.5):
        s.can(x, y, 0, .4, .16, .21, (.55, .5, .44)); 
        for _ in range(110): a = s.r.uniform(0, tau); z = s.r.random(); q = s.r.uniform(.03, .36)*(1-.6*abs(z-.45)); s.ball(x+q*math.cos(a), y+q*math.sin(a), .42+z*(h-.42), s.r.uniform(.05, .10), (.035, s.r.uniform(.10, .17), .03), .6, 0, .5)
    def render(s, path):
        for a, (V, F) in s.g.items(): me = bpy.data.meshes.new('m'); me.from_pydata(V, [], F); me.materials.append(s.m[a]); o = bpy.data.objects.new('m', me); bpy.context.collection.objects.link(o)
        L = bpy.data.lights.new('l', 'AREA'); L.shape = 'RECTANGLE'; L.size, L.size_y = 5, 4; L.energy = 110; L.color = s.tone; o = bpy.data.objects.new('l', L); o.location = (0, 2.5, H-.06); bpy.context.collection.objects.link(o); o.visible_camera = False
        bpy.context.scene.render.filepath = path; bpy.ops.render.render(write_still=True)
WOOD, DARK, WHITE = (.32, .19, .10), (.03, .028, .028), (.72, .70, .66)
LABEL = [(.62, .05, .04), (.70, .66, .58), (.75, .42, .04), (.04, .10, .32), (.72, .70, .66), (.05, .22, .09), (.55, .30, .10), (.68, .55, .08), (.08, .30, .42), (.30, .05, .07), (.76, .74, .70), (.35, .16, .06), (.05, .05, .06), (.45, .52, .20), (.60, .20, .22), (.30, .42, .55)]
def bright(r): c = r.choice(LABEL); k = r.uniform(.75, 1.15); return tuple(min(.8, max(.02, v*k*r.uniform(.9, 1.1))) for v in c)
packs = lambda s, h: (s.r.uniform(.10, .26), h*s.r.uniform(.5, .88), bright(s.r) if s.r.random() < .93 else None, 0)
bottles = lambda s, h: (.085, h*s.r.uniform(.6, .85), s.pick([(.05, .12, .04), (.10, .03, .02), (.35, .18, .05), (.5, .5, .45), (.03, .05, .10)]), 2)
books = lambda s, h: (s.r.uniform(.025, .06), h*s.r.uniform(.6, .92), tuple(c*.62+.02 for c in bright(s.r)) if s.r.random() < .95 else None, 0)
folded = lambda s, h: (s.r.uniform(.30, .36), h*s.r.uniform(.3, .75), s.pick([(.6, .58, .54), (.05, .07, .13), (.02, .02, .02), (.35, .10, .08), (.28, .25, .16), (.16, .25, .33)]), 0)
jars = lambda s, h: (s.r.uniform(.06, .12), h*s.r.uniform(.3, .7), s.pick([(.75, .72, .7), (.6, .34, .38), (.8, .8, .8), (.2, .36, .5), (.7, .55, .3), (.12, .3, .2)]), s.pick([0, 1, 1]))
shoes = lambda s, h: (.36, .14, s.pick([(.05, .03, .02), (.6, .58, .55), (.2, .08, .04), (.02, .02, .02)]), 0)
loaves = lambda s, h: (s.r.uniform(.14, .26), h*s.r.uniform(.3, .55), s.pick([(.45, .22, .07), (.55, .30, .11), (.36, .16, .05)]), 1)
def rail(s, x0, x1, y, z=1.55, cols=None):
    s.box(x0, x1, y-.012, y+.012, z, z+.025, (.5, .5, .5), .3, 0, 1); [s.box(x-.012, x+.012, y-.012, y+.012, 0, z, (.5, .5, .5), .3, 0, 1) for x in (x0, x1)]; x = x0+.06; c = bright(s.r)
    while x < x1-.06:
        if s.r.random() < .2: c = s.pick(cols or [(.6, .58, .54), (.05, .07, .13), (.02, .02, .02), (.35, .10, .08), (.28, .25, .16), (.45, .35, .25)])
        s.box(x, x+.035, y-.2, y+.2, z-s.r.uniform(.75, 1.05), z-.05, c, .9); x += s.r.uniform(.045, .075)
def mannequin(s, x, y, rgb):
    s.can(x, y, .02, .9, .02, .02, (.5, .5, .5), .3, 0, 1); s.can(x, y, 0, .02, .2, .2, (.5, .5, .5), .3); s.can(x, y, .55, 1.05, .23, .13, rgb, .9); s.can(x, y, 1.05, 1.45, .13, .20, rgb, .9); s.can(x, y, 1.45, 1.52, .19, .06, rgb, .9); s.ball(x, y, 1.68, .1, (.75, .73, .7), .4, 0, 1.25)
def counter(s, x0, x1, y0, y1, rgb, top, h=1.05): s.box(x0, x1, y0, y1, 0, h, rgb, .6); s.box(x0-.04, x1+.04, y0-.05, y1+.04, h, h+.04, top, .25)
def vitrine(s, x0, x1, y, goods): s.box(x0, x1, y, y+.6, 0, .55, WHITE); s.box(x0, x1, y+.02, y+.6, 1.22, 1.25, (.7, .7, .7), .2); s.shelf(x0, x1, y+.05, y+.55, .57, 1.2, 2, goods, (.75, .74, .7)); s.box(x0, x1, y+.03, y+.05, 1.19, 1.215, (1, .85, .62), .5, 9)
def cafe(s, v):
    s.shell(((.55, .50, .42), (.07, .12, .10))[v], WOOD, planks=True); counter(s, -2.9, .8, 3.5, 4.1, ((.10, .07, .05), (.55, .53, .5))[v], (.5, .3, .16)); s.box(-1.1, -.3, 3.55, 4, 1.09, 1.5, (.55, .55, .56), .2, 0, 1); s.shelf(-2.9, .8, 4.75, 4.98, 1.3, 2.5, 3, jars, WOOD)
    for i in range(3): s.box(-2.7+i*1.15, -1.65+i*1.15, 4.6, 4.63, 2.55, 3.05, (.02, .02, .02)); [s.box(-2.6+i*1.15, -2.6+i*1.15+s.r.uniform(.5, .85), 4.59, 4.6, 2.95-.07*j, 2.97-.07*j, (.7, .68, .6), .5, .5) for j in range(6)]
    for x, y in ((-2.1, 1.1), (.1, 1.4), (2.1, 1.0), (2.2, 2.9)): s.table(x, y); s.chair(x-.6, y, -1, 0); s.chair(x+.6, y, 1, 0)
    for x in (-2.1, -.7, .7, 2.2): s.pendant(x, 2.9, 2.35)
    s.pendant(.1, 1.4, 2.2); s.person('sit0', 1.62, 1.0, 0); s.person('sit1', 2.72, 1.0, math.pi); s.person('walk3', -.9, 4.4, -math.pi/2); s.person('walk0', -.2, 2.9, math.pi/2) if v else s.person('sit3', -.4, 1.4, 0)
def restaurant(s, v):
    s.shell(((.28, .06, .05), (.44, .37, .28))[v], (.16, .09, .05), (.5, .47, .42), planks=True); s.box(-3, 3, 4.6, 5, 0, .5, (.25, .05, .04), .8); s.box(-3, 3, 4.85, 5, .5, 1.05, (.25, .05, .04), .8)
    for i in range(5): s.box(-2.6+i*1.15, -1.85+i*1.15, 4.96, 4.99, 1.5, 2.3, (.4, .27, .1), .4); s.box(-2.54+i*1.15, -1.91+i*1.15, 4.94, 4.965, 1.56, 2.24, tuple(c*.4 for c in bright(s.r)))
    for k, (x, y) in enumerate(((-2.2, .95), (0, .95), (2.2, .95), (-1.1, 2.4), (1.2, 2.4), (-2.2, 3.9), (0, 3.9), (2.2, 3.9))):
        s.box(x-.42, x+.42, y-.36, y+.36, .72, .75, (.8, .78, .74), .7); s.box(x-.42, x+.42, y-.36, y-.35, .45, .72, (.8, .78, .74), .7); s.can(x, y, 0, .7, .03, .03, DARK); s.can(x, y, .75, .85, .035, .035, (1, .55, .2), .5, 14); [s.can(x+a, y+b, .755, .77, .11, .11, (.7, .68, .66), .2) or s.can(x+a*.6, y+b+.14, .75, .93, .03, .04, (.45, .05, .06) if s.r.random() < .5 else (.5, .55, .55), .1) for a, b in ((-.25, 0), (.25, 0))]; s.chair(x-.72, y, -1, 0, (.08, .04, .025)); s.chair(x+.72, y, 1, 0, (.08, .04, .025))
        if k in ((0, 3, 4, 7), (1, 2, 4, 5))[v]: s.person(f'sit{k % 4}', x-.62, y, 0); s.person(f'sit{(k+1) % 4}', x+.62, y, math.pi)
        s.pendant(x, y, 2.15, (.5, .12, .05) if v else (.05, .05, .05), 34)
    s.person('walk2', .55, 3.2, -math.pi/2)
def clothes(s, v):
    s.shell((WHITE, (.10, .10, .105))[v], ((.42, .40, .37), WOOD)[v], planks=bool(v)); s.shelf(-2.9, 2.9, 4.6, 4.98, .3, 2.5, 5, folded, ((.6, .58, .54), (.12, .08, .05))[v])
    rail(s, -2.8, -1.3, 2.9); rail(s, 1.3, 2.8, 2.9); s.box(-.7, .7, 2.3, 3.3, .75, .8, WOOD); [s.box(a, a+.05, b, b+.05, 0, .75, WOOD) for a in (-.7, .65) for b in (2.3, 3.25)]
    for i in range(3):
        for j in range(2): s.box(-.6+i*.42, -.26+i*.42, 2.4+j*.42, 2.72+j*.42, .8, .8+s.r.uniform(.05, .2), folded(s, .3)[2])
    for i, x in enumerate((-2.1, -1.35, 1.5, 2.25)): s.box(x-.34, x+.34, .5, 1.1, 0, .12, WHITE); mannequin(s, x, .8, s.pick([(.45, .06, .06), (.02, .02, .025), (.6, .55, .45), (.06, .10, .2), (.3, .26, .14)]))
    s.downlights((1, .9, .76), 5, 3, 34); s.person('walk1', .2, 3.9, 2.2)
def grocery(s, v):
    s.shell(WHITE, (.55, .54, .51)); s.panels(p=11)
    for i in range(5): x = -2.95+i*1.2; s.box(x, x+1.14, 4.95, 5, .1, 2.3, (.9, .95, 1), .5, 1.6); s.shelf(x, x+1.14, 4.5, 4.9, .15, 2.25, 6, bottles if i % 2 else packs, (.7, .7, .7), back=False); s.box(x, x+1.14, 4.46, 4.92, 2.28, 2.6, ((.7, .08, .06), (.05, .35, .16))[v], .5, .5)
    for x in ((-1.5, 1.2) if v else (-1.7, .1, 1.9)): s.shelf(x-.3, x, 1.3, 4, .12, 1.65, 5, packs, (.7, .7, .68), 'X'); s.shelf(x, x+.3, 1.3, 4, .12, 1.65, 5, packs, (.7, .7, .68), 'x'); s.shelf(x-.3, x+.3, 1.0, 1.28, .12, 1.5, 4, packs, (.7, .7, .68))
    s.shelf(-2.98, -2.7, .8, 4.4, .12, 2.1, 6, packs, (.7, .7, .68), 'x'); s.shelf(2.7, 2.98, .8, 4.4, .12, 2.1, 6, packs, (.7, .7, .68), 'X')
    for i in range(6): s.box(-2.7+i*.42, -2.32+i*.42, .25, .6, .5, .62, (.4, .27, .14)); [s.ball(-2.62+i*.42+a*.11, .32+b*.12, .66, .055, ((.6, .06, .04), (.75, .32, .03), (.3, .45, .06), (.7, .6, .08), (.08, .25, .05), (.4, .05, .1))[i]) for a in range(3) for b in range(3)]
    s.person('walk0', -.75, 2.2, .7)
def pharmacy(s, v):
    s.shell(WHITE, (.6, .6, .58)); s.panels((.95, .98, 1), 9); s.shelf(-2.9, 2.9, 4.65, 4.98, .9, 2.6, 5, jars, (.75, .75, .73)); s.box(-2.9, 2.9, 4.6, 4.64, 2.62, 2.95, ((.05, .45, .22), (.75, .72, .7))[v], .5, 1.2); counter(s, -1.8, 1.8, 3.3, 3.8, WHITE, (.7, .7, .7))
    s.shelf(-2.98, -2.7, .4, 4.3, .2, 2.2, 6, jars, (.75, .75, .73), 'x'); s.shelf(2.7, 2.98, .4, 4.3, .2, 2.2, 6, jars, (.75, .75, .73), 'X')
    for x in (-1.2, 1.2): s.shelf(x-.6, x+.6, 1.5, 1.8, .15, 1.4, 4, jars, (.75, .75, .73))
    s.person('walk3', .2, 4.2, -math.pi/2); s.person('walk2', .1, 2.7, math.pi/2)
def bank(s, v):
    s.shell(((.60, .58, .54), (.45, .48, .52))[v], (.40, .38, .35)); s.panels(p=7); s.box(-3, 3, 4.9, 4.97, 0, 2.6, ((.30, .18, .10), (.06, .12, .22))[v]); s.box(-1.2, 1.2, 4.86, 4.9, 1.9, 2.3, (.9, .9, .9), .5, 1.4); counter(s, -2.2, 2.2, 3.8, 4.4, (.5, .48, .45), (.15, .13, .12), 1.1)
    for x in (-2.75, -2.15, -1.55): s.box(x-.27, x+.27, 2.0, 2.5, 0, 1.6, (.35, .36, .38), .4); s.box(x-.18, x+.18, 1.98, 2.0, 1.1, 1.4, (.25, .5, .9), .5, 2.6)
    s.box(1.0, 2.6, 1.4, 2.1, 0, .42, (.10, .12, .16), .8); s.box(1.0, 2.6, 2.0, 2.2, .42, .85, (.10, .12, .16), .8); s.plant(2.7, 3.1, 1.7); s.plant(.6, .7, 1.2); s.person('walk0', -2.1, 1.4, math.pi/2)
def bakery(s, v):
    s.shell(((.62, .55, .42), (.60, .40, .36))[v], (.45, .42, .37)); s.downlights((1, .8, .55), 4, 3, 30); vitrine(s, -2.6, 1.9, 2.4, loaves if not v else lambda q, h: (.13, h*.5, q.pick([(.7, .25, .28), (.75, .68, .5), (.25, .11, .05), (.72, .5, .15)]), 1)); s.shelf(-2.9, 2.9, 4.6, 4.98, .8, 2.6, 4, loaves if not v else jars, WOOD)
    for i in range(9): s.can(-2.7+i*.1, .7, .55, 1.25, .035, .035, (.50, .26, .09)); s.box(-2.85, -1.8, .55, .85, .3, .62, WOOD)
    s.table(1.7, 1.0); s.chair(1.1, 1.0, -1, 0); s.chair(2.3, 1.0, 1, 0); s.person('walk1', -.6, 3.6, -math.pi/2); s.person('walk0', -.5, 1.7, math.pi/2)
    for x in (-1.8, -.3, 1.2): s.pendant(x, 2.7, 2.4, (.6, .5, .35))
def bookshop(s, v):
    s.shell(((.12, .20, .17), (.55, .5, .42))[v], WOOD, planks=True); s.downlights((1, .82, .58), 4, 3, 24); s.shelf(-2.95, 2.95, 4.6, 4.98, .1, 2.8, 8, books, (.20, .11, .06)); s.shelf(-2.98, -2.66, .5, 4.5, .1, 2.6, 7, books, (.20, .11, .06), 'x'); s.shelf(2.66, 2.98, .5, 4.5, .1, 2.6, 7, books, (.20, .11, .06), 'X')
    for y in (.8, 2.5):
        for x in (-1.3, 1.2):
            s.box(x-.8, x+.8, y-.4, y+.4, .0, .78, (.26, .15, .08))
            for i in range(6):
                for j in range(3): s.box(x-.74+i*.25, x-.54+i*.25, y-.34+j*.25, y-.18+j*.25, .78, .78+s.r.uniform(.02, .2), bright(s.r))
    s.person('walk2', -.1, 1.7, 1.2); s.person('walk1', 1.9, 3.7, math.pi/2)
def tech(s, v):
    s.shell((WHITE, (.08, .09, .11))[v], (.45, .44, .42)); s.panels((.93, .97, 1), 11)
    for i in range(3): x = -2.0+i*2; s.box(x-.85, x+.85, 4.93, 4.98, 1.2, 2.2, s.pick([(.10, .30, .62), (.62, .30, .12), (.12, .40, .34)]), .3, 1.5); s.box(x-.9, x+.9, 4.96, 5, 1.15, 2.25, DARK)
    for y in (1.2, 3.1):
        for x in (-1.6, 1.6):
            s.box(x-1.1, x+1.1, y-.4, y+.4, .84, .9, (.5, .34, .2), .4); [s.box(x+a-.04, x+a+.04, y-.3, y+.3, 0, .84, (.5, .34, .2)) for a in (-1, 1)]
            for i in range(5): u = x-.85+i*.42; s.box(u-.13, u+.13, y+.05, y+.07, .92, 1.12, (.45, .62, .85) if s.r.random() < .6 else bright(s.r), .3, 1.5); s.box(u-.13, u+.13, y-.14, y+.04, .9, .91, (.4, .4, .42), .3)
    s.person('walk0', .1, 2.1, 0); s.person('walk3', -1.4, 2.4, math.pi/2)
def bar(s, v):
    s.shell(((.10, .055, .035), (.04, .06, .09))[v], (.10, .055, .03), (.10, .08, .07), planks=True); s.box(-2.8, 2.0, 4.95, 5, 1.1, 2.6, (1, .55, .2) if not v else (.9, .45, .55), .5, 1.5); s.shelf(-2.8, 2.0, 4.6, 4.85, 1.1, 2.6, 4, bottles, (.10, .05, .03), back=False); counter(s, -2.8, 2.0, 3.2, 3.8, (.16, .08, .04), (.25, .13, .06), 1.1)
    for i in range(6): x = -2.4+i*.8; s.can(x, 2.8, .72, .78, .17, .17, (.2, .04, .03)); s.can(x, 2.8, 0, .72, .02, .02, DARK)
    for x in (-2, -.4, 1.2): s.pendant(x, 3.4, 2.25, (.4, .25, .06), 40)
    for x, y in ((-1.9, .9), (.3, 1.0), (2.2, 1.1)): s.table(x, y, (.15, .08, .04)); s.chair(x-.6, y, -1, 0); s.chair(x+.6, y, 1, 0); s.person(f'sit{s.r.randrange(4)}', x-.55, y, 0); s.person(f'sit{s.r.randrange(4)}', x+.55, y, math.pi)
    s.person('walk2', -1.2, 4.2, -math.pi/2); s.person('walk0', .5, 2.7, math.pi/2)
def salon(s, v):
    s.shell(((.66, .62, .58), (.30, .33, .30))[v], (.38, .36, .33)); s.downlights((1, .94, .84), 5, 3, 28)
    for i in range(4): x = -2.2+i*1.45; s.box(x-.42, x+.42, 4.93, 4.96, .9, 2.3, (.35, .38, .4), .06, 0, 1); s.box(x-.46, x+.46, 4.965, 4.98, .86, 2.34, (1, .92, .8), .5, 3); s.box(x-.45, x+.45, 4.6, 4.93, .78, .84, WHITE); s.box(x-.28, x+.28, 3.6, 4.1, .45, .58, DARK, .4); s.box(x-.28, x+.28, 3.5, 3.6, .55, 1.05, DARK, .4); s.can(x, 3.85, 0, .45, .05, .05, (.6, .6, .6), .2, 0, 1)
    s.box(-2.8, -1.2, .7, 1.3, 0, .42, (.35, .12, .10), .8); s.box(-2.8, -1.2, .55, .7, .42, .8, (.35, .12, .10), .8); counter(s, .8, 2.4, 1.2, 1.7, WHITE, WOOD); s.plant(2.7, .5, 1.4); s.person('walk1', -.4, 3.4, math.pi/2)
def hotel(s, v):
    s.shell(((.42, .32, .22), (.50, .47, .43))[v], (.50, .46, .40)); s.downlights((1, .80, .55), 5, 4, 26); s.box(-2, 2, 4.9, 4.97, 0, 3.1, (.18, .10, .06)); counter(s, -1.8, 1.8, 3.6, 4.2, (.35, .22, .12), (.65, .62, .58), 1.1); s.box(-1.8, 1.8, 3.57, 3.6, .08, .12, (1, .75, .45), .5, 9)
    for x in (-2.55, 2.55): s.can(x, 4.5, 0, 1.3, .02, .02, (.6, .45, .2), .3, 0, 1); s.can(x, 4.5, 1.3, 1.7, .22, .15, (1, .72, .42), .5, 5)
    for sx in (-1, 1): s.box(sx*1.9-.75, sx*1.9+.75, 1.2, 1.9, .1, .44, (.10, .13, .16) if v else (.4, .34, .27), .85); s.box(sx*1.9-.75, sx*1.9+.75, 1.85, 2.05, .44, .85, (.10, .13, .16) if v else (.4, .34, .27), .85); s.plant(sx*2.7, .6, 1.9)
    s.can(0, 1.8, 2.5, 2.9, .55, .55, (1, .80, .52), .5, 5, 0, 24); s.person('walk3', -.5, 4.45, -math.pi/2); s.person('walk0', .4, 3.0, math.pi/2)
KINDS = [cafe, restaurant, clothes, grocery, pharmacy, bank, bakery, bookshop, tech, bar, salon, hotel]
if __name__ == '__main__':
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = int(os.environ.get('SAMPLES', 96)); sc.cycles.use_denoising = True; sc.cycles.max_bounces = 6; sc.render.resolution_x, sc.render.resolution_y = CW, CH; sc.view_settings.view_transform = 'Standard'; sc.render.image_settings.file_format = 'PNG'
    try: p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'METAL'; p.get_devices(); [setattr(d, 'use', True) for d in p.devices]; sc.cycles.device = 'GPU'
    except Exception as e: print('on the processor', e)
    sc.world = bpy.data.worlds.new('w'); cam = bpy.data.cameras.new('c'); cam.sensor_width = 36; cam.lens = 36*D/W; C = bpy.data.objects.new('c', cam); C.location = (0, -D, H/2); C.rotation_euler = (math.pi/2, 0, 0); cam.clip_start = 1; os.makedirs('data/rooms', exist_ok=True)
    only = os.environ.get('ONLY')
    for i, f in enumerate(KINDS):
        for v in range(2):
            if only and f.__name__ not in only.split(','): continue
            for o in list(bpy.data.objects): 
                if o is not C: bpy.data.objects.remove(o)
            if C.name not in sc.collection.objects: sc.collection.objects.link(C)
            sc.camera = C; r = Room(i*10+v); r.tone = (1, .95, .88) if f in (grocery, pharmacy, tech, bank) else (1, .80, .58); f(r, v); r.render(os.path.abspath(f'data/rooms/{i:02d}{v}.png')); print('room', f.__name__, v, flush=True)
