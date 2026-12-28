"""Where the things of scripts/furniture.py stand. Hydrants, bins, benches, post boxes, metro entrances, advertising and bicycle docks are where OpenStreetMap has them, moved a little if a car, a wall or a tree is in the way;
carts, vending machines, fire escapes and scaffolds follow the kind of street and house. Called from build_city.py."""
import math, random
import numpy as np
from shapely.geometry import LineString, Point, Polygon, box
from shapely.strtree import STRtree
from shapely.prepared import prep
import shapely.affinity as af
SIZE = dict(hydrant=(.3, .3), bin=(.35, .35), bench=(.5, 1.0), postbox=(.35, .35), subway=(2.6, 1.4), column=(.85, .85), poster=(.3, .75), docks=(.95, 3.8), vending=(.45, 1.7), cart=(1.1, 1.8), shed=(1, 1))      # half depth, half width
def kind(t):
    a = t.get('amenity')
    if a in ('bench', 'waste_basket', 'post_box', 'bicycle_rental'): return dict(bench='bench', waste_basket='bin', post_box='postbox', bicycle_rental='docks')[a]
    if a == 'vending_machine' and 'drinks' in t.get('vending', ''): return 'vending'
    if t.get('emergency') and t.get('fire_hydrant:type', 'pillar') == 'pillar': return 'hydrant'
    if t.get('railway') == 'subway_entrance': return 'subway'
    return {'column': 'column', 'poster_box': 'poster', 'board': 'poster', 'billboard': 'poster', 'screen': 'poster'}.get(t.get('advertising'))
