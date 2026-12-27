"""What is on in the summer evening: a concert stage (Champ-de-Mars, Burj Park), the film screen on the lawn of the Battery, the Bon dance at Zojo-ji. Called from build_landmarks.py through monuments.py.
The front is -y. Who comes to watch is placed by scripts/streetlife.py, the moving lights are in src/show.ts."""
from helsinki import *
from blendkit import LIGHTS
from christmas import bulb, BULB
TRUSS = mat((.34, .35, .36), .4); DECK_ = mat((.035, .035, .038), .7); BLACKC = mat((.018, .018, .02), .9); SKIRT = mat((.03, .03, .034), .95); CASE = mat((.05, .05, .052), .5); SPOT = mat((3.0, 2.2, 1.5), .5, SIGN); MESH = mat((.10, .10, .105), .6); ROOFC = mat((.16, .165, .17), .7)
REDW = [mat((.52, .03, .025), .8), mat((.78, .76, .72), .8)]; WOODN = mat((.42, .26, .13), .7); PAPER = mat((.62, .15, .055), .6, SIGN); PAPERW = mat((.66, .40, .21), .6, SIGN); TATAMI = mat((.34, .28, .15), .9); SHOPIN = mat((.42, .25, .12), .6, SIGN); SKINS = mat((.16, .05, .03), .6)
def halo(name, p): LIGHTS.setdefault(name, []).extend((round(p[0], 2), round(p[2], 2), round(-p[1], 2)))
def truss(o, a, b, w=.42, step=.8, m=TRUSS):
    """Square lattice girder from a to b."""
    a, b = Vector(a), Vector(b); d = (b-a); L = d.length; d.normalize(); u = d.cross(Vector((0, 0, 1))) if abs(d.z) < .9 else Vector((1, 0, 0)); u.normalize(); v = d.cross(u); C = [u*(s*w/2)+v*(t*w/2) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for c in C: o.tube(a+c, b+c, .03, .03, m, 4, False)
    n = max(1, int(L/step))
    for i in range(n):
        for j in range(4): p, q = (C[j], C[(j+1) % 4]) if i % 2 else (C[(j+1) % 4], C[j]); o.tube(a+d*(L*i/n)+p, a+d*(L*(i+1)/n)+q, .016, .016, m, 3, False)
def stage():
    """18 by 11 m deck under a truss roof, with line arrays, side screens and the backline of a band."""
    o = K(); R = o.R; W, D, Z, H = 9.0, 11.0, 1.6, 10.4
    o.block(-W, W, 0, D, 0, Z, SKIRT, DECK_); o.block(-W-5.5, -W-.1, 1.5, 8, 0, Z, SKIRT, DECK_); o.block(W+.1, W+5.5, 1.5, 8, 0, Z, SKIRT, DECK_)
    for i in range(12): x = -8.2+i*1.49; o.block(x-.6, x+.6, -1.15, -.25, 0, .95, CASE); [o.tube((x+s*.29, -1.16, .48), (x+s*.29, -1.19, .48), .24, .24, BLACKC, 12) for s in (-1, 1)]        # subwoofers along the front
    for s in (-1, 1):
        for y in (.4, D-.4): truss(o, (s*(W+.45), y, 0), (s*(W+.45), y, H+.6)); o.block(s*(W+.45)-.8, s*(W+.45)+.8, y-.8, y+.8, 0, .35, CASE)
        truss(o, (s*(W+.45), .4, H), (s*(W+.45), D-.4, H))
    for y in (.4, 3.7, 7.0, D-.4): truss(o, (-W-.45, y, H), (W+.45, y, H))
    o.poly([(-W-1.2, -.8, H+.7), (W+1.2, -.8, H+.7), (W+1.2, D/2, H+2.1), (-W-1.2, D/2, H+2.1)], ROOFC); o.poly([(-W-1.2, D+.6, H+.7), (-W-1.2, D/2, H+2.1), (W+1.2, D/2, H+2.1), (W+1.2, D+.6, H+.7)], ROOFC)
    for s in (-1, 1): o.poly([(s*(W+1.2), -.8, H+.7), (s*(W+1.2), D/2, H+2.1), (s*(W+1.2), D+.6, H+.7)], ROOFC); o.poly([(s*(W+.5), .8, Z), (s*(W+.5), D-.5, Z), (s*(W+.5), D-.5, H), (s*(W+.5), .8, H)], MESH)
    for y, m in ((-.8, ROOFC), (D+.6, ROOFC)): o.poly([(-W-1.2, y, H+.2), (W+1.2, y, H+.2), (W+1.2, y, H+.7), (-W-1.2, y, H+.7)], m)
    o.poly([(-W-.4, D-.2, Z), (W+.4, D-.2, Z), (W+.4, D-.2, H), (-W-.4, D-.2, H)], BLACKC)
    # screens; the pictures on them move and are drawn in src/show.ts
    for s in (-1, 1): x = s*(W+3.3); truss(o, (x-2.3, 3, 0), (x-2.3, 3, 8.9)); truss(o, (x+2.3, 3, 0), (x+2.3, 3, 8.9)); truss(o, (x-2.3, 3, 8.8), (x+2.3, 3, 8.8)); o.block(x-2.5, x+2.5, 2.62, 2.75, 4.1, 7.5, BLACKC)
    for s in (-1, 1):      # line arrays, curving in towards the front rows
        a, y, z = 0, -.3, H-.6; o.tube((s*(W+.45), .2, H), (s*(W+.45), y, H), .04, .04, TRUSS, 4)
        for i in range(9):
            q = Vector((0, math.sin(a), -math.cos(a)))*.36; c = Vector((s*(W+.45), y, z)); f = Vector((0, -math.cos(a), -math.sin(a))); P = [c+Vector((t*.62, 0, 0))+f*u+q*k for t, u, k in ((-1, .32, 0), (1, .32, 0), (1, .32, .94), (-1, .32, .94), (-1, -.3, 0), (1, -.3, 0), (1, -.3, .94), (-1, -.3, .94))]
            for g in ((0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (3, 2, 6, 7), (0, 3, 7, 4), (1, 5, 6, 2)): o.poly([P[k] for k in g], CASE)
            y += q.y; z += q.z; a += .055
    for y, n in ((.25, 11), (3.6, 8), (6.9, 8)):       # lamps on the trusses
        for i in range(n): x = -W+1.0+(2*W-2.0)*i/(n-1); o.block(x-.14, x+.14, y-.16, y+.16, H-.95, H-.4, CASE); o.poly([(x-.12, y-.17, H-.97), (x+.12, y-.17, H-.97), (x+.12, y+.13, H-1.0), (x-.12, y+.13, H-1.0)], SPOT); halo('stage', (x, y-.1, H-1.0)) if i % 2 == 0 else None
    for i in range(10): x = -7.2+i*1.6; o.block(x-.13, x+.13, D-1.5, D-1.24, Z, Z+.4, CASE); o.poly([(x-.11, D-1.51, Z+.1), (x+.11, D-1.51, Z+.1), (x+.11, D-1.51, Z+.34), (x-.11, D-1.51, Z+.34)], SPOT)
    # drums on their riser, amplifiers, keyboard, monitors, microphones
    o.block(-1.6, 1.6, 6.2, 8.9, Z, Z+.5, SKIRT, DECK_); z = Z+.5; o.tube((0, 6.9, z+.34), (0, 7.45, z+.34), .30, .30, REDW[0], 16); o.tube((0, 6.88, z+.34), (0, 6.90, z+.34), .28, .28, REDW[1], 16)
    for x, y, h, r, d in ((-.38, 7.2, .72, .17, .22), (.12, 7.15, .75, .17, .22), (.72, 7.9, .30, .22, .40), (-.62, 7.95, .55, .19, .15)): o.tube((x, y, z+h), (x, y, z+h+d), r, r, REDW[0], 14); o.poly([(x+r*math.cos(tau*i/12), y+r*math.sin(tau*i/12), z+h+d+.01) for i in range(12)], REDW[1])
    for x, y, h, r in ((-.95, 7.4, 1.15, .24), (.85, 7.25, 1.25, .25), (-1.05, 8.1, .85, .19)): o.tube((x, y, z), (x, y, z+h), .015, .015, STEEL, 5); o.tube((x, y, z+h), (x, y, z+h+.025), r, .02, GOLD, 14)
    for x, y in ((-5.2, 7.2), (-4.2, 7.3), (4.4, 7.2), (5.5, 7.1)): o.block(x-.40, x+.40, y, y+.40, Z, Z+.78, CASE); o.block(x-.38, x+.38, y+.05, y+.35, Z+.78, Z+1.05, BLACKC); o.poly([(x-.34, y-.01, Z+.08), (x+.34, y-.01, Z+.08), (x+.34, y-.01, Z+.70), (x-.34, y-.01, Z+.70)], MESH)
    o.block(2.6, 3.9, 4.2, 4.6, Z+.88, Z+1.0, BLACKC, REDW[1]); [o.tube((x, 4.4, Z), (x, 4.4, Z+.9), .03, .03, CASE, 5) for x in (2.8, 3.7)]
    for x in (-4.4, 0, 4.4): o.tube((x, 1.75, Z), (x, 1.75, Z+1.5), .013, .013, STEEL, 5); o.tube((x, 1.75, Z+1.5), (x, 1.95, Z+1.58), .02, .035, BLACKC, 6); o.poly([(x-.35, .5, Z+.02), (x+.35, .5, Z+.02), (x+.3, .85, Z+.38), (x-.3, .85, Z+.38)], CASE); o.poly([(x-.35, .5, Z), (x-.3, .85, Z+.38), (x+.3, .85, Z+.38), (x+.35, .5, Z)], CASE)
    for i in range(18): x = -9.6+i*1.13; o.tube((x, -2.6, 0), (x, -2.6, 1.12), .024, .024, GALV, 5); o.tube((x, -2.6, 1.12), (x+1.13, -2.6, 1.12), .024, .024, GALV, 5); o.poly([(x, -2.6, .1), (x+1.13, -2.6, .1), (x+1.13, -2.6, .98), (x, -2.6, .98)], MESH)      # crowd barrier
    with o.at(0, -34, 0): truss(o, (-2.5, 0, 0), (-2.5, 0, 4.2)); truss(o, (2.5, 0, 0), (2.5, 0, 4.2)); truss(o, (-2.5, 2.6, 0), (-2.5, 2.6, 4.2)); truss(o, (2.5, 2.6, 0), (2.5, 2.6, 4.2)); o.block(-2.8, 2.8, -.3, 2.9, 3.6, 3.75, ROOFC); o.block(-2.4, 2.4, 0, 2.6, 0, .5, SKIRT, DECK_); o.block(-1.9, 1.9, 1.7, 2.4, .5, 1.45, CASE); o.poly([(-1.7, 1.69, 1.5), (1.7, 1.69, 1.5), (1.7, 2.3, 1.75), (-1.7, 2.3, 1.75)], mat((.16, .30, .42), .5, SIGN))      # mixing desk
    o.finish('stage')
def film():
    """The lawn's screen on its scaffold, with a speaker tower on either side."""
    o = K(); w, z0, z1 = 6.2, 2.4, 9.4
    o.block(-w-.25, w+.25, .02, .35, z0-.25, z1+.25, BLACKC)
    for x in (-w-.5, -w/3, w/3, w+.5): truss(o, (x, .7, 0), (x, .7, z1+.4)); truss(o, (x, 3.2, 0), (x, .8, 6.4)); o.block(x-.6, x+.6, 2.7, 3.7, 0, .5, CASE)
    for z in (z0-.6, z1+.45): truss(o, (-w-.5, .7, z), (w+.5, .7, z))
    for s in (-1, 1): o.block(s*8.2-.55, s*8.2+.55, -.5, .5, 0, 3.4, CASE); [o.tube((s*8.2, -.51, .5+i*.8), (s*8.2, -.54, .5+i*.8), .28, .28, BLACKC, 12) for i in range(4)]
    o.finish('film')
def lantern(o, p, r=.17, m=PAPER):
    x, y, z = p; h = r*1.25; o.rev([(r*.5, z-h), (r*.92, z-h*.55), (r, z), (r*.92, z+h*.55), (r*.5, z+h)], m, 8, (x, y)); o.tube((x, y, z+h), (x, y, z+h+.05), r*.55, r*.55, BLACKC, 8); o.tube((x, y, z-h-.05), (x, y, z-h), r*.5, r*.5, BLACKC, 8)
def matsuri():
    """Bon Odori: the drummers' tower with striped curtains, strings of paper lanterns to a ring of poles, and two rows of food stalls. The long axis (x) runs from the hall to the gate."""
    o = K(); R = o.R
    for x in (-1.9, 1.9):
        for y in (-1.9, 1.9): o.tube((x, y, 0), (x, y, 6.6), .11, .10, WOODN, 8)
    def curtain(r, z0, z1, n=9):
        for a in range(4):
            c, e = [(1, 0), (0, 1), (-1, 0), (0, -1)][a]; f = lambda u: (c*r-e*u, e*r+c*u)
            for i in range(n): u0, u1 = -r+2*r*i/n, -r+2*r*(i+1)/n; o.poly([(*f(u0), z0), (*f(u1), z0), (*f(u1), z1), (*f(u0), z1)], REDW[i % 2])
    o.block(-2.5, 2.5, -2.5, 2.5, 2.35, 2.5, WOODN); curtain(2.05, .15, 2.3); curtain(2.52, 2.05, 2.5, 13); [o.tube((x*2.45, y*2.45, 2.5), (x*2.45, y*2.45, 3.3), .05, .05, WOODN, 6) for x in (-1, 1) for y in (-1, 1)]
    for a in range(4): c, e = [(1, 0), (0, 1), (-1, 0), (0, -1)][a]; o.tube((c*2.45-e*2.45, e*2.45+c*2.45, 3.3), (c*2.45+e*2.45, e*2.45-c*2.45, 3.3), .045, .045, WOODN, 6)
    o.hip(-2.9, 2.9, -2.9, 2.9, 6.2, 7.9, DARK); o.hip(-2.9, 2.9, -2.9, 2.9, 6.18, 6.2, WOODN, .1); curtain(2.25, 5.65, 6.2, 11)
    with o.at(0, 0, 2.5): o.tube((-.55, 0, 1.15), (.55, 0, 1.15), .47, .47, SKINS, 18); o.tube((-.57, 0, 1.15), (-.55, 0, 1.15), .43, .43, REDW[1], 18); o.tube((.55, 0, 1.15), (.57, 0, 1.15), .43, .43, REDW[1], 18); [o.tube((x, y, 0), (x*.6, y*.6, .75), .05, .05, WOODN, 5) for x in (-.5, .5) for y in (-.4, .4)]
    n = 12; r1 = 17.5
    for i in range(n):
        a = tau*(i+.5)/n; p = Vector((r1*math.cos(a), r1*math.sin(a), 4.3)); q = Vector((2.7*math.cos(a), 2.7*math.sin(a), 6.35)); b = tau*(i+1.5)/n; nx = Vector((r1*math.cos(b), r1*math.sin(b), 4.3)); o.tube((p.x, p.y, 0), p, .05, .04, WOODN, 6)
        for u, v, k, sag in ((q, p, 15, 1.1), (p, nx, 9, .45)):
            at = lambda t: u+(v-u)*t-Vector((0, 0, 4*sag*t*(1-t))); T = [at(j/8) for j in range(9)]; [o.tube(c, d, .012, .012, BLACKC, 3, False) for c, d in zip(T, T[1:])]
            for j in range(k): c = at((j+.5)/k); lantern(o, (c.x, c.y, c.z-.28), .17, PAPER if (i+j) % 3 else PAPERW); halo('matsuri', (c.x, c.y, c.z-.28)) if j % 5 == 1 else None
    for i in range(8): a = tau*i/8; lantern(o, (3.0*math.cos(a), 3.0*math.sin(a), 5.75), .24, PAPERW); halo('matsuri', (3.0*math.cos(a), 3.0*math.sin(a), 5.75))
    roofs = [mat(c, .75) for c in ((.55, .035, .03), (.62, .42, .04), (.03, .10, .34), (.70, .68, .64), (.05, .26, .12), (.60, .16, .03))]; goods = [mat(c, .6) for c in ((.50, .06, .03), (.55, .32, .05), (.10, .30, .08), (.60, .55, .45), (.30, .10, .30))]
    for s in (-1, 1):       # yatai, their counters towards the dancers
        for i in range(13):
            x = -27+i*4.0
            with o.at(x, s*25.5, 0, 0 if s > 0 else math.pi):
                m = roofs[(i*5+(s > 0)*2) % 6]; [o.tube((a, b, 0), (a, b, 2.5), .03, .03, GALV, 5) for a in (-1.5, 1.5) for b in (-1.1, 1.1)]
                o.poly([(-1.7, -1.5, 2.35), (1.7, -1.5, 2.35), (1.7, .2, 3.05), (-1.7, .2, 3.05)], m); o.poly([(-1.7, 1.3, 2.45), (-1.7, .2, 3.05), (1.7, .2, 3.05), (1.7, 1.3, 2.45)], m)
                for j in range(8): o.poly([(-1.7+j*.425, -1.5, 1.98), (-1.7+j*.425+.425, -1.5, 1.98), (-1.7+j*.425+.425, -1.5, 2.36), (-1.7+j*.425, -1.5, 2.36)], m if j % 2 else REDW[1])
                o.block(-1.5, 1.5, -1.1, -.5, 0, .86, m, WOODN); o.poly([(-1.5, 1.1, .1), (1.5, 1.1, .1), (1.5, 1.1, 2.4), (-1.5, 1.1, 2.4)], SHOPIN)
                for j in range(10): u = -1.35+j*.29; o.block(u, u+.21, -1.0, -.65, .86, .86+R.uniform(.05, .24), R.choice(goods))
                for u in (-.8, .8): bulb(o, (u, -.8, 2.2), .06); 
                halo('matsuri', o.M @ Vector((0, -1.0, 2.15)))
    o.finish('matsuri')
DUBAI = PARIS = [stage]; NYC = [film]; TOKYO = [matsuri]
