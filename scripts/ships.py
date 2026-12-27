"""The Stockholm ferries in South Harbour: Silja Line's Silja Serenade at the Olympia terminal and Viking Line's Viking Cinderella at Katajanokka. Called from helsinki.py.
The bow points along +x, the waterline is at z = 0."""
from helsinki import *
from trains import words
SW = mat((.80, .80, .79), .45, CARVED); SBLUE = mat((.018, .085, .30), .4, CARVED); BOOT = mat((.02, .05, .16), .5); VRED = mat((.235, .012, .014), .42, CARVED); VBLUE = mat((.02, .10, .28), .5); DECK = mat((.20, .25, .22), .8); TEAK = mat((.33, .27, .20), .8); BOAT = mat((.72, .13, .03), .45); BAND_ = mat((.03, .04, .05), .06, GLASS); STEEL_ = mat((.32, .33, .34), .5); SOOT = mat((.03, .03, .033), .6); GOLDL = mat((.62, .46, .16), .4)
CAB = [mat(c, .4, SIGN) for c in ((.30, .20, .10), (.26, .18, .10), (.34, .25, .15))]

class Ship:
    """A hull with flared bow and square stern. `half(x, z)` is half its width; decks, windows and lettering are laid against it."""
    def __init__(s, L, B, top, sheer, rake=11., fine=.34):
        s.o = K(); s.L, s.B, s.top, s.sheer, s.rake, s.fine = L, B/2, top, sheer, rake, fine
    def deck(s, x): return s.top+s.sheer*max(0, (x-s.L*.12)/(s.L*.38))**2
    def end(s, z): return s.L/2-s.rake*(1-min(1, max(0, z)/s.top))**1.4
    def half(s, x, z):
        e = s.end(z); k = min(1, max(0, z)/s.top); n = s.L*(s.fine-.13*k); u = max(0, (x-(e-n))/n); a = max(0, (-s.L/2+26-x)/26); return s.B*max(0, 1-min(1, u)**(1.75+.75*k))*(1-a*a*(.16-.12*k))*(1-.05*(1-k)**3)
    def hull(s, rows, paint, n=76):
        """`rows`: heights as shares of the hull's height at each place along it."""
        o = s.o
        for d in (-1, 1):
            V = []
            for i in range(n+1):
                t = i/n; t = t+.10*math.sin(t*math.pi)*t; line = []
                for q in rows: z = q if q < 0 else q*s.deck(-s.L/2+s.L*t); x = -s.L/2+(s.end(z)+s.L/2)*t; line.append(o.v((x, d*s.half(x, z), z)))
                V.append(line)
            for i, (A, B) in enumerate(zip(V, V[1:])):
                for j in range(len(rows)-1): f = o.bm.faces.new((A[j], B[j], B[j+1], A[j+1])); f.material_index = o.slot(paint(j)); f.smooth = True
        X = [-s.L/2+s.L*i/40 for i in range(41)]; e = lambda x, d: (x, d*s.half(x, s.deck(x)), s.deck(x)-.9)
        for a, b in zip(X, X[1:]): o.poly([e(a, -1), e(b, -1), e(b, 1), e(a, 1)], DECK)
        x = -s.L/2; h = s.deck(x)
        for a, b, j in zip(rows, rows[1:], range(99)): za, zb = [q if q < 0 else q*h for q in (a, b)]; o.poly([(x, -s.half(x, za), za), (x, s.half(x, za), za), (x, s.half(x, zb), zb), (x, -s.half(x, zb), zb)], paint(j))
    def on(s, x0, z0, d, out=.07): return lambda a, b: (x0-d*a, d*(s.half(x0-d*a, z0+b)+out), z0+b)
    def name(s, t, font, h, x, z, m, stretch=1.):
        for d in (-1, 1): words(s.o, t, font, h, s.on(x, z, d), m, stretch)
    def ports(s, z, x0, x1, gap, w, h, lit=.4, m=None):
        """A row of windows in the hull itself."""
        for d in (-1, 1):
            for i in range(int((x1-x0)/gap)):
                x = x0+(i+.5)*gap; f = s.on(x, z, d, .05); s.o.poly([f(-w/2, 0), f(w/2, 0), f(w/2, h), f(-w/2, h)], m or (s.o.R.choice(CAB) if s.o.R.random() < lit else BAND_))
    def plan(s, xa, xf, hb, nose, n=9, p=2.3):
        """Outline of a deckhouse with a rounded front, building on the left. Never wider than the ship."""
        top = lambda x, y: math.copysign(min(abs(y), s.half(x, 99)+.02), y); q = [(xf-nose*(1-math.sin(t)), hb*math.cos(t)**(2/p)) for t in (math.pi/2*i/n for i in range(n+1))]; Q = [(xa, hb)]+[(xa+(xf-nose-xa)*i/10, hb) for i in range(1, 10)]+q
        Q = [(x, top(x, y)) for x, y in Q]; return [(x, -y) for x, y in Q]+[(x, y) for x, y in Q[-2::-1]]
    def wall(s, P, bands, close=False):
        """Bands [(z0, z1, material, out)] around an outline."""
        for z0, z1, m, out in bands: s.o.mould(P, [(out, z0), (out, z1)] if out <= 0 else [(0, z0), (out, z0), (out, z1), (0, z1)], m)
    def glaze(s, P, z, w, h, gap, lit=.45, out=.06, skip=lambda x, y: False):
        """Windows all the way round an outline at an even spacing."""
        o = s.o; n = len(P); u = gap/2
        for i in range(n):
            a, b = Vector(P[i]), Vector(P[(i+1) % n]); L = (b-a).length
            if L < .01: continue
            e = (b-a)/L; N = Vector((e.y, -e.x))
            while u < L:
                c = a+e*u+N*out
                if not skip(c.x, c.y): q, r_ = c-e*w/2, c+e*w/2; o.poly([(*q, z), (*r_, z), (*r_, z+h), (*q, z+h)], o.R.choice(CAB) if o.R.random() < lit else BAND_)
                u += gap
            u -= L
    def rail(s, P, z, m=None, posts=True):
        o = s.o; n = len(P); m = m or SW
        for i in range(n):
            a, b = P[i], P[(i+1) % n]
            if math.dist(a, b) < .05: continue
            for h in (.5, 1.05): o.poly([(*a, z+h), (*b, z+h), (*b, z+h+.06), (*a, z+h+.06)], m)
            k = max(1, int(math.dist(a, b)/2.4))
            if posts:
                for j in range(k): x, y = a[0]+(b[0]-a[0])*j/k, a[1]+(b[1]-a[1])*j/k; o.poly([(x-.03, y, z), (x+.03, y, z), (x+.03, y, z+1.1), (x-.03, y, z+1.1)], m)
    def boats(s, x0, n, pitch, y, z):
        o = s.o
        for d in (-1, 1):
            for i in range(n):
                with o.at(x0+i*pitch, d*y, z):
                    S = [(-4.6, .25), (-4.1, .85), (-2.6, 1.35), (0, 1.5), (2.6, 1.35), (4.1, .85), (4.6, .25)]
                    for m, sec in ((SW, lambda r: [(-r, .0), (-r*.75, -.8*min(1, r)), (0, -1.15*min(1, r)), (r*.75, -.8*min(1, r)), (r, .0)]), (BOAT, lambda r: [(r, .0), (r*.95, .7*min(1, r)), (r*.5, 1.25*min(1, r)), (-r*.5, 1.25*min(1, r)), (-r*.95, .7*min(1, r)), (-r, .0)])):
                        R = [[o.v((x, a, b)) for a, b in sec(r)] for x, r in S]
                        for A, B in zip(R, R[1:]):
                            for j in range(len(A)-1): f = o.bm.faces.new((A[j], B[j], B[j+1], A[j+1])); f.material_index = o.slot(m); f.smooth = True
                    for x in (-3, 3): o.block(x-.15, x+.15, -d*2.6-.2 if d > 0 else 1.0, -1.0 if d > 0 else 2.8, 1.9, 2.2, SW); o.block(x-.12, x+.12, -.12, .12, 1.1, 2.0, STEEL_)
    def stack(s, secs, mats_, n=20, p=3.2):
        """Funnel: rounded boxes [(x, z, half length, half width)] one above the other."""
        o = s.o; sg = lambda v: math.copysign(abs(v)**(2/p), v); R = [[o.v((x+a*sg(math.cos(tau*i/n)), b*sg(math.sin(tau*i/n)), z)) for i in range(n)] for x, z, a, b in secs]
        for A, B, m in zip(R, R[1:], mats_):
            for i in range(n): f = o.bm.faces.new((A[i], A[(i+1) % n], B[(i+1) % n], B[i])); f.material_index = o.slot(m); f.smooth = True
        o.bm.faces.new(R[-1]).material_index = o.slot(SOOT)
    def mast(s, x, z, h):
        o = s.o; o.tube((x-1.5, 0, z), (x, 0, z+h*.7), .5, .3, SW, 10); o.tube((x+2.2, 0, z), (x, 0, z+h*.6), .25, .2, SW, 8); o.tube((x, 0, z+h*.6), (x, 0, z+h), .16, .06, SW, 6)
        for k, w in ((.45, 3.4), (.62, 2.6), (.78, 1.6)): o.block(x-.35, x+.35, -w, w, z+h*k, z+h*k+.18, SW); o.block(x+.2, x+.5, -w*.65, w*.65, z+h*k+.6, z+h*k+.85, SW); o.tube((x+.35, 0, z+h*k+.1), (x+.35, 0, z+h*k+.6), .12, .12, SW, 6)
        for d in (-1, 1): o.rev([(0, z+2.2), (.9, z+2.6), (1.15, z+3.4), (.9, z+4.2), (0, z+4.6)], SW, 12, (x-6, d*5)); o.tube((x-6, d*5, z), (x-6, d*5, z+2.4), .3, .3, SW, 6)
    def stern(s, w, z0, z1, n=3):
        for i in range(n): c = (i-(n-1)/2)*w*1.25; s.o.block(-s.L/2-.25, -s.L/2+.1, c-w/2, c+w/2, z0, z1, STEEL_); s.o.block(-s.L/2-.32, -s.L/2, c-w/2-.25, c+w/2+.25, z1, z1+.3, SW)
    def glow(s, name, P): [lamp(s.o, name, Vector(p), .22, LAMP) for p in P]

