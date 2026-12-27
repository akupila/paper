"""What moves and lives in the streets, from OpenStreetMap: tram and metro lines, bus stops, cafe terraces and the ways people walk. Used by build_city.py. Coordinates are (x, north) in metres."""
import heapq, math, random
import numpy as np
import shapely, shapely.prepared
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

def turn(a, b, c): d = math.atan2(c[1]-b[1], c[0]-b[0])-math.atan2(b[1]-a[1], b[0]-a[0]); return abs((d+math.pi) % (2*math.pi)-math.pi)
def at(l, q, e=.5):
    c = l.interpolate(q); f = np.subtract(l.interpolate(min(l.length, q+e)).coords[0], l.interpolate(max(0, q-e)).coords[0]); return np.array(c.coords[0]), f/(np.hypot(*f) or 1)
flat = lambda co: [[round(x, 2), round(-y, 2)] for x, y in co]

def trams(ways, stops, edge=1782, longest=7000):
    """Lines through the one-way tram tracks, from where a track enters the map to where one leaves it. At every junction a line takes the way fewer lines before it have taken, so together they cover the net."""
    nxt = {}; key = lambda p: (round(p[0], 1), round(p[1], 1)); inside = lambda p: max(abs(p[0]), abs(p[1])) < edge
    for w in ways:
        q = [key(p) for p in w]
        for a, b in zip(q, q[1:]):
            if a != b: nxt.setdefault(a, set()).add(b)
    used = {}; out = []; come = {b for v in nxt.values() for b in v}
    starts = sorted((a, b) for a, v in nxt.items() for b in v if (not inside(a) and inside(b)) or (a not in come and not inside(a)))
    def ahead(a, b):       # the cheapest way out of the map from here, counting earlier use
        Q = [(0, 0, a, b, None)]; best = {}; n = 0
        while Q:
            L, _, p, c, tail = heapq.heappop(Q)
            if (p, c) in best: continue
            best[p, c] = 1; tail = (c, tail)
            if not inside(c): return tail
            for d in nxt.get(c, ()):
                t = turn(p, c, d)
                if t < .75: n += 1; heapq.heappush(Q, (L+math.dist(c, d)*(1+4*used.get((c, d), 0))*(.35 if (c, d) not in used else 1)+t*2, n, c, d, tail))
    for _ in range(2):
        for a, b in starts:
            tail = ahead(a, b)
            if not tail: continue
            P = []
            while tail: P.append(tail[0]); tail = tail[1]
            P = [a, *P[::-1]]
            if _ and all(used.get(e) for e in zip(P, P[1:])): continue
            for e in zip(P, P[1:]): used[e] = used.get(e, 0)+1
            l = LineString(P)
            if l.length < 700: continue
            l = l.simplify(.04); s = sorted({round(l.project(q), 1) for q in stops if l.distance(q) < 5}); s = [v for i, v in enumerate(s) if 60 < v < l.length-60 and (i == 0 or v-s[i-1] > 60)]; out.append(dict(kind='tram', pts=flat(l.coords), stops=s))
    total = sum(math.dist(a, b) for a, v in nxt.items() for b in v if inside(a)); print('tram lines', len(out), 'covering', round(sum(math.dist(*e) for e in used if inside(e[0]))/max(total, 1), 2), 'of', round(total/1000, 1), 'km, longest', round(max(LineString(t['pts']).length for t in out)) if out else 0); return out

def wires(ways, walls, clip, posts_ok):
    """Contact wires over the tracks, and every 26 m a wire across the street that carries them: between two house walls where there are any, otherwise from poles."""
    W, S, poles = [], [], []; seen = []
    for w in ways:
        l = LineString(w).simplify(.12); co = [np.array(c) for c in l.coords]
        for a, b in zip(co, co[1:]):
            L = math.dist(a, b)
            if L > .3 and clip.contains(Point(a)) and clip.contains(Point(b)): W.append((a[0], 5.62, -a[1], math.atan2(b[1]-a[1], b[0]-a[0]), L, 1, 1))
        q = 9.
        while q < l.length:
            c, f = at(l, q); q += 26
            if any((c[0]-s[0])**2+(c[1]-s[1])**2 < 15**2 for s in seen) or not clip.contains(Point(c)): continue
            seen.append(c); n = np.array([-f[1], f[0]]); e = []
            for s in (-1, 1):
                ray = LineString([c, c+n*s*21]); hit = [walls.geometries[i].intersection(ray) for i in walls.query(ray, 'intersects')]; d = min((h.distance(Point(c)) for h in hit if not h.is_empty), default=None)
                if d is None or d > 20:
                    d = next((k for k in np.arange(2.6, 15, .4) if posts_ok(c+n*s*k)), None)
                    if d is None: e.append(None); continue
                    p = c+n*s*d; poles.append((p[0], .1, -p[1], 0, 1, 7.0, 1))
                e.append(d)
            d0, d1 = e
            if d0 is None and d1 is None: continue
            a = c-n*(d0 or 0); b = c+n*(d1 or 0); S.append((a[0], 5.86, -a[1], math.atan2(n[1], n[0]), math.dist(a, b), 1, 1))
    print('tram wires', len(W), 'across', len(S), 'poles', len(poles)); return W+S, poles

