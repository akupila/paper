"""Lower Manhattan's landmarks that the map only outlines: the spire of One World Trade Center, the Brooklyn and Manhattan Bridges, the Oculus and the 9/11 Memorial. All in world coordinates, x east and y north, so they stand at the origin.
The glass of One World Trade Center itself is built in build_city.py, where it gets the same windows as every other tower."""
from monuments import *
UP = Vector((0, 0, 1))
def arch_wall(o, x0, x1, z0, spring, apex, top, y0, y1, m, pointed=True, n=8):
    """The part of a wall above an arched opening from x0 to x1, y0 to y1 thick, up to `top` (a function of x or a number)."""
    T = top if callable(top) else (lambda x: top); c, w = (x0+x1)/2, (x1-x0)/2; H = apex-spring
    def z(x):
        u = min(1, abs(x-c)/w)
        if pointed: R = (w*w+H*H)/(2*w); return spring+math.sqrt(max(0, R*R-(u*w+R-w)**2))
        return spring+H*math.sqrt(max(0, 1-u*u))
    X = [c-w*math.cos(math.pi*i/(2*n)) for i in range(2*n+1)]
    for a, b in zip(X, X[1:]):
        for y, s in ((y0, 1), (y1, -1)): q = [(a, y, z(a)), (b, y, z(b)), (b, y, T(b)), (a, y, T(a))]; o.poly(q[::s], m)
        o.poly([(a, y0, z(a)), (a, y1, z(a)), (b, y1, z(b)), (b, y0, z(b))], m)
def beam_(o, a, b, w, m, h=None):
    a, b = Vector(a), Vector(b); d = b-a; L = d.length; e = d/L; s = (e.cross(UP) if abs(e.z) < .98 else Vector((1, 0, 0))).normalized(); u = s.cross(e); h = h or w; q = [s*w/2+u*h/2, s*-w/2+u*h/2, s*-w/2-u*h/2, s*w/2-u*h/2]
    for i in range(4): o.poly([a+q[i], a+q[(i+1) % 4], b+q[(i+1) % 4], b+q[i]], m)

def frame(c, d): return Matrix.Translation((c[0], c[1], 0)) @ Matrix.Rotation(math.atan2(d[1], d[0]), 4, 'Z')
BROOKLYN = dict(c=(1407, -806), d=(.691, -.7225), half=243, side=527)
def road(s):
    """Height of the Brooklyn Bridge's roadway, `s` metres from the middle; negative towards Manhattan."""
    a = abs(s); return 41.5-3.5*(a/243)**2 if a < 243 else 38-11*(a-243)/284 if a < 527 else max(.25, 27-26.75*(a-527)/(398 if s < 0 else 560))