def place(city, kit, els, P, R, B, props, on, runs, lanes, style):
    """`on` says whether a point is on dry land inside the map, `runs` gives a building's walls as (index, u, length, total)."""
    out = {k: [] for k in kit if k not in ('foodtruck',)}; k = random.Random(12); Rp = prep(R); solid = [r['p'] for r in B if r['mn'] < 3]; bt = STRtree(solid); edge = STRtree([LineString(g.coords[i:i+2]) for q in (R.geoms if hasattr(R, 'geoms') else [R]) for g in (q.exterior, *q.interiors) for i in range(len(g.coords)-1)])
    nearp = prep(R.buffer(9))
    others = [Point(q[0], -q[2]).buffer(r) for K, r in (('tree', .5), ('lamp', .35), ('signal', .4), ('shelter', 2.2), ('pole', .3), ('cafe2', 1.0), ('cafe4', 1.1), ('parasol', .3)) for q in props.get(K, ())]; ot = STRtree(others) if others else None; cells = {}
    def free(foot):
        c = foot.centroid
        if not on((c.x, c.y)) or len(bt.query(foot, 'intersects')) or ot is not None and len(ot.query(foot, 'intersects')) or Rp.intersects(foot): return False
        key = (int(c.x//8), int(c.y//8)); return not any(foot.intersects(q) for i in (-1, 0, 1) for j in (-1, 0, 1) for q in cells.get((key[0]+i, key[1]+j), ()))
    def take(foot): c = foot.centroid; cells.setdefault((int(c.x//8), int(c.y//8)), []).append(foot)
    def foot(K, x, n, a): d, w = SIZE[K]; return af.translate(af.rotate(box(-d, -w, d, w), a, origin=(0, 0), use_radians=True), x, n)
    def put(K, x, n, a, y=.16, s=(1, 1, 1)): out[K].append((x, y, -n, a, *s))
    def street(x, n):
        """The nearest kerb: its distance and the way to it."""
        i = edge.nearest(Point(x, n)); g = edge.geometries[i]; q = g.interpolate(g.project(Point(x, n))); d = np.array([q.x-x, q.y-n]); L = math.hypot(*d); a, b = np.array(g.coords[0]), np.array(g.coords[1]); t = (b-a)/(math.hypot(*(b-a)) or 1); nn = np.array([-t[1], t[0]])
        if (nn@d < 0) != bool(Rp.contains(Point(x, n))): nn = -nn
        return L, q, nn, t
    drop = {}
    for e in els:
        t = e.get('tags', {}); K = kind(t); g = e if 'lat' in e else e.get('center')
        if K not in out or not g or K == 'subway' and city == 'dubai': continue
        x, n = P(g)
        if max(abs(x), abs(n)) > 1720: continue
        L, q, nn, t_ = street(x, n); inside = Rp.contains(Point(x, n)); a = math.atan2(nn[1], nn[0]) if L < 14 else k.uniform(0, 6.28)
        if K == 'bench' and L < 14 and k.random() < .5: a += math.pi
        if K == 'subway' and L < 14: a = math.atan2(t_[1], t_[0])+(math.pi if k.random() < .5 else 0)
        if K in ('poster',) and L < 14: a = math.atan2(t_[1], t_[0])
        d = SIZE[K][1 if K in ('subway', 'poster') else 0]; ok = False; base = np.array([q.x, q.y])-nn*(d+.45) if inside or L < d+.4 else np.array([x, n])
        for step in range(16):      # on the spot, then along the kerb and away from it
            s = ((step+1)//2)*(1 if step % 2 else -1)*(.9 if K not in ('docks', 'subway') else 1.8); p = base+t_*s-nn*(.5*(step//5))
            f = foot(K, *p, a)
            if free(f): take(f); put(K, *p, a); ok = True; break
        if not ok: drop[K] = drop.get(K, 0)+1
    # ---- along the houses
    keep = []; escapes = 0
    for r in B:
        if r.get('model') or r['mn'] > 1 or r['p'].area < 60 or r['part'] and city != 'nyc': continue
        h = r['h']; s1, s2 = r['seed'][0]/255, r['seed'][1]/255; f_ = random.Random(r['id']+5); co = np.asarray(r['p'].exterior.coords); W = runs(co); covered = city == 'nyc' and h > 18 and f_.random() < .035
        for i, u, L, tot in W:
            if L < 5: continue
            a, b = co[i], co[i+1]; d = (b-a)/L; nn = np.array([d[1], -d[0]]); m = (a+b)/2+nn*4
            if not nearp.contains(Point(m)) or not on(m) or len(bt.query(Point((a+b)/2+nn*1.6), 'within')): continue
            ang = math.atan2(nn[1], nn[0])
            if covered:      # a shed along the whole front
                c = int(L//6)
                for j in range(c):
                    p = a+d*((j+.5)*L/c); q = af.translate(af.rotate(box(.05, -2.9, 2.75, 2.9), ang, origin=(0, 0), use_radians=True), *p)
                    if not Rp.intersects(q) and not len(ot.query(q, 'intersects')): put('shed', *p, ang, .16, (1, 1, L/c/6)); take(q)
                continue
            if 'escape' in out and r['s'] == style['BRICK'] and 12 < h < 30 and L > 5.5 and tot-L < .5 and f_.random() < .62:      # between two window bays, at the level of every floor; the same sums as in src/facade.ts
                top = h; nf = max(1, round((top-4.9-1.7)/(s2*.9+3.15))); fh = (top-4.9-1.7)/nf; nb = max(1, math.floor(tot/(s1*1.3+2.15))); bw = tot/nb
                if nb < 2 or nf < 2: continue
                j = nb//2 if nb < 7 else f_.choice([2, nb-2]); p = a+d*(j*bw)
                for fl in range(nf-1): put('escape', *p, ang, 4.9+fh*fl+fh*.5-fh*(s1*.05+.27)-.12, (1, fh/3.5, min(1.15, bw*1.0/1.75))); escapes += 1
            if 'vending' in out and f_.random() < .055:
                p = a+d*f_.uniform(1.9, L-1.9)+nn*.45; q = foot('vending', *p, ang)
                if L > 4 and not Rp.intersects(q) and free(af.translate(q, *(nn*.06))): take(q); put('vending', *p, ang); keep.append((*p, 1.9))
    if 'cart' in out:      # food carts near corners and by the parks, with somebody waiting
        g = props.get('signal', []); order = list(range(len(g))); k.shuffle(order)
        for i in order:
            if len(out['cart']) >= 70: break
            x, n = g[i][0], -g[i][2]
            if any(math.hypot(x-q[0], n+q[2]) < 70 for q in out['cart']): continue
            L, q, nn, t_ = street(x, n); a = math.atan2(-nn[1], -nn[0])
            for s in (6, -6, 9, -9, 12, -12, 15, -15):
                p = np.array([q.x, q.y])-nn*1.35+t_*s; L2, q2, n2, _ = street(*p); f = foot('cart', *p, a)
                if .9 < L2 < 2.4 and free(f):
                    take(f); put('cart', *p, a); b = p-nn*1.75
                    for w in range(k.choice((1, 2, 3))): props.setdefault('waiting', []).append((*(lambda z: (z[0], .16, -z[1]))(b-nn*.55*w+t_*k.uniform(-.25, .25)), a+math.pi+k.uniform(-.3, .3), 1, 1, 1))
                    break
    print('street furniture', {K: len(v) for K, v in out.items()}, 'no room for', drop, 'escapes', escapes); return out, keep