def walks(blocks, buildings, paths, water_ok, seed=3):
    """Rounds along the kerb of every block, broken where a house stands too close, and the footpaths through parks and squares. Sent as decimetres."""
    out = []; tot = 0; bt = STRtree(buildings); blocked = lambda p: len(bt.query(Point(p), 'dwithin', .45)) > 0
    def put(co, loop):
        nonlocal tot
        l = LineString(co).simplify(.25)
        if l.length < 26: return
        tot += l.length; out.append([1 if loop else 0, *[int(round(v*10)) for x, y in l.coords for v in (x, -y)]])
    for g in blocks:
        for q in (lambda b: [b] if isinstance(b, Polygon) else list(b.geoms))(g.buffer(-1.45, join_style='round', quad_segs=2)):
            if q.is_empty or q.area < 60: continue
            l = q.exterior; n = max(8, int(l.length/3)); P = [l.interpolate(i/n, normalized=True).coords[0] for i in range(n)]; bad = [blocked(p) for p in P]
            if not any(bad): put([*P, P[0]], True); continue
            if all(bad): continue
            k = bad.index(True); P, bad = P[k:]+P[:k], bad[k:]+bad[:k]; run = []
            for p, b in zip(P+[P[0]], bad+[True]):
                if b: put(run, False) if len(run) > 1 else None; run = []
                else: run.append(p)
    for l in paths:
        P = [l.interpolate(d).coords[0] for d in np.arange(0, l.length, 3)]; run = []
        for p in P+[None]:
            if p is None or blocked(p) or not water_ok(p): put(run, False) if len(run) > 1 else None; run = []
            else: run.append(p)
    print('walks', len(out), round(tot/1000), 'km'); return out