def brooklyn():
    """1883, Roebling: two granite towers with pairs of pointed arches, four cables, hangers and the fan of stays that makes it unlike any other bridge. To scale: 486 m between the towers, 84 m high."""
    GR = mat((.42, .375, .315), .88, FLOOD); GC = mat((.46, .41, .35), .85, CARVED); TAN = mat((.40, .315, .215), .6); CAB = mat((.33, .29, .24), .5); ASP = mat((.055, .055, .058), .85); WD = mat((.27, .19, .115), .85); LINE = mat((.6, .6, .56), .7)
    B = BROOKLYN; o = K(); o.M = frame(B['c'], B['d']); P = 4.6; W = 12.9; IN = 3.3
    # ---- towers
    for t in (-1, 1):
        x = t*B['half']; w = lambda q: (x-q, x+q)
        o.block(x-9.4, x+9.4, -21.8, 21.8, -4, 8, GR); o.block(x-8.6, x+8.6, -21.0, 21.0, 8, 34, GR); o.block(x-9.2, x+9.2, -21.6, 21.6, 34, 36.2, GC)
        for y0, y1 in ((-20.2, -13.15), (-2.85, 2.85), (13.15, 20.2)):       # three piers, each with its buttresses
            o.block(x-6.6, x+6.6, y0, y1, 36.2, 74.5, GR); c = (y0+y1)/2; k = 1.7
            for s in (-1, 1): o.block(x+s*7.3-.9, x+s*7.3+.9, c-k, c+k, 36.2, 66, GR); o.poly([(x+s*8.2, c-k, 66), (x+s*8.2, c+k, 66), (x+s*6.5, c+k, 69), (x+s*6.5, c-k, 69)], GC)
        M = o.M; o.M = M @ Matrix.Translation((x, 0, 0)) @ Matrix.Rotation(math.pi/2, 4, 'Z')
        for c in (-8, 8): arch_wall(o, c-5.15, c+5.15, 38, 62.5, 73.0, 74.5, -6.2, 6.2, GR)
        o.M = M
        o.block(x-6.8, x+6.8, -20.4, 20.4, 74.4, 77.6, GR)
        o.mould([(x-6.8, -20.4), (x+6.8, -20.4), (x+6.8, 20.4), (x-6.8, 20.4)], [(0, 76.6), (.6, 77.0), (.6, 77.8), (1.3, 78.6), (1.3, 80.4), (.5, 80.9), (0, 81)], GC); o.block(x-6.9, x+6.9, -20.5, 20.5, 77.6, 82.4, GC); o.block(x-5.4, x+5.4, -18.6, 18.6, 82.4, 84.3, GC)
    # ---- deck: two roadways with the wooden promenade above and between them
    S = [i*P for i in range(-201, 316)]; S = [s for s in S if s > -925]
    for a, b in zip(S, S[1:]):
        za, zb = road(a), road(b); hung = abs(a+b)/2 < B['side']
        for y0, y1, z, m in ((-W, -IN, 0, ASP), (IN, W, 0, ASP), (-2.5, 2.5, 4.1 if hung else 1.2, WD)): o.poly([(a, y0, za+z), (b, y0, zb+z), (b, y1, zb+z), (a, y1, za+z)], m)
        o.poly([(a, W, za-1.0), (b, W, zb-1.0), (b, -W, zb-1.0), (a, -W, za-1.0)], TAN)
        i = round(a/P)
        if i % 3 == 0:
            for y in (-8.1, 8.1): o.poly([(a+.4, y-.07, za+.02), (a+3.4, y-.07, za+.02), (a+3.4, y+.07, za+.02), (a+.4, y+.07, za+.02)], LINE)
        if not hung:
            for y in (-W, W): o.poly([(a, y, za-1), (b, y, zb-1), (b, y, zb+1.1), (a, y, za+1.1)], GC); o.poly([(a, y*.97, za-1), (b, y*.97, zb-1), (b, y*.97, zb+1.1), (a, y*.97, za+1.1)], GC); o.poly([(a, y, za+1.1), (b, y, zb+1.1), (b, y*.97, zb+1.1), (a, y*.97, za+1.1)], GC)
            continue
        for y in (-W, W, -IN, IN):
            H = 5.2 if abs(y) > 5 else 4.0
            for z, h in ((-1, .55), (H, .42)): beam_(o, (a, y, za+z), (b, y, zb+z), .34, TAN, h)
            beam_(o, (a, y, za-1), (a, y, za+H), .20, TAN)
            if abs(y) > 5: beam_(o, (a, y, za-1), (b, y, zb+H), .11, TAN); beam_(o, (a, y, za+H), (b, y, zb-1), .11, TAN)
        if i % 2 == 0: beam_(o, (a, -W, za-1.3), (a, W, za-1.3), .35, TAN, .7); beam_(o, (a, -IN, za+4.0), (a, IN, za+4.0), .22, TAN)
    # ---- cables, hangers, stays
    def cable(s):
        a = abs(s)
        if a <= 243: return 43.2+(81.6-43.2)*(a/243)**2
        u = (a-243)/284; return 81.6+(28.5-81.6)*u-22*u*(1-u)
    Y = (-W, -IN, IN, W)
    for y in Y:
        q = [i*527/60 for i in range(-60, 61)]
        for a, b in zip(q, q[1:]): o.tube((a, y, cable(a)), (b, y, cable(b)), .24, .24, CAB, 6, False)
        for i in range(-114, 115):
            s = i*P; z = cable(s); t = road(s)+(5.2 if abs(y) > 5 else 4)
            if z > t+.6: beam_(o, (s, y, t), (s, y, z), .085, CAB)
        for t in (-1, 1):
            for u in (-1, 1):
                for j in range(3, 27, 2): s = t*243+u*j*P; beam_(o, (t*243, y, 80.8), (s, y, road(s)+5.0), .075, CAB)
    for i in range(-29, 30):       # the string of lamps along the outer cables
        for y in (-W, W): p = o.M @ Vector((i*18, y, cable(i*18)+.5)); o.block(i*18-.16, i*18+.16, y-.16, y+.16, cable(i*18)+.2, cable(i*18)+.55, LAMP); LIGHTS.setdefault('brooklyn', []).extend((round(p.x, 2), round(p.z, 2), round(-p.y, 2)))
    # ---- anchorages, and the arches of the approaches
    for t in (-1, 1): s0, s1 = sorted((t*(527-2), t*(527+36))); o.block(s0, s1, -17, 17, -2, road(s0 if t > 0 else s1)-1.0, GR)
    for t, end in ((-1, 800), (1, 1040)):
        s = 563
        while s < end:
            x0, x1 = sorted((t*s, t*(s+22))); top = lambda x: road(x)-.98; h = min(top(x0), top(x1)); s += 22
            for a, b in ((x0, x0+2.2), (x1-2.2, x1)): o.poly([(a, -W, 0), (b, -W, 0), (b, -W, top(b)), (a, -W, top(a))], GR); o.poly([(a, W, top(a)), (b, W, top(b)), (b, W, 0), (a, W, 0)], GR)
            for x in (x0+2.2, x1-2.2): o.poly([(x, -W, 0), (x, W, 0), (x, W, h*.5), (x, -W, h*.5)], GR)
            arch_wall(o, x0+2.2, x1-2.2, 0, h*.42, h-1.3, top, -W, W, GR, False, 6)
    x0, x1 = -925, -805
    for y in (-W, W): o.poly([(x0, y, 0), (x1, y, 0), (x1, y, road(x1)-.98), (x0, y, max(.02, road(x0)-.98))], GR)
    o.M = Matrix(); o.finish('brooklyn')