def silja():
    """Silja Serenade, 203 by 32 m: white, with blue bands along the cabin decks."""
    s = Ship(203, 31.9, 13.4, 2.6); o = s.o; s.hull([-1.5, .115, .4, .7, 1], lambda j: BOOT if j == 0 else SW); H = 2.75; Z = 13.4
    s.name('SILJA LINE', 'Anton-Regular.ttf', 6.0, -30, 3.7, SBLUE, 1.25); s.name('SILJA SERENADE', 'PlayfairDisplaySC-Black.ttf', 1.35, 76, 10.3, SBLUE, 1.1); s.ports(10.6, -96, 62, 3.1, 1.1, .9, .35); s.ports(8.0, 26, 66, 3.1, .9, .9, .35)
    # two decks set back amidships, where the boats hang
    for xa, xf, hb, nose in ((-101.3, -34, 15.9, .5), (26, 95.5, 15.9, 26), (-36, 28, 11.6, .5)):
        P = s.plan(xa, xf, hb, nose); s.wall(P, [(Z-1, Z+H*2, SW, 0)]); s.glaze(P, Z+.8, 1.5, 1.2, 2.6); s.glaze(P, Z+H+.8, 1.5, 1.2, 2.6)
    o.block(-34, 26, -15.9, 15.9, Z-.2, Z, TEAK); s.rail([(-34, -15.8), (26, -15.8)], Z); s.rail([(-34, 15.8), (26, 15.8)], Z); s.boats(-27.5, 5, 11.6, 14.2, Z+2.6)
    F = [94.5, 93, 91, 88.5, 85.5, 82]; A = [-101.3, -101.3, -100.4, -97.5, -93, -86]; z = Z+2*H
    for k in range(6):
        P = s.plan(A[k], F[k], 15.95, 24-k*1.2); blue = k in (0, 1, 2, 4); s.wall(P, [(z, z+H, SW, 0)]+([(z+.62, z+2.1, SBLUE, .05)] if blue else [])); s.glaze(P, z+.85, 1.35, 1.05, 2.7, .42, .1); o.poly([(*p, z+H) for p in P], TEAK if k > 1 else SW)
        if k in (2, 3, 4, 5): s.rail(P, z+H)
        z += H
    # wheelhouse with its wings
    P = s.plan(62, 80.5, 14.6, 9); s.wall(P, [(z, z+3.1, SW, 0), (z+1.05, z+2.35, BAND_, .06)]); o.poly([(*p, z+3.1) for p in P], SW); W = rect(68, 75, -18.6, 18.6); s.wall(ccw(W), [(z-.3, z+3.0, SW, 0), (z+1.05, z+2.35, BAND_, .06)]); o.poly([(*p, z+3.0) for p in ccw(W)], SW); o.poly([(*p, z-.3) for p in ccw(W)[::-1]], SW)
    # upper works: glass roof of the promenade, sun decks, restaurant aft
    for x0, x1, hb, h, m in ((-88, -58, 11, 3.0, BAND_), (-28, 58, 4.2, 2.2, BAND_), (30, 60, 10.5, 2.8, SW), (-58, -34, 9.5, 4.4, SW)): P = s.plan(x0, x1, hb, 5); s.wall(P, [(z, z+h, m, 0)]); o.poly([(*p, z+h) for p in P], SW)
    s.glaze(s.plan(30, 60, 10.5, 5), z+.9, 1.8, 1.2, 2.6); s.glaze(s.plan(-88, -58, 11, 5), z+.5, 1.9, 2.0, 2.3, .8)
    X = -47; s.stack([(X, z+4, 11.5, 6.0), (X-.8, z+8.5, 9.6, 5.3), (X-1.0, z+9.4, 9.2, 5.1), (X-1.2, z+10.6, 8.8, 5.0), (X-1.35, z+11.6, 8.3, 4.8), (X-1.6, z+12.8, 7.8, 4.6), (X-1.8, z+13.8, 7.4, 4.5), (X-2.2, z+16, 6.6, 4.2), (X-2.7, z+18.6, 5.6, 3.9)], [SW, SBLUE, SW, SBLUE, SW, SBLUE, SW, SBLUE])
    for d in (-1, 1): o.tube((X-.4, d*5.4, z+7.0), (X-.4, d*5.95, z+7.0), 2.5, 2.5, SBLUE, 28); o.tube((X-.4, d*5.9, z+7.0), (X-.4, d*6.02, z+7.0), 2.1, 2.1, SW, 28)
    for y in (-1.6, 0, 1.6): o.tube((X-3.5, y, z+18), (X-4.2, y, z+20.4), .55, .5, SOOT, 8)
    s.mast(64, z+3, 14); s.stern(6.2, 2.4, 8.6); o.block(-101.8, -101.4, -10, 10, Z+3*H, Z+5*H, BAND_)
    for i in range(9): o.block(-20+i*8.6, -16+i*8.6, 7.5, 9.5, z, z+1.4, STEEL_); o.block(-20+i*8.6, -16+i*8.6, -9.5, -7.5, z, z+1.4, STEEL_)
    s.glow('silja', [(x, d*15.6, z+2.6) for d in (-1, 1) for x in range(-80, 60, 28)]+[(-100.9, y, Z+2*H+2.4) for y in (-9, 0, 9)]+[(64, 0, z+15)]); o.finish('silja')