LIKELY = dict(nyc=.30, tokyo=.14, paris=.80, dubai=.55, helsinki=.45)
def terraces(city, nodes, areas, B, btree, road, land, busy, props):
    """Tables in front of the cafes and bars on the map, as deep as the pavement allows, and on the squares marked for them. Returns the props: tables, guests, awnings, parasols."""
    k = random.Random(21); k2 = random.Random(22); out = dict(stand=[], cafe2=[], cafe4=[], guest=[], parasol=[], awning=[]); keep = shapely.prepared.prep(road.buffer(1.7)); land_ = shapely.prepared.prep(land.buffer(-1)); taken = {}; n = 0
    things = STRtree([Point(q[0], -q[2]) for a in ('tree', 'lamp', 'signal', 'shelter') for q in props.get(a, ())])
    def free(p, r=.95):
        q = Point(p)
        if keep.contains(q) or not land_.contains(q) or len(btree.query(q, 'dwithin', r*.62)) or len(things.query(q, 'dwithin', 1.0)): return False
        c = (int(p[0]//2), int(p[1]//2)); return all(math.dist(p, o) > r*1.75 for i in (-1, 0, 1) for j in (-1, 0, 1) for o in taken.get((c[0]+i, c[1]+j), ()))
    def table(p, a, four, full):
        taken.setdefault((int(p[0]//2), int(p[1]//2)), []).append(tuple(p)); out['cafe4' if four else 'cafe2'].append((p[0], .16, -p[1], a, 1, 1, 1))
        for i in range(4 if four else 2):
            if k.random() < full: b = a+(0, math.pi, math.pi/2, -math.pi/2)[i]; out['guest'].append((p[0]+.62*math.cos(b), .16, -(p[1]+.62*math.sin(b)), b+math.pi, 1, 1, 1))
    for e, (p, tag) in enumerate(nodes):
        if tag == 'no' or (tag is None and k.random() > LIKELY[city]): continue
        near = [i for i in btree.query(Point(p), 'dwithin', 9) if B[i]['mn'] < 3 and not B[i].get('model')]; best = None
        for i in near:
            co = np.asarray(B[i]['p'].exterior.coords)
            for a, b in zip(co[:-1], co[1:]):
                L = math.dist(a, b)
                if L < 3.4: continue
                u = (b-a)/L; nr = np.array([u[1], -u[0]]); s = float(np.clip((np.array(p)-a)@u, 1.7, L-1.7)); m = a+u*s; d = math.dist(m, p)
                if d > 22 or len(btree.query(Point(m+nr*1.2), 'within')): continue
                score = d+min(30, busy(m+nr*3))*.7
                if best is None or score < best[0]: best = (score, a, u, nr, s, L)
        if not best: continue
        _, a, u, nr, s, L = best; depth = 0
        while depth < 7 and free(a+u*s+nr*(depth+1.0)): depth += .5
        if depth < 1: continue
        w = min(L-1, k.choice((6, 7.5, 9, 10.5))); s0 = float(np.clip(s-w/2, .8, max(.8, L-w-.2))); rows = 1 if depth < 2.4 else 2 if depth < 4.4 else 3; full = k.uniform(.45, .92); tone = 1+.004*k.randrange(10); set_ = 0; m = max(1, int(w/1.75))
        for r in range(rows):
            for j in range(m):
                p_ = a+u*(s0+(j+.5)*w/m)+nr*(1.05+r*1.95)
                if free(p_): table(p_, math.atan2(u[1], u[0]) if r or city != 'paris' else math.atan2(u[1], u[0]), r > 0 and k.random() < .5, full); set_ += 1
        if not set_: continue
        if k2.random() < .45:      # friends standing with a drink beside the tables
            c = a+u*(s0+w+1.6 if k2.random() < .5 else s0-1.6)+nr*k2.uniform(1.3, 2.6)
            for i in range(k2.choice((2, 3, 3, 4))):
                t = 2.2*i+k2.random(); q = c+np.array([math.cos(t), math.sin(t)])*k2.uniform(.5, .75)
                if free(q, .35): out['stand'].append((q[0], .16, -q[1], t+math.pi, 1, k2.uniform(.95, 1.05), 1))
        n += 1; ang = math.atan2(nr[1], nr[0])
        if city in ('paris', 'nyc') or rows == 1 and k.random() < .5:
            for j in range(max(1, int(w/3.1))): q = a+u*(s0+(j+.5)*3.1)+nr*.03; out['awning'].append((q[0], .16, -q[1], ang, 1, tone, 1))
        if rows > 1:
            for j in range(max(1, int(w/3.5))):
                q = a+u*(s0+(j+.5)*3.5)+nr*(1.05+1.95*(rows-1)-.95)
                if not keep.contains(Point(q)): out['parasol'].append((q[0], .16, -q[1], k.random(), 1, tone, 1))
    for g in areas:            # terraces drawn on the map
        r = g.minimum_rotated_rectangle
        if not isinstance(r, Polygon) or g.area < 6: continue
        co = np.asarray(r.exterior.coords); i = int(np.argmax([math.dist(co[i], co[i+1]) for i in range(2)])); u = (co[i+1]-co[i])/math.dist(co[i], co[i+1]); v = np.array([-u[1], u[0]]); c = np.array(r.centroid.coords[0]); Lu, Lv = [max(abs((q-c)@d) for q in co) for d in (u, v)]; tone = 1+.004*k.randrange(10); full = k.uniform(.5, .95); inside = shapely.prepared.prep(g.buffer(-.35)); any_ = False
        for i in range(-int(Lu/2.0), int(Lu/2.0)+1):
            for j in range(-int(Lv/2.0), int(Lv/2.0)+1):
                p_ = c+u*i*2.0+v*j*2.0
                if inside.contains(Point(p_)) and free(p_): table(p_, math.atan2(u[1], u[0]), k.random() < .55, full); any_ = True
                if any_ and i % 2 == 0 and j % 2 == 0 and inside.contains(Point(p_+(u+v)*1.0)): q = p_+(u+v)*1.0; out['parasol'].append((q[0], .16, -q[1], k.random(), 1, tone, 1))
        n += any_
    print('terraces', n, {a: len(b) for a, b in out.items()}); return out

def shelters(points, lines, road, land, btree, k, side):
    """A shelter behind each stop with a few people waiting. `lines` are the streets or tracks the stops belong to; `side` is where the pavement lies, +1 right of travel."""
    out, wait = [], []; R = shapely.prepared.prep(road.buffer(.35)); G = shapely.prepared.prep(land); T = STRtree(lines)
    for p in points:
        if not len(T.geometries): break
        l = T.geometries[T.nearest(p)]
        if l.distance(p) > 14: continue
        s = l.project(p); c, f = at(l, s); q = np.array(p.coords[0]); n = np.array([f[1], -f[0]]); s = 1 if (q-c)@n > 0 else -1; s = s if l.distance(p) > 1.5 else side; n = n*s; f = f if s > 0 else -f
        spot = next((d for d in np.arange(1.9, 13, .3) if all(not R.contains(Point(*(c+n*d+f*x-n*y))) for x in (-2.2, 0, 2.7) for y in (.6, -1.0))), None)
        if spot is None: continue
        o = c+n*(spot+.2)
        if any(math.dist(o, (a[0], -a[2])) < 14 for a in out): continue
        ok = all(G.contains(Point(*(o+f*x+n*y))) and not len(btree.query(Point(*(o+f*x+n*y)), 'dwithin', .3)) for x in (-2.3, 0, 2.8) for y in (-.6, 1.0))
        for _ in range(k.choice((0, 1, 2, 3, 3, 4, 6))):
            w = o+f*k.uniform(-2.6, 3.8)+n*k.uniform(-.75, .1)
            if not R.contains(Point(w)) and G.contains(Point(w)) and not len(btree.query(Point(w), 'dwithin', .35)): wait.append((w[0], .16, -w[1], math.atan2(-n[1], -n[0])+k.uniform(-1.1, 1.1), 1, k.uniform(.93, 1.05), 1))
        if ok: out.append((o[0], .16, -o[1], math.atan2(-n[1], -n[0])-math.pi/2, 1, 1, 1))
    return out, wait

# ---------------------------------------------------------------- the summer evening
"""Audiences: `at` the stage (x, north) and the way it faces; `front`, `back` and `wide` span the ground in front of it, `n` people. What is on where is described in scripts/events.py."""
AXIS = (math.sqrt(.5), -math.sqrt(.5)); OVAL = (.937, .349)
EVENTS = {
    'dubai': dict(at=(-108, -298), face=(.3551, -.9348), front=4, back=92, wide=58, n=2400, kind='fan', keep=[(-108+.3551*33, -298-.9348*33, 4.5)]),
    'paris': dict(at=(286, -288), face=AXIS, front=4, back=95, wide=46, n=2100, kind='fan', keep=[(286+AXIS[0]*34, -288+AXIS[1]*34, 4.5)]),
    'nyc': dict(at=(-246, -1015), face=OVAL, front=9, back=104, wide=62, n=760, kind='lawn', keep=[]),
}
"""Lawns that are open in reality: centre, direction, half length and half width."""
LAWNS = {'dubai': [(-91, -343, (.3551, -.9348), 52, 27)], 'paris': [(300, -300, AXIS, 330, 31), (90, -92, AXIS, 60, 24)], 'nyc': [(-194, -996, OVAL, 58, 42)]}
"""Parks people head for: x0, x1, north0, north1 and how many times busier than the rest."""
HOT = {'helsinki': [(-100, 285, -655, -565, 7), (-260, 240, -10, 455, 3), (140, 570, -1400, -970, 2)], 'paris': [(-620, -105, 60, 590, 2.2), (-195, 685, -685, 195, 1.7)], 'nyc': [(-360, -60, -1200, -900, 1.6), (-320, -190, 470, 620, 3), (1270, 1550, -1345, -1070, 3), (450, 750, -140, 110, 2)], 'tokyo': [(-1385, -1285, 150, 240, 4), (325, 525, 120, 292, 3)], 'dubai': [(-170, -20, -425, -245, 4)]}
def park_lamps(green, paths, trees, ok):
    """Low lamps along the paths in the parks, every 26 m on alternating sides."""
    out = []; G = shapely.prepared.prep(green.buffer(3.2)); T = STRtree([Point(q[0], -q[2]) for q in trees])
    for l in paths:
        s = 9.0; side = 1
        while s < l.length-4:
            c, f = at(l, s); q = c+np.array([f[1], -f[0]])*side*2.3; s += 26; side = -side
            if not G.contains(Point(c)) or not ok(q) or len(T.query(Point(q), 'dwithin', .6)) or any(math.dist(q, (o[0], -o[2])) < 17 for o in out[-400:]): continue
            out.append((q[0], .16, -q[1], math.atan2(-side*-f[0], -side*f[1]), .5, .5, .5))
    print('park lamps', len(out)); return out
def on_lawn(city, x, n):
    return any(abs((x-a)*d[0]+(n-b)*d[1]) < L and abs((x-a)*d[1]-(n-b)*d[0]) < W for a, b, d, L, W in LAWNS.get(city, ()))
def evening(city, green, road, land, btree, props, lakes=()):
    """Picnics in the parks, and the audience of whatever is on. Heights: grass at .22, pavement at .16."""
    k = random.Random(31); out = dict(lawn=[], picnic=[], fan=[], sat=[], jet=[]); stand = []; R = shapely.prepared.prep(road.buffer(.8)); G = shapely.prepared.prep(green.buffer(-.4)); land_ = shapely.prepared.prep(land.buffer(-.5))
    solid = STRtree([Point(q[0], -q[2]) for a in ('tree', 'lamp', 'signal', 'shelter') for q in props.get(a, ())]); ev = EVENTS.get(city); taken = {}
    clear = lambda p, r=.7: not R.contains(Point(p)) and land_.contains(Point(p)) and not len(btree.query(Point(p), 'dwithin', .7)) and not len(solid.query(Point(p), 'dwithin', r))
    def place(kind, p, z, a, s=None): s = s or k.uniform(.94, 1.06); kind.append((p[0], z, -p[1], a, s, s, s))
    def room(p, d):
        c = (int(p[0]//1), int(p[1]//1))
        if any(math.dist(p, o) < d for i in (-1, 0, 1) for j in (-1, 0, 1) for o in taken.get((c[0]+i, c[1]+j), ())): return False
        taken.setdefault(c, []).append(tuple(p)); return True
    def group(c, look=None, sizes=(2, 2, 3, 3, 4, 5)):
        """A blanket with friends around it, talking or facing `look`."""
        t0 = k.random()*math.tau; m = k.choice(sizes); place(out['picnic'], c, .235, t0, 1.0)
        for i in range(m):
            t = t0+math.tau*i/m+k.uniform(-.25, .25); d = k.uniform(.75, 1.05); p = np.array(c)+np.array([math.cos(t), math.sin(t)])*d; a = t+math.pi if look is None else math.atan2(look[1]-p[1], look[0]-p[0]); place(out['lawn'], p, .22, a+k.uniform(-.35, .35))
    if ev:
        S = np.array(ev['at'], float); f = np.array(ev['face']); u = np.array([f[1], -f[0]]); tries = 0; got = 0
        while got < ev['n'] and tries < ev['n']*14:
            tries += 1; d = ev['front']+(ev['back']-ev['front'])*k.random()**1.5; w = ev['wide']/2*min(1, .55+d/40); s = k.uniform(-w, w); p = S+f*d+u*s
            if any(math.dist(p, q[:2]) < q[2] for q in ev['keep']): continue
            a = math.atan2(*(S-f*3-p)[::-1])+k.gauss(0, .10)
            if ev['kind'] == 'fan':
                if clear(p, .6) and room(p, .52+d*.007): place(out['fan'], p, .24 if G.contains(Point(p)) else .17, a); got += 1
            elif G.contains(Point(p)) and clear(p, 1.3) and room(p, .85):
                place(out['lawn'], p, .22, a); got += 1
                if k.random() < .14: place(out['picnic'], p+f*.2, .235, a, 1.0)
        print('audience', got)
        if ev['kind'] == 'fan':       # the band: singer, guitars, keys, drummer
            for x, y, z in ((0, 2.2, 1.6), (-4.4, 2.2, 1.6), (4.4, 2.2, 1.6), (3.2, 4.95, 1.6), (0, 8.35, 2.1)): stand.append((*(lambda q: (q[0], z, -q[1]))(S-f*(y-0)+u*x), math.atan2(f[1], f[0]), 1.03, 1.03, 1.03))
    if city == 'helsinki':       # the great steps make a grandstand: 46 of them from the terrace down to the square
        c, s = math.cos(-.054), math.sin(-.054)
        for _ in range(420):
            i = k.randrange(3, 38); x = k.uniform(-31, 29); y = -40.03-17/46*(i+.4); p = (349+x*c-y*s, -286.4+x*s+y*c)
            if room(p, .62): out['sat'].append((p[0], 7.8*(1-i/46)-.46, -p[1], -math.pi/2-.054+k.gauss(0, .15), 1, 1, 1))
    if city == 'tokyo':       # two rings around the drums, and people at the stalls
        C = np.array((342., -139.)); c_, s_ = math.cos(-.122), math.sin(-.122)
        for r, n in ((5.6, 24), (8.2, 36), (10.9, 46), (13.4, 52)):
            for i in range(n):
                t = math.tau*(i+k.uniform(-.2, .2))/n; p = C+np.array([math.cos(t), math.sin(t)])*(r+k.uniform(-.3, .3))
                if clear(p, .6): place(out['fan'], p, .17, t+math.pi/2+k.gauss(0, .12))
        for _ in range(420):
            s = k.choice((-1, 1)); x, y = k.uniform(-29, 23), s*(k.uniform(19.5, 23.6) if k.random() < .8 else k.uniform(15, 19.5)); p = C+np.array([x*c_-y*s_, x*s_+y*c_])
            if clear(p, .6) and room(p, .62): place(stand, p, .17, s*math.pi/2-.122+k.gauss(0, .7))
    if len(lakes):       # Dubai: jets along the great arc and in rings, and everybody at the water's edge
        L = max(lakes, key=lambda q: q.area); ring = L.buffer(-24); ring = max(ring.geoms, key=lambda q: q.area) if hasattr(ring, 'geoms') else ring; C = np.array(ring.centroid.coords[0]); line = ring.exterior; m = int(line.length/3.2)
        for i in range(m): q = line.interpolate(line.length*i/m); out['jet'].append((q.x, 0, -q.y, i/m*math.tau, 1, 0, 1))
        c = np.array(L.buffer(-30).representative_point().coords[0]); far = max((L.distance(Point(0, 0)), 1))
        for r, n, z in ((13, 22, 1), (6, 10, 2)):
            for i in range(n):
                t = math.tau*i/n; q = c+np.array([math.cos(t), math.sin(t)])*r
                if L.contains(Point(q)): out['jet'].append((q[0], 0, -q[1], t, 1, z, 1))
        for g in (L.exterior, *L.interiors):
            for i in range(int(g.length/.8)):
                q = g.interpolate(i*.8); 
                if q.distance(ring) > 95 or k.random() > .62: continue
                j = g.interpolate(i*.8+.4); t = math.atan2(j.y-q.y, j.x-q.x); nx = np.array([math.sin(t), -math.cos(t)]); nx = nx if not L.contains(Point(q.x+nx[0]*.5, q.y+nx[1]*.5)) else -nx; o = 1.0+abs(k.gauss(0, 1.1)); p = np.array([q.x, q.y])+nx*o
                if clear(p, .6) and room(p, .5): place(stand, p, .24 if G.contains(Point(p)) else .17, math.atan2(C[1]-p[1], C[0]-p[0])+k.gauss(0, .3))
        print('jets', len(out['jet']))
    rate = dict(nyc=.24, paris=.30, helsinki=.16, tokyo=.05, dubai=.10)[city]/100; near = lambda p: ev and math.dist(p, ev['at']) < ev['back']+22
    for g in (green.geoms if hasattr(green, 'geoms') else [green]):
        if g.area < 260: continue
        x0, y0, x1, y1 = g.bounds; c = g.centroid; hot = next((q[4] for q in HOT.get(city, ()) if q[0] < c.x < q[1] and q[2] < c.y < q[3]), 1); want = int((x1-x0)*(y1-y0)*rate*hot*min(1, 9000/g.area)**.35+k.random())
        for _ in range(want):
            p = (k.uniform(x0, x1), k.uniform(y0, y1))
            if G.contains(Point(p)) and not near(p) and clear(p, 1.9) and room(p, .98) and all(math.dist(p, (q[0], -q[2])) > 3 for q in out['picnic'][-60:]): group(p)
    out['stand'] = props.get('stand', [])+stand; print('evening', {a: len(b) for a, b in out.items()}); return out