def manhattan():
    """1909: the blue steel bridge next door, with slender towers that bend with the cables."""
    BL = mat((.115, .175, .255), .5); BD = mat((.085, .125, .185), .55); ASP = mat((.055, .055, .058), .85); GR = mat((.40, .375, .33), .88, FLOOD); o = K(); o.M = frame((1889, -610), (.3895, -.921)); P = 11.2; W = 17.5
    z = lambda s: 43-4*(s/224)**2 if abs(s) < 224 else 39-13*(abs(s)-224)/221 if abs(s) < 445 else max(6, 26-16*(abs(s)-445)/400)
    cab = lambda s: 50+48*(s/224)**2 if abs(s) <= 224 else 98-68*(abs(s)-224)/221-26*((abs(s)-224)/221)*(1-(abs(s)-224)/221)
    for t in (-1, 1):
        x = t*224; o.block(x-11, x+11, -24, 24, -4, 7, GR)
        for y in (-W, -6, 6, W): o.block(x-2.6, x+2.6, y-1.1, y+1.1, 7, 94, BL); o.tube((x, y, 94), (x, y, 99), 1.6, .7, BL, 10)
        for z0, z1 in ((8, 34), (52, 72), (72, 90)):
            for a, b in ((-W, -6), (6, W)): beam_(o, (x, a, z0), (x, b, z1), .9, BD); beam_(o, (x, b, z0), (x, a, z1), .9, BD)
        for q in (34, 52, 72, 90): o.block(x-2.2, x+2.2, -W, W, q-1.1, q+1.1, BL)
        arch = [(-6+12*i/12, 60+9*math.sin(math.pi*i/12)) for i in range(13)]
        for a, b in zip(arch, arch[1:]): beam_(o, (x, *a), (x, *b), 1.0, BL)
        s0, s1 = sorted((t*445, t*500)); o.block(s0, s1, -24, 24, -2, 30, GR); o.mould([(s0, -24), (s1, -24), (s1, 24), (s0, 24)], [(0, 27), (1, 28), (1, 30), (-1, 31)], GR)
    S = [i*P for i in range(-68, 69)]
    for a, b in zip(S, S[1:]):
        za, zb = z(a), z(b); o.poly([(a, -W, za), (b, -W, zb), (b, W, zb), (a, W, za)], ASP); o.poly([(a, W, za-1.6), (b, W, zb-1.6), (b, -W, zb-1.6), (a, -W, za-1.6)], BD)
        for y in (-W, -6, 6, W):
            beam_(o, (a, y, za-1.3), (b, y, zb-1.3), .7, BL, 1.0); beam_(o, (a, y, za+6.2), (b, y, zb+6.2), .7, BL); beam_(o, (a, y, za-1), (a, y, za+6.2), .5, BL); beam_(o, (a, y, za-1), (b, y, zb+6.2), .35, BL)
            if abs(a) < 445 and cab(a) > za+7: beam_(o, (a, y, za+6), (a, y, cab(a)), .14, BL)
        if abs(a) > 500 and round(a/P) % 3 == 0:
            for y in (-W, W): o.block(a-1.2, a+1.2, y-1.2, y+1.2, 0, za-1.5, BL)
    q = [i*445/48 for i in range(-48, 49)]
    for y in (-W, -6, 6, W):
        for a, b in zip(q, q[1:]): o.tube((a, y, cab(a)), (b, y, cab(b)), .36, .36, BL, 6, False)
    for i in range(-22, 23):
        for y in (-W, W): s = i*20; p = o.M @ Vector((s, y, cab(s)+.5)); LIGHTS.setdefault('manhattanbridge', []).extend((round(p.x, 2), round(p.z, 2), round(-p.y, 2)))
    o.M = Matrix(); o.finish('manhattanbridge')