def viking():
    """Viking Cinderella, 191 by 29 m: a dark red hull with white waves under a white superstructure."""
    s = Ship(191, 29.6, 14.2, 2.4, 13., .36); o = s.o; s.hull([-1.5, .10, .4, .78, 1], lambda j: VBLUE if j == 0 else VRED if j < 3 else SW); H = 2.75; Z = 14.2
    s.name('VIKING LINE', 'PlayfairDisplaySC-Black.ttf', 5.6, -56, 3.2, SW, .92); s.name('VIKING CINDERELLA', 'PlayfairDisplaySC-Black.ttf', 1.2, 66, 12.9, GOLDL, 1.05)
    for a0, a1, z0, amp, w, ph in ((-24, 60, 6.6, 2.0, 1.15, 0), (-18, 72, 5.4, 2.3, .8, .9), (4, 50, 7.4, 1.4, .5, 2.4)):       # the waves
        n = 44; mid = lambda t: z0+amp*math.sin(t*4.6+ph)*(1-.35*t)+t*t*3.2; th = lambda t: w*math.sin(math.pi*min(1, t*1.04))**.7*.5+.04
        for d in (-1, 1):
            for i in range(n): t, u = i/n, (i+1)/n; x, y = a0+(a1-a0)*t, a0+(a1-a0)*u; o.poly([(x, d*(s.half(x, mid(t)-th(t))+.07), mid(t)-th(t)), (y, d*(s.half(y, mid(u)-th(u))+.07), mid(u)-th(u)), (y, d*(s.half(y, mid(u)+th(u))+.07), mid(u)+th(u)), (x, d*(s.half(x, mid(t)+th(t))+.07), mid(t)+th(t))], SW)
    s.ports(12.0, -90, 60, 2.9, 1.0, .8, .4); z = Z-.2; F = [72, 71, 69.5, 68, 66, 63.5]; A = [-95.3, -95.3, -95.0, -93, -89, -80]
    for k in range(6):
        P = s.plan(A[k], F[k], 14.75 if k < 4 else 14.2, 14-k); dark = k in (1, 3, 4); s.wall(P, [(z, z+H, SW, 0)]+([(z+.8, z+2.1, BAND_, .05)] if dark else [])); s.glaze(P, z+.9, 1.7 if dark else 1.2, 1.1, 2.5, .5 if dark else .42, .1); o.poly([(*p, z+H) for p in P], TEAK if k > 1 else SW)
        if k > 1: s.rail(P, z+H)
        z += H
    for d in (-1, 1): o.poly([(x, d*14.95, q) for x, q in ((-22, Z+1.4), (-10, Z+1.4), (-10, Z+4*H-.4), (-22, Z+4*H-.4))], BAND_); [o.block(-22+3*i-.1, -22+3*i+.1, min(d*14.8, d*15.1), max(d*14.8, d*15.1), Z+1.4, Z+4*H-.4, STEEL_) for i in range(5)]
    P = s.plan(46, 61, 13.6, 7); s.wall(P, [(z, z+3.0, SW, 0), (z+1.0, z+2.3, BAND_, .06)]); o.poly([(*p, z+3.0) for p in P], SW); W = ccw(rect(51, 57, -17.2, 17.2)); s.wall(W, [(z-.3, z+2.9, SW, 0), (z+1.0, z+2.3, BAND_, .06)]); o.poly([(*p, z+2.9) for p in W], SW); o.poly([(*p, z-.3) for p in W[::-1]], SW)
    for x0, x1, hb, h in ((-52, -24, 9.0, 4.2), (-10, 40, 8.0, 2.8), (-76, -56, 8.5, 2.8)): P = s.plan(x0, x1, hb, 4); s.wall(P, [(z, z+h, SW, 0)]); s.glaze(P, z+.9, 1.7, 1.1, 2.6); o.poly([(*p, z+h) for p in P], DECK)
    s.boats(-62, 4, 11.4, 13.2, z+1.6); s.boats(4, 3, 11.4, 13.2, z+1.6); X = -40
    s.stack([(X, z+3.5, 9.4, 5.2), (X-.7, z+8.6, 7.9, 4.7), (X-1.0, z+10.6, 7.3, 4.5), (X-2.0, z+17.2, 5.2, 3.9)], [SW, SW, VRED])
    for i in range(5): q = 11.6+i*1.25; k = (q-10.6)/6.6; s.stack([(X-1.0-k, z+q+e, 7.3-2.1*k+w, 4.5-.6*k+w) for e, w in ((0, -.1), (0, .14), (.3, .10), (.3, -.1))], [SOOT]*3)
    for y in (-1.4, 0, 1.4): o.tube((X-2.6, y, z+16.6), (X-3.3, y, z+19), .5, .45, SOOT, 8)
    s.mast(44, z+3, 14); s.stern(6.0, 2.4, 8.4); x = 82; [o.tube((x, d*2.6, Z+1.2), (x, d*2.6, Z+2.6), .8, .8, STEEL_, 10) for d in (-1, 1)]; o.tube((90, 0, Z+1.6), (90, 0, Z+9), .16, .08, SW, 6)
    s.glow('viking', [(x, d*13.9, z+2.6) for d in (-1, 1) for x in range(-74, 44, 28)]+[(-94.4, y, Z+3*H) for y in (-8, 0, 8)]+[(44, 0, z+15)]); o.finish('viking')
ALL = [silja, viking]