def oculus():
    """Santiago Calatrava's station hall: white steel ribs that close over a long skylight and run on into two wings."""
    WH = mat((.76, .77, .77), .38); GLZ = mat((.10, .13, .15), .08, GLASS); GLW = mat((.20, .175, .135), .4, SIGN); ST = mat((.52, .51, .49), .7); o = K(); o.M = frame((0, 0), (.7326, -.6807)); N = 58; L = 55
    def rib(t):
        k = max(.02, 1-t*t); b = 17.5*k**.62; H = 9+20*k**.9; e = 17*k**.75; return [(b, 0), (b*1.02, H*.30), (b*.90, H*.62), (b*.58, H*.86), (1.7, H)], [(b*.90, H*.62), (b*1.05+e*.22, H*.86+3*k), (b*1.1+e*.62, H+7*k), (b*1.15+e*1.12, H+17.5*k)]
    R = [(i/N*2-1)*.985 for i in range(N+1)]
    for i, t in enumerate(R):
        A, B_ = rib(t); x = t*L
        for s in (-1, 1):
            for a, b in zip(A, A[1:]): beam_(o, (x, a[0]*s, a[1]), (x, b[0]*s, b[1]), .42, WH, .75)
            for j, (a, b) in enumerate(zip(B_, B_[1:])): beam_(o, (x*(1+.05*j), a[0]*s, a[1]), (x*(1+.05*(j+1)), b[0]*s, b[1]), .40-.09*j, WH, .85-.24*j)
            if i < N:
                A2, _ = rib(R[i+1]); x2 = R[i+1]*L
                for a, b, c, d in zip(A, A[1:], A2, A2[1:]): o.poly([(x, a[0]*s*.985, a[1]), (x2, c[0]*s*.985, c[1]), (x2, d[0]*s*.985, d[1]), (x, b[0]*s*.985, b[1])], GLZ)
        if i < N: A2, _ = rib(R[i+1]); o.poly([(x, -1.6, A[-1][1]-.2), (R[i+1]*L, -1.6, A2[-1][1]-.2), (R[i+1]*L, 1.6, A2[-1][1]-.2), (x, 1.6, A[-1][1]-.2)], GLW)
        for s in (-1, 1):
            if i < N: A2, _ = rib(R[i+1]); beam_(o, (x, s*1.7, A[-1][1]), (R[i+1]*L, s*1.7, A2[-1][1]), .5, WH, .7)
    o.M = Matrix(); o.finish('oculus')

def memorial():
    """The two pools in the footprints of the towers: bronze parapets with the names, water falling on all four sides, and the square void in the middle."""
    BZ = mat((.055, .042, .032), .35, METAL); BR = mat((.10, .078, .06), .45); FALL = mat((.42, .47, .50), .25); VOID = mat((.004, .005, .006), .9); GL_ = mat((.95, .72, .42), .4, SIGN); STN = mat((.16, .16, .165), .7); o = K()
    for P in ([(-27.2, -92.2), (-53.6, -139.5), (-6.1, -165.8), (20.3, -118.6)], [(-19.2, -215.3), (-45.6, -262.6), (1.9, -288.9), (28.3, -241.7)]):
        P = ccw(P); c = sum((Vector(p) for p in P), Vector((0, 0)))/4
        o.mould(P, [(1.5, .16), (1.5, .75), (.9, 1.12), (-.5, 1.12), (-.5, .7), (-.35, .5)], BR); o.mould(P, [(1.42, .73), (.88, 1.135)], BZ); o.mould(P, [(-.52, .66), (-.40, .52)], GL_)
        q = inset(P, .45); n = 46
        for a, b in sides(q):       # each fall is a row of separate strands
            for i in range(n):
                u, v = a.lerp(b, (i+.12)/n), a.lerp(b, (i+.88)/n); o.poly([(u.x, u.y, -1.9), (v.x, v.y, -1.9), (v.x, v.y, .45), (u.x, u.y, .45)], FALL)
            o.poly([(a.x, a.y, .1), (b.x, b.y, .1), (b.x, b.y, .5), (a.x, a.y, .5)], STN)
        r = [tuple(c+(Vector(p)-c)*.29) for p in P]; o.poly([(*p, -1.72) for p in r], VOID); o.mould(r, [(.35, -2), (.35, -1.62), (0, -1.62), (0, -1.75)], STN)
    o.finish('memorial')

def spire():
    """On the roof of One World Trade Center: the round communications platform and the mast, up to 541.3 m or 1776 feet."""
    ST = mat((.50, .52, .55), .3, METAL); SD = mat((.22, .24, .27), .45, METAL); WH = mat((.66, .67, .69), .4); GY = mat((.30, .30, .31), .8); TOP = mat((1.0, .93, .85), .3, SIGN); RED_ = mat((1, .05, .03), .4, TAIL); o = K()
    T = [(-15.1, -29.0), (29.1, -14.9), (14.8, 28.7), (-28.9, 15.1)]; o.prism(ccw(T), 409, 410.5, GY); o.mould(ccw(T), [(0, 414), (0, 417), (-.6, 417), (-.6, 410)], ST)
    for z in (418.5, 421.5, 425, 428.5, 432): o.rev([(18.4, z), (20.3, z), (20.3, z+.45), (18.4, z+.45), (18.4, z)], ST, 48)
    for i in range(48):
        a = tau*i/48; q = lambda r, z, a=a: (r*math.cos(a), r*math.sin(a), z); beam_(o, q(19.8, 410), q(19.8, 432.3), .22, SD); b = tau*(i+1)/48
        if i % 2 == 0: beam_(o, q(19.8, 418.5), q(19.8, 432, b), .13, SD)
        if i % 4 == 0: beam_(o, q(4, 432, a), q(19, 419, a), .3, SD)
        if i % 3 == 0: o.block(*sorted((19.3*math.cos(a)-.5, 19.3*math.cos(a)+.5)), 19.3*math.sin(a)-.5, 19.3*math.sin(a)+.5, 426, 428.2, WH)
    o.block(-7, 7, -6, 6, 410, 417.5, GY); prof = [(3.6, 410), (3.5, 432), (3.0, 446), (3.0, 447), (2.6, 447), (2.4, 466), (2.05, 467), (1.9, 486), (1.55, 487), (1.4, 504), (1.05, 505), (.9, 520), (.6, 521), (.42, 533)]; o.rev(prof, ST, 16)
    for z, r in ((447, 3.5), (467, 2.9), (487, 2.4), (505, 1.9), (521, 1.4)): o.rev([(r, z), (r, z+.7), (.3, z+.7)], SD, 16); o.rev([(.3, z), (r, z)], SD, 16)
    for i in range(6):
        a = tau*i/6
        for z0, z1, r0, r1 in ((432, 447, 4.6, 3.4), (447, 467, 3.4, 2.8), (467, 487, 2.8, 2.3), (487, 505, 2.3, 1.8), (505, 521, 1.8, 1.3)): beam_(o, (r0*math.cos(a), r0*math.sin(a), z0), (r1*math.cos(a), r1*math.sin(a), z1), .16, WH)
        beam_(o, (19.4*math.cos(a), 19.4*math.sin(a), 432), (2.2*math.cos(a), 2.2*math.sin(a), 486), .09, SD)       # guys
    o.rev([(.42, 533), (.8, 534), (.8, 539.5), (.1, 541.3)], TOP, 12)
    LIGHTS.setdefault('wtcspire', []).extend((0, 537, 0)); o.finish('wtcspire')
NYC = [spire, brooklyn, manhattan, oculus, memorial]
