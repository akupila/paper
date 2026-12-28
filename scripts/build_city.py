# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy==2.*", "scipy", "shapely>=2.1", "mapbox-earcut>=1.0", "pillow"]
# ///
"""Bakes OpenStreetMap extracts (data/raw/<city>) into binary meshes (data/world/<city>), which pack.mjs makes ready for download.
Run: uv run scripts/build_city.py [nyc|tokyo|paris|dubai|helsinki]. Shared numbers live in cities.json; the look of each city is the STYLE table below.

World space: metres, origin at the landmark, +x east, +y up, +z south.
Polygons are processed in (x, n) with n = north = -z.
"""
import json, math, os, random, re, sys
import numpy as np
import shapely, shapely.affinity, shapely.prepared
from shapely.geometry import Polygon, MultiPolygon, LineString, MultiPoint, Point, box
from shapely.ops import unary_union, linemerge, polygonize
from shapely.strtree import STRtree
import mapbox_earcut as earcut
from PIL import Image, ImageDraw

CITY = sys.argv[1] if len(sys.argv) > 1 else 'nyc'; CFG = json.load(open('cities.json'))[CITY]; NYC = CITY == 'nyc'
LAT0, LON0 = CFG['lat'], CFG['lon']
KX = 111320 * math.cos(math.radians(LAT0)); KY = 110950
OUT = f'data/world/{CITY}'; os.makedirs(OUT, exist_ok=True)
MAP_SIZE, MAP_RES = 3584.0, 4096
GRID_ROT = math.radians(CFG['grid'])  # street grid, degrees clockwise from north
rng = random.Random(7)
import time; T0 = time.time(); _p = print
def print(*a): _p(f'[{time.time()-T0:5.1f}s]', *a, flush=True)

def P(g): return ((g['lon'] - LON0) * KX, (g['lat'] - LAT0) * KY)
def load(n): return json.load(open(f'data/raw/{CITY}/{n}.json'))['elements']
def num(s, d=None):
    if s is None: return d
    m = re.match(r"\s*(-?\d+(?:\.\d+)?)\s*(m|ft|')?", str(s))
    if not m: return d
    v = float(m.group(1)); return v * .3048 if m.group(2) in ('ft', "'") else v
def polys(g):
    if g is None or g.is_empty: return []
    if isinstance(g, Polygon): return [g]
    return [p for p in getattr(g, 'geoms', []) for p in polys(p)]
def poly_of(e):
    if e['type'] == 'way':
        c = [P(g) for g in e.get('geometry', [])]
        return Polygon(c).buffer(0) if len(c) >= 4 else None
    if e['type'] == 'relation':
        def rings(role):
            ls = [LineString([P(g) for g in m['geometry']]) for m in e['members'] if m.get('role') == role and len(m.get('geometry') or []) > 1]
            return list(polygonize(unary_union(ls))) if ls else []
        o = rings('outer'); return unary_union(o).difference(unary_union(rings('inner'))) if o else None

NAMED = dict(black='#33343a', beige='#d2c3a0', white='#dedbd2', brown='#7a5a45', gray='#8f8f8d', grey='#8f8f8d', red='#8c4a3a', tan='#c0a583', silver='#a9adb0', yellow='#cbb377', blue='#5d7890', green='#6f8577', darkgray='#55565a', lightgray='#b9b9b5')
def colour(s):
    s = (s or '').strip().lower(); s = NAMED.get(s, s)
    m = re.fullmatch(r'#?([0-9a-f]{6})', s)
    if not m: return None
    c = [int(m.group(1)[i:i+2], 16) for i in (0, 2, 4)]; g = sum(c) / 3
    return [min(222, max(30, g + (v - g) * .58)) for v in c]

# Facade styles, matching src/facade.ts
BRICK, STONE, GLASS, MODERN, ESB = 0, 1, 2, 3, 4
PAL = {BRICK: [(122,80,64),(138,96,76),(104,72,60),(168,138,110),(188,164,134),(92,70,60),(150,118,94),(178,154,128),(160,142,122),(198,182,158)],
       STONE: [(192,178,154),(176,164,144),(204,192,170),(160,148,132),(186,168,140)],
       GLASS: [(48,60,70),(58,74,84),(44,50,56),(70,84,90),(66,58,48)],
       MODERN: [(176,172,164),(200,196,188),(142,136,128),(118,108,98),(160,150,136)]}
# What a city is made of. `mix` lists (minimum height, weights for brick, stone, modern, glass), tallest first; `W` are street widths.
STYLE = dict(
    nyc=dict(tank=.62, parked=.8, far=((11, 27), (8, 16)), farmix=[.7, .2, .1], close=4),
    tokyo=dict(tank=0, parked=0, signs=.62, far=((7, 21), (6, 14)), farmix=[.1, .25, .65], close=1.5,
        mix=[(110, (0, .08, .22, .70)), (32, (.14, .20, .44, .22)), (0, (.12, .26, .60, .02))],
        W=dict(motorway=17, trunk=26, primary=22, secondary=16.5, tertiary=11, residential=5.4, unclassified=6, living_street=5, service=3.8, primary_link=8, secondary_link=8, trunk_link=8),
        pal={0: [(126,92,74),(150,116,92),(112,84,72),(168,140,116)], 1: [(196,190,178),(182,174,160),(208,202,190),(170,166,158)], 2: [(52,64,74),(66,80,90),(46,54,62),(82,96,104),(70,72,74)], 3: [(204,202,196),(188,184,176),(214,210,202),(166,162,156),(148,140,130),(196,186,168),(132,130,130)]}),
)
STYLE['paris'] = dict(tank=0, huts=False, deco=False, parked=.82, minpark=7, mansard=True, far=((16, 23), (9, 19)), farmix=[.03, .87, .1], close=2,
    mix=[(60, (0, .1, .55, .35)), (34, (.12, .2, .5, .18)), (0, (.025, .92, .055, 0))],
    guess=lambda k, a, busy: k.uniform(3, 5) if a < 45 else k.uniform(6, 13) if a < 80 else k.choice((5, 6, 6, 7, 7))*3.15+1,
    W=dict(motorway=15, trunk=20, primary=17, secondary=14, tertiary=11, residential=7.8, unclassified=7.8, living_street=5.5, service=4, primary_link=8, secondary_link=8, trunk_link=8),
    pal={0: [(172,134,108),(164,136,114),(184,150,122)], 1: [(214,200,172),(206,190,160),(222,210,186),(198,184,158),(210,196,176)], 2: [(62,76,88),(80,94,102)], 3: [(196,188,174),(176,170,160),(208,200,186),(158,150,138)]})
STYLE['dubai'] = dict(tank=0, deco=False, sand=True, parked=.45, minpark=8.5, palms=('primary', 'secondary', 'tertiary', 'residential'), far=((6, 13), (6, 11)), farmix=[0, .7, .3], close=3,
    mix=[(90, (0, .05, .25, .70)), (28, (0, .22, .43, .35)), (0, (0, .70, .29, .01))],
    guess=lambda k, a, busy: k.uniform(3, 4.5) if a < 60 else k.uniform(6.5, 10) if a < 700 else k.uniform(11, 26) if a < 3500 else k.uniform(12, 24),
    W=dict(motorway=24, trunk=22, primary=17.5, secondary=15, tertiary=11, residential=9, unclassified=9, living_street=7, service=5, motorway_link=7.5, trunk_link=8, primary_link=8, secondary_link=8),
    pal={0: [(190,160,124)], 1: [(214,196,164),(204,184,150),(222,208,182),(196,176,146),(228,218,200)], 2: [(58,80,98),(70,96,112),(52,66,78),(92,112,122),(96,82,62),(62,92,92)], 3: [(214,206,192),(196,188,174),(222,216,204),(178,166,148),(160,152,142)]})
STYLE['helsinki'] = dict(tank=0, plaster=.86, huts=False, deco=False, pitched=True, parked=.5, minpark=9, rails=True, far=((9, 24), (6, 14)), farmix=[.2, .5, .3], fill=.5, close=2,
    mix=[(34, (.10, .15, .60, .15)), (0, (.09, .80, .10, .01))],
    guess=lambda k, a, busy: k.uniform(2.8, 4) if a < 70 else k.uniform(5, 9) if a < 160 else k.choice((4, 5, 5, 6, 6))*3.4+1 if a < 1500 else k.choice((4, 5, 5))*3.6+1,
    W=dict(motorway=15, trunk=18, primary=16, secondary=14, tertiary=11.5, residential=9.4, unclassified=9, living_street=6.5, service=4, primary_link=7, secondary_link=7, trunk_link=8),
    pal={0: [(150,82,62),(136,70,54),(164,96,72),(120,66,54)], 1: [(222,196,138),(228,210,168),(212,166,132),(196,200,178),(226,220,204),(184,176,166),(204,160,116),(222,222,216),(206,184,150),(216,178,150),(176,164,152),(232,206,150)], 2: [(62,78,88),(80,94,102),(56,66,72)], 3: [(204,200,190),(186,180,170),(168,160,150),(214,208,196),(150,142,134)]})
STYLE = STYLE[CITY]
# wall kinds
WALL, ROOF, PARTY, TRIM = 0, 1, 2, 3

osm = load('core'); life = load('life')
raw = []
for e in osm:
    t = e.get('tags', {})
    part = 'building:part' in t
    if not part and 'building' not in t: continue
    if t.get('location') == 'underground' or t.get('building') in ('roof', 'no') : continue
    g = poly_of(e)
    if g is None or g.is_empty: continue
    h = num(t.get('height')) or (num(t.get('building:levels'), 0) * 3.4)
    mn = num(t.get('min_height'), None)
    if mn is None: mn = num(t.get('building:min_level'), 0) * 3.4
    for p in polys(g):
        p = shapely.simplify(p, .25)
        for q in polys(p):
            if q.area > (8 if CITY == 'dubai' else 12): raw.append(dict(p=shapely.orient_polygons(q), h=h, mn=mn, t=t, part=part, id=e['id']))
outl = [r for r in raw if not r['part']]; parts = [r for r in raw if r['part']]
tree = STRtree([r['p'] for r in parts])
B = []
for r in outl:
    idx = [i for i in tree.query(r['p'], 'intersects') if parts[i]['p'].representative_point().within(r['p'])]
    if idx:
        cov = unary_union([parts[i]['p'] for i in idx]).intersection(r['p']).area / r['p'].area
        for i in idx:
            parts[i].setdefault('o', r)
        if cov > .6: continue
        # outline taller than its parts would swallow them
        r['h'] = min(r['h'], max(6, min(parts[i]['h'] for i in idx)))
    B.append(r)
B += parts
for r in B:
    if r['t'].get('building') == 'construction' and NYC: r['h'] = min(r['h'], 22)       # 2 World Trade Center is still a podium
if True:            # heights the survey lacks follow plot size and the kind of street outside
    main = STRtree([LineString([P(g) for g in e['geometry']]) for e in osm if e['type'] == 'way' and e.get('tags', {}).get('highway') in ('trunk', 'primary', 'secondary', 'tertiary')])
    for r in B:
        if r['h'] > 0: continue
        k = random.Random(r['id']); a = r['p'].area; busy = len(main.query(r['p'], 'dwithin', 24)) > 0
        if 'guess' in STYLE: r['h'] = STYLE['guess'](k, a, busy); r['guess'] = True; continue
        lo, hi = (2, 3) if a < 130 else (3, 5) if a < 320 else (4, 9) if a < 1100 else (4, 11)
        r['h'] = k.uniform(lo, hi) * (1.75 if busy else 1) * 3.2 + 1; r['guess'] = True
    if CITY != 'dubai': B = [r for r in B if not (r['p'].centroid.distance(Point(0, 0)) < 75 and (r['h'] > 40 or r['mn'] > 20 or 'Pilier' in r['t'].get('name', '')))]      # the landmark is a dedicated Blender model
if NYC:       # the towers and anchorages of the bridges are models
    BR = [Point(1407+.691*a, -806-.7225*a) for a in (-545, -243, 243, 545)]+[Point(1889+.3895*a, -610-.921*a) for a in (-472, -224, 224, 472)]; n = len(B); B = [r for r in B if r['t'].get('building') != 'bridge' and not any(r['p'].distance(q) < 9 for q in BR)]; print('bridge towers dropped', n-len(B))
print('buildings', len(B))

# Well-known buildings the survey says too little about: style and colour by map id, or by place as (x, n, radius)
LOOK = dict(
    helsinki={1331998: (STONE, (228, 196, 122)), 1320784: (STONE, (230, 200, 128)), 122595247: (STONE, (230, 202, 134)), 1693201: (STONE, (228, 204, 146)), 22296373: (STONE, (222, 204, 160)), 6635: (STONE, (166, 154, 134)), 122595207: (STONE, (158, 152, 144)), 17342988: (BRICK, (158, 108, 84)), 122595243: (STONE, (206, 190, 158))},
    paris={2778854: (STONE, (216, 202, 174)), 79219308: (STONE, (218, 208, 188))}).get(CITY, {})
for r in B:
    o = r.get('o', r); t = {**o['t'], **r['t']}; key = random.Random(o['id'])
    mat = t.get('building:material'); area = o['p'].area; H = max(o['h'], r['h']); y = num((t.get('start_date') or '')[:4])
    if mat == 'glass': s = GLASS
    elif mat == 'brick': s = BRICK
    elif mat in ('stone', 'masonry', 'plaster'): s = STONE
    elif mat in ('metal',): s = GLASS
    elif mat == 'concrete': s = MODERN
    elif y: s = (STONE if key.random() < STYLE.get('plaster', .5) else BRICK) if y < 1946 else (MODERN if y < 1975 else GLASS)
    elif not NYC: s = key.choices([BRICK, STONE, MODERN, GLASS], next(w for m, w in STYLE['mix'] if H > m))[0]
    elif H > 110: s = key.choices([STONE, GLASS, MODERN], [.3, .45, .25])[0]
    elif H > 32: s = key.choices([BRICK, STONE, MODERN, GLASS], [.42, .36, .15, .07])[0]
    else: s = key.choices([BRICK, STONE, MODERN], [.72, .2, .08])[0]
    c = colour(t.get('building:colour')); 
    if c is None or (s == GLASS and sum(c) > 420):
        c = key.choice(STYLE.get('pal', PAL).get(s, PAL[STONE])); k = key.uniform(.86, 1.1); c = [min(225, v * k) for v in c]
    r['s'], r['c'], r['seed'] = s, [int(v) for v in c], (key.randrange(256), key.randrange(256))
    v = colour(t.get('building:colour')); look = LOOK.get(o['id']) or LOOK.get(r['id']) or next((q for a, q in LOOK.items() if isinstance(a, tuple) and r['p'].centroid.distance(Point(a[:2])) < a[2]), None)
    if v and s == GLASS and mat not in ('glass', 'metal') and sum(v) > 420 and H < 270: s = STONE if v[0] > v[2]+9 else MODERN; r['s'], r['c'] = s, [int(q) for q in v]       # nobody paints glass beige
    if look: r['s'], r['c'] = look[0], list(look[1])
    if t.get('building') in ('houseboat', 'boat') or t.get('floating') == 'yes': r['h'] = 3.6+r['seed'][0]/255*1.6; r['home'] = True; r['s'], r['c'] = MODERN, [(214, 206, 190), (92, 70, 54), (70, 84, 96), (120, 52, 44), (196, 198, 196)][r['seed'][1] % 5]
    if CITY == 'dubai' and r['part'] and r['h'] > 60 and r['p'].centroid.distance(Point(-22, 2.6)) < 75: r['burj'] = True; r['s'], r['c'], r['seed'] = GLASS, [104, 120, 136], (96, 200)      # surveyed tier by tier; the spire is a Blender model
    if not STYLE.get('deco', True) and s == STONE: r['seed'] = (r['seed'][0] % 136, r['seed'][1])      # the shader gives stone above 140 art deco piers
    if not NYC and r.get('guess') and area < 170 and H < 14: r['home'] = True       # no shopfront

twin = STRtree([r['p'] for r in B]); gone = set()        # the same outline mapped more than once: only the tallest is built
for i, r in enumerate(B):
    for j in twin.query(r['p'], 'intersects'):
        q = B[j]
        if j != i and j not in gone and r['h'] <= q['h'] and r['mn'] >= q['mn'] and (r['h'] < q['h'] or r['mn'] > q['mn'] or i > j) and abs(r['p'].area-q['p'].area) < .03*q['p'].area and r['p'].intersection(q['p']).area > .97*r['p'].area: gone.add(i); break
print('mapped twice', len(gone)); B = [r for i, r in enumerate(B) if i not in gone]
for l in CFG['landmark']:       # other monuments with a model of their own: the mapped parts stay as obstacles on the ground (wind, trees, lamps), but are not drawn
    if 'replaces' not in l: continue
    c = Point(l['at'][0], -l['at'][2]); own = [r for r in B if r['id'] in l.get('drop', ()) or r['p'].centroid.distance(c) < l['replaces'] and r['id'] not in l.get('keep', ()) and r['mn'] >= l.get('above', -1)]; most = l.get('solid', 400); B = [r for r in B if r not in own or r['mn'] < 3 and r['h'] > 4 and r['p'].area < most]
    for r in own: r['model'] = True; r['h'] = max(x['h'] for x in own) if most == 400 else r['h']
    print(l['model'], 'replaces', [(round(r['p'].area), r['mn']) for r in own], 'kept', sum(1 for r in B if r.get('model')))
TOWER = None
if NYC:       # One World Trade Center: a square of 65 m that turns by 45 degrees on its way up, in eight tall triangles of glass. Below, as steps for everything that asks how high the city is
    base = [(14.1, -44.0), (43.9, 13.6), (-14.1, 43.6), (-44.0, -14.1)]; top_ = [(29.1, -14.9), (14.8, 28.7), (-28.9, 15.1), (-15.1, -29.0)]; TOWER = (base, top_)
    for t0, t1 in ((-.15, .2), (.2, .45), (.45, .7), (.7, 1)):
        c = max(t0, 0); q = MultiPoint([(a[0]+(b[0]-a[0])*c, a[1]+(b[1]-a[1])*c) for a in base for b in sorted(top_, key=lambda b: math.dist(a, b))[:2]]).convex_hull
        B.append(dict(p=shapely.orient_polygons(q), h=54+363*t1, mn=0, t={}, part=False, id=10**12+int(t1*100), model=True, s=GLASS, c=[96, 118, 138], seed=(60, 120)))
for l in CFG['landmark']:       # `pads`: ground the model itself stands on, [x0, y0, x1, y1, height] along its own axes
    for i, (x0, y0, x1, y1, h) in enumerate(l.get('pads', ())):
        p = shapely.affinity.translate(shapely.affinity.rotate(box(x0, y0, x1, y1), l['yaw'], origin=(0, 0), use_radians=True), l['at'][0], -l['at'][2]); print(l['model'], 'pad over', [(r['id'], round(r['p'].intersection(p).area), round(r['h'])) for r in B if not r.get('model') and r['p'].intersects(p)])
        B.append(dict(p=shapely.orient_polygons(p), h=h, mn=0, t={}, part=False, id=10**12+i+round(l['at'][0]*100), model=True, s=STONE, c=[180, 176, 168], seed=(0, 0)))
btree = STRtree([r['p'] for r in B])
Harr = np.array([r['h'] for r in B]); Marr = np.array([r['mn'] for r in B])

# ---------------------------------------------------------------- mesh sink
class Sink:
    def __init__(s): s.v, s.w, s.n, s.b, s.c, s.i = [], [], [], [], [], []
    def poly(s, V, idx, N, W, b, c):
        o = len(s.v); s.v += V; s.n += [N] * len(V) if not isinstance(N, list) else N
        s.w += W; s.b += [b] * len(V); s.c += [c] * len(V); s.i += [o + k for k in idx]
sinks = {}
CH = 448.0
def sink(x, n): return sinks.setdefault((int(x // CH), int(n // CH)), Sink())

def tri(p):
    rings = [np.asarray(p.exterior.coords)[:-1]] + [np.asarray(q.coords)[:-1] for q in p.interiors]
    rings = [r for r in rings if len(r) >= 3]
    v = np.vstack(rings).astype(np.float64); ends = np.cumsum([len(r) for r in rings]).astype(np.uint32)
    f = np.asarray(earcut.triangulate_float64(v, ends)).reshape(-1, 3)
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    cr = (b[:, 0]-a[:, 0])*(c[:, 1]-a[:, 1])-(b[:, 1]-a[:, 1])*(c[:, 0]-a[:, 0])
    f[cr < 0] = f[cr < 0][:, ::-1]
    return v, f.reshape(-1)
def flat(S, p, y, b, c, up=1):
    v, f = tri(p); f = list(map(int, f)) if up > 0 else list(map(int, f[::-1]))
    S.poly([(x, y, -n) for x, n in v], f, (0, up, 0), [(x, n, 0, y) for x, n in v], b, c)
def quad(S, a, b, y0, y1, N, w, bb, c):
    S.poly([(a[0], y0, -a[1]), (b[0], y0, -b[1]), (b[0], y1, -b[1]), (a[0], y1, -a[1])], [0, 1, 2, 0, 2, 3], N, w, bb, c)

def ring_runs(co):
    """Groups consecutive edges with small turns, so curved facades get continuous windows."""
    d = np.diff(co, axis=0); L = np.hypot(d[:, 0], d[:, 1]); a = np.arctan2(d[:, 1], d[:, 0]); n = len(L)
    turn = np.abs((a - np.roll(a, 1) + math.pi) % (2*math.pi) - math.pi)
    starts = [i for i in range(n) if turn[i] > .42] or [0]
    out = []
    for k, s in enumerate(starts):
        e = starts[(k+1) % len(starts)]; m = (e - s) % n or n
        ids = [(s + j) % n for j in range(m)]; tot = L[ids].sum(); u = 0
        for i in ids: out.append((i, u, L[i], tot)); u += L[i]
    return out

def walls(S, r, p, y0, y1, kind_party=True, tops=None):
    """`tops` gives the outer edges heights of their own, for mansard roofs."""
    ytop = y1
    for ri, ring in enumerate([p.exterior, *p.interiors]):
        co = np.asarray(ring.coords)
        for i, u, L, tot in ring_runs(co):
            if L < .05: continue
            if tops: y1 = tops[i] if ri == 0 else ytop
            a, b = co[i], co[i+1]; dx, dn = (b - a) / L; N = (dn, 0, dx)  # outward (dn,-dx) in (x,n)
            base, kind = y0, WALL
            if kind_party and L > 3:
                # neighbour touching this wall?
                cover = []
                for f in (.25, .5, .75):
                    q = Point(a[0] + dx*L*f + dn*.9, a[1] + dn*L*f - dx*.9)
                    hs = [Harr[j] for j in btree.query(q, 'within') if Marr[j] <= y0 + 1 and B[j] is not r]
                    cover.append(max(hs, default=0))
                m = min(cover)
                if m > y0 + 2:
                    if m >= y1 - .5: continue
                    base = max(y0, m - 1.5)
                    kind = PARTY if (r['s'] in (BRICK, STONE) and not r['part'] and m - y0 > 6 and y1 - m < 30) else WALL
            quad(S, a, b, base, y1, N, [(u, base, tot, y1), (u+L, base, tot, y1), (u+L, y1, tot, y1), (u, y1, tot, y1)],
                 (r['s'], *r['seed'], kind), (*r['c'], 2 if r.get('home') else int(min(255, r['mn']))))

def ring_band(S, inner, outer, y0, y1, bb, c, under=True):
    """Solid moulding between two offset polygons: outer face, top and soffit."""
    band = outer.difference(inner)
    for q in polys(band):
        q = shapely.orient_polygons(q)
        flat(S, q, y1, bb, c)
        if under: flat(S, q, y0, bb, c, -1)
    for q in polys(outer):
        q = shapely.orient_polygons(q)
        for ring in [q.exterior, *q.interiors]:
            co = np.asarray(ring.coords)
            for a, b in zip(co[:-1], co[1:]):
                L = math.hypot(*(b-a))
                if L < .02: continue
                quad(S, a, b, y0, y1, ((b[1]-a[1])/L, 0, (b[0]-a[0])/L), [(0, y0, L, y1), (L, y0, L, y1), (L, y1, L, y1), (0, y1, L, y1)], bb, c)

def mansard(S, r, p, h, col):
    """Parisian roof: party walls rise straight and carry the chimneys, street and court sides lean back in zinc with a row of dormers."""
    co = np.asarray(p.exterior.coords); n = len(co)-1; ye = math.floor(h-3.3); h = ye+3.3; E = [(co[i+1]-co[i]) for i in range(n)]; Ls = [float(np.hypot(*e)) for e in E]; D = [e/max(l, 1e-6) for e, l in zip(E, Ls)]
    party = []
    for i in range(n):
        nr = np.array([D[i][1], -D[i][0]]); c = [max((Harr[j] for j in btree.query(Point(*(co[i]+E[i]*f+nr*.9)), 'within') if Marr[j] < 2 and B[j] is not r), default=0) for f in (.2, .5, .8)]; party.append(min(c) > ye-4)
    d = [0 if q else 1.3 for q in party]
    for _ in range(4):
        for i in range(n):
            if abs(D[i-1][0]*D[i][1]-D[i-1][1]*D[i][0]) < .12: d[i] = d[i-1] = min(d[i], d[i-1])
    V = []
    for i in range(n):
        a, b = D[i-1], D[i]; na, nb = np.array([-a[1], a[0]]), np.array([-b[1], b[0]]); x = a[0]*b[1]-a[1]*b[0]
        if abs(x) < .12: V.append(co[i]+nb*d[i]); continue
        q = nb*d[i]-na*d[i-1]; t = (q[0]*b[1]-q[1]*b[0])/x; V.append(co[i]+na*d[i-1]+a*t)
    V = np.array(V); top = Polygon(V, [list(q.coords) for q in p.interiors])
    if not top.is_valid or top.area < .4*p.area or any((V[(i+1) % n]-V[i])@D[i] < -.01 for i in range(n)): return False
    walls(S, r, p, 0, h, True, [h if d[i] == 0 else ye for i in range(n)]); flat(S, shapely.orient_polygons(top), h, (r['s'], *r['seed'], ROOF), col)
    k = random.Random(r['id']+9); z = k.uniform(.85, 1.12); zinc = (int(92*z), int(101*z), int(113*z), ye); wb = (STONE, *r['seed'], WALL); tb = (r['s'], *r['seed'], TRIM); lt = (*[min(235, int(v*1.04)) for v in r['c']], 0); iron = (22, 22, 24, 0)
    s2 = r['seed'][1]/255; nf = max(round((ye-4.9-1.7)/(s2*.9+3.15)), 1); fh = (ye-4.9-1.7)/nf
    for i, u, L, tot in ring_runs(co):
        if d[i] == 0:
            if party[i] and L > 6 and k.random() < .6:
                m = (co[i]+co[i+1])/2+np.array([-D[i][1], D[i][0]])*.36
                for o in ([0] if L < 12 else [-.25, .25]): props['chimney'].append((m[0]+E[i][0]*o, h-.1, -(m[1]+E[i][1]*o), math.atan2(D[i][1], D[i][0]), k.uniform(2.2, 4.6), k.uniform(1.5, 2.5), .62))
            continue
        a, b, c, e = co[i], co[i+1], V[(i+1) % n], V[i]; nr = np.array([D[i][1], -D[i][0]]); q = math.hypot(3.3, 1.3); N = (nr[0]*3.3/q, 1.3/q, -nr[1]*3.3/q)
        S.poly([(a[0], ye, -a[1]), (b[0], ye, -b[1]), (c[0], h, -c[1]), (e[0], h, -e[1])], [0, 1, 2, 0, 2, 3], N, [(u, ye, tot, ye+4.6), (u+L, ye, tot, ye+4.6), (u+L, h, tot, ye+4.6), (u, h, tot, ye+4.6)], wb, zinc)
        if L < 1: continue
        def shelf(y, w, t, c_, rail):      # cornice or balcony along this edge
            a2, b2 = a+nr*w, b+nr*w; fn = (nr[0], 0, -nr[1])
            quad(S, a2, b2, y, y+t, fn, [(0, y, L, y+t), (L, y, L, y+t), (L, y+t, L, y+t), (0, y+t, L, y+t)], tb, c_)
            for yy, up, idx in ((y+t, 1, [0, 1, 2, 0, 2, 3]), (y, -1, [2, 1, 0, 3, 2, 0])): S.poly([(a[0], yy, -a[1]), (a2[0], yy, -a2[1]), (b2[0], yy, -b2[1]), (b[0], yy, -b[1])], idx, (0, up, 0), [(v[0], v[1], 0, yy) for v in (a, a2, b2, b)], tb, c_)
            if rail:
                for y0, y1 in ((.12, .17), (.50, .55), (.90, .97)): quad(S, a2, b2, y+t+y0, y+t+y1, fn, [(0, y, L, y+1)]*4, tb, iron)
        shelf(ye-.42, .42, .42, lt, False)
        if L > 4 and nf >= 4 and len(streets.query(Point(*((a+b)/2+nr*6)), 'dwithin', 10)):
            shelf(4.9+fh-.12, .62, .16, lt, True); shelf(4.9+fh*(nf-1)-.12, .62, .16, lt, True)
    return True
METAL = 4       # wall kind: sheet metal roof, src/facade.ts
def pitched(S, r, p, ye):
    """Low sheet-metal roof rising from the eaves of the whole block, so houses that share a wall share a ridge. The height over any point follows its distance to the nearest open side."""
    k = random.Random(r['id']+3); near = [B[j]['p'] for j in btree.query(p.buffer(7), 'intersects') if B[j] is not r and Harr[j] > r['h']-3.6 and Marr[j] < 2 and not B[j].get('model')]
    U = max(polys(unary_union([p.buffer(.2), *[q.buffer(.2) for q in near]]).buffer(-.2)), key=lambda q: q.intersection(p).area); U = shapely.simplify(U, .3)
    rim = U.boundary; tan = k.uniform(.42, .58); D = min(k.uniform(5.2, 6.6), .5*math.sqrt(p.area)); y = lambda q: ye+tan*min(D, rim.distance(Point(*q)))
    c = k.choice([(66,66,70),(66,66,70),(118,58,46),(132,68,52),(104,126,112),(126,130,132),(92,86,82),(78,84,80)]); f_ = k.uniform(.85, 1.15); c = (*[int(v*f_) for v in c], 0); b = (r['s'], *r['seed'], METAL)
    steps = [0, D*.5, D*.999]; A = [U]+[U.buffer(-d, join_style='mitre', mitre_limit=3) for d in steps[1:]]; parts = [(a.difference(q), 0) for a, q in zip(A, A[1:])]+[(A[-1], 1)]
    for g, lid in parts:
        for q in polys(g.intersection(p)):
            if q.area < .02: continue
            v, f = tri(shapely.orient_polygons(q)); H = [y(t) for t in v]
            for a, e, d in f.reshape(-1, 3):
                P3 = [np.array((v[i][0], H[i], -v[i][1])) for i in (a, e, d)]; n = np.cross(P3[1]-P3[0], P3[2]-P3[0]); L = np.linalg.norm(n)
                if L < 1e-5: continue
                n = n/L; n = n if n[1] > 0 else -n; h = np.array((n[0], n[2])); m = np.hypot(*h); u = np.array((-h[1], h[0]))/m if m > .03 else np.array((1., 0.))
                S.poly([tuple(t) for t in P3], [0, 1, 2], tuple(n), [(float(t[0]*u[0]+t[2]*u[1]), float(t[1] if m > .03 else t[2]), 1, ye) for t in P3], b, c)
    co = np.asarray(p.exterior.coords); wall = (r['s'], *r['seed'], PARTY); wc = (*[int(v*.94) for v in r['c']], 0)
    for a, e in zip(co[:-1], co[1:]):       # gables where a neighbour stops short
        L = math.hypot(*(e-a))
        if L < .4 or max(rim.distance(Point(*(a+(e-a)*t))) for t in (.2, .5, .8)) < .3: continue
        n = max(1, round(L/1.6)); d = (e-a)/L
        for i in range(n):
            s, t = a+(e-a)*i/n, a+(e-a)*(i+1)/n; hs, ht = y(s), y(t)
            S.poly([(s[0], ye-.05, -s[1]), (t[0], ye-.05, -t[1]), (t[0], ht, -t[1]), (s[0], hs, -s[1])], [0, 1, 2, 0, 2, 3], (d[1], 0, d[0]), [(i*L/n, ye, L, ye+9), ((i+1)*L/n, ye, L, ye+9), ((i+1)*L/n, ht, L, ye+9), (i*L/n, hs, L, ye+9)], wall, wc)
    top = A[1].intersection(p)
    if not top.is_empty and p.area > 120:       # stacks stand near the ridge
        x0, y0, x1, y1 = top.bounds
        for _ in range(min(7, int(p.area/130)+1)):
            q = Point(k.uniform(x0, x1), k.uniform(y0, y1))
            if top.contains(q): mr = np.asarray(p.minimum_rotated_rectangle.exterior.coords); e = max((mr[i+1]-mr[i] for i in range(4)), key=lambda v: np.hypot(*v)); props['chimney'].append((q.x, y((q.x, q.y))-.7, -q.y, math.atan2(e[1], e[0]), k.uniform(.9, 2.3), k.uniform(1.9, 2.8), k.uniform(.6, .9)))
if STYLE.get('mansard'): streets = STRtree([LineString([P(g) for g in e['geometry']]) for e in osm if e['type'] == 'way' and e.get('tags', {}).get('highway') in ('trunk', 'primary', 'secondary', 'tertiary', 'residential', 'unclassified', 'pedestrian', 'living_street')])
props = {k: [] for k in ('tank', 'hvac', 'bulkhead', 'vent', 'lamp', 'signal', 'tree', 'steam', 'parked', *(('unit', 'cond', 'tower') if NYC else ()))}
if STYLE.get('mansard') or STYLE.get('pitched'): props['chimney'] = []
if TOWER:
    S = sink(1, 1); base, top_ = TOWER; bb = (GLASS, 60, 120, WALL); gc = (96, 118, 138)
    for a, b in zip(base, base[1:]+base[:1]):
        L = math.dist(a, b); d = ((b[0]-a[0])/L, (b[1]-a[1])/L); quad(S, a, b, 0, 54, (d[1], 0, d[0]), [(0, 0, L, 54), (L, 0, L, 54), (L, 54, L, 54), (0, 54, L, 54)], bb, (*gc, 0))
    def pane(a, b, c, ya, yc):       # a, b level at ya, the point c at yc
        A, B_, C = (np.array((p[0], y, -p[1])) for p, y in ((a, ya), (b, ya), (c, yc))); N = np.cross(B_-A, C-A); N = N/np.linalg.norm(N); m = np.array((a[0]+b[0], 0, -a[1]-b[1])); idx = [0, 1, 2]
        if N@m < 0: N = -N; idx = [0, 2, 1]
        L = math.dist(a, b); S.poly([tuple(A), tuple(B_), tuple(C)], idx, tuple(N), [(0, ya, L, 417), (L, ya, L, 417), (L/2, yc, L, 417)], bb, (*gc, 54))
    for i, a in enumerate(base):
        b = base[(i+1) % 4]; m = ((a[0]+b[0])/2, (a[1]+b[1])/2); pane(a, b, min(top_, key=lambda t: math.dist(t, m)), 54, 417)
        t = sorted(top_, key=lambda t: math.dist(t, a))[:2]; pane(t[0], t[1], a, 417, 54)
for k, r in enumerate(B):
    p, h, mn, t = r['p'], r['h'], r['mn'], r['t']; c0 = p.centroid; S = sink(c0.x, c0.y)
    shape = t.get('roof:shape', 'flat'); rb = (r['s'], *r['seed'], ROOF); tb = (r['s'], *r['seed'], TRIM); col = (*r['c'], 0)
    if h - mn < .4 or r.get('model'): continue
    if STYLE.get('mansard') and r['s'] in (BRICK, STONE) and mn < 1 and 14 < h < 33 and 80 < p.area < 3500 and len(p.exterior.coords) < 45 and shape in ('flat', 'mansard', 'gambrel', 'hipped', 'gabled') and mansard(S, r, p, h, col): continue
    if shape in ('pyramidal', 'dome', 'gabled', 'hipped', 'round', 'mansard') and p.area < 2500 and not p.interiors and not (STYLE.get('pitched') and shape in ('gabled', 'hipped', 'mansard') and mn < 1 and not r['part'] and r['s'] in (BRICK, STONE)):
        rh = num(t.get('roof:height'), None)
        if rh is None: rh = (h - mn) if (shape in ('pyramidal','dome') and h > 60 and p.area < 700) else min(5., (h-mn)*.4)
        rh = min(rh, h - mn); ye = h - rh
        if ye - mn > .3: walls(S, r, p, mn, ye, mn < 1)
        rings, steps = [np.asarray(p.exterior.coords)], 7 if shape in ('dome', 'round') else 1
        cx = np.array([c0.x, c0.y]); prev, py = rings[0], ye
        for q in range(1, steps+1):
            f = q/steps; sc = math.cos(f*math.pi/2) if steps > 1 else 1-f; y = ye + rh*(math.sin(f*math.pi/2) if steps > 1 else f)
            cur = cx + (rings[0]-cx)*sc
            for a, b, d, e in zip(prev[:-1], prev[1:], cur[1:], cur[:-1]):
                A, Bp, D, E_ = (a[0], py, -a[1]), (b[0], py, -b[1]), (d[0], y, -d[1]), (e[0], y, -e[1])
                N = np.cross(np.subtract(Bp, A), np.subtract(E_, A)); ln = np.linalg.norm(N)
                if ln < 1e-6: continue
                S.poly([A, Bp, D, E_], [0, 1, 2, 0, 2, 3], tuple(N/ln), [(0, py, 1, h)]*4, tb, (112, 142, 124, 0) if (steps > 1 or p.area > 60) and r['seed'][0] > 120 else col)
            prev, py = cur, y
        continue
    slope = STYLE.get('pitched') and r['s'] in (BRICK, STONE) and mn < 1 and 5 < h < 36 and p.area > 45 and t.get('roof:shape') != 'flat' and not r['part']
    area = p.area; inner = p.buffer(-.38, join_style='mitre') if area > 45 and h - mn > 4 and not slope else None
    par = 1.1 if inner is not None and not inner.is_empty and len(polys(inner)) == 1 else 0
    walls(S, r, p, mn, h, mn < 1.5 and not r.get('esb'))
    if par:
        for q in polys(p.difference(inner)): flat(S, shapely.orient_polygons(q), h, tb, col)
        ip = shapely.orient_polygons(polys(inner)[0])
        flat(S, ip, h - par, rb, col)
        for ring in [ip.exterior, *ip.interiors]:
            co = np.asarray(ring.coords)
            for a, b in zip(co[:-1], co[1:]):
                L = math.hypot(*(b-a))
                if L > .05: quad(S, b, a, h-par, h, (-(b[1]-a[1])/L, 0, -(b[0]-a[0])/L), [(0, h-par, L, h), (L, h-par, L, h), (L, h, L, h), (0, h, L, h)], tb, col)
    elif slope: pitched(S, r, p, h)
    else: flat(S, p, h, rb, col)
    if mn > 2.5: flat(S, p, mn, tb, col, -1)
    if r.get('burj'):       # polished steel fins from terrace to terrace, and the louvred plant floors that belt the tower
        fc = (196, 202, 208, 0); fb = (MODERN, 20, 20, TRIM); rc = np.asarray(p.exterior.coords)
        for i, u, L, tot in ring_runs(rc):
            if L < .3: continue
            e = (rc[i+1]-rc[i])/L; nr = np.array([e[1], -e[0]]); m = max(1, round(L/1.45))
            for k_ in range(m):
                q = rc[i]+e*L*(k_+.5)/m; y0 = max((Harr[j] for j in btree.query(Point(*(q+nr*.6)), 'within') if B[j] is not r), default=0)
                if y0 >= h-2: continue
                a, b = q-e*.07, q+e*.07; o = nr*.34; top = h+1.0
                for s0, s1, f in ((a+o, b+o, nr), (b+o, b, e), (a, a+o, -e)): quad(S, s0, s1, max(y0-.5, 0), top, (f[0], 0, -f[1]), [(0, 0, 1, top)]*4, fb, fc)
        for y in (72, 150, 230, 308, 402, 484, 574, 638):
            if y+7 < h: ring_band(S, p, p.buffer(.16, join_style='mitre'), y, y+6.5, (MODERN, 20, 20, TRIM), (58, 64, 72, 0), False)
    # mouldings on pre-war facades
    if r['s'] in (BRICK, STONE) and h - mn > 9 and area > 50 and len(p.exterior.coords) < 40:
        d = .35 + (r['seed'][0] / 255) * .55
        cc = (*[min(235, int(v*.6 + 185*.4)) for v in r['c']], 0) if r['seed'][1] > 100 else col
        ring_band(S, p, p.buffer(d, join_style='mitre'), h - 1.5 - d, h - .75, tb, cc)
        ring_band(S, p, p.buffer(d*.55, join_style='mitre'), h - 2.1 - d, h - 1.5 - d, tb, cc)
        if h > 24 and mn < 1: ring_band(S, p, p.buffer(.28, join_style='mitre'), 9.2, 9.75, tb, cc)
    # rooftop clutter
    if area > 90 and h > 9 and not r.get('esb') and par:
        core = p.buffer(-3.2)
        higher = [B[j]['p'] for j in btree.query(p, 'intersects') if B[j] is not r and Harr[j] > h + .5 and B[j]['p'].intersection(p).area > 5]
        if higher: core = core.difference(unary_union(higher).buffer(2.5))
        if not core.is_empty and core.area > 12:
            mr = p.minimum_rotated_rectangle; mc = np.asarray(mr.exterior.coords); e = max(((mc[i+1]-mc[i]) for i in range(4)), key=lambda v: np.hypot(*v)); rot = math.atan2(e[1], e[0])
            R = random.Random(r['id']); xb, yb, xc, yc = core.bounds; used = []
            def place(rad):
                for _ in range(14):
                    q = Point(R.uniform(xb, xc), R.uniform(yb, yc))
                    if core.contains(q) and all(q.distance(o) > rad + w for o, w in used): used.append((q, rad)); return q
            y = h - par
            if area > 160 and STYLE.get('huts', True) and (q := place(3)): props['bulkhead'].append((q.x, y, -q.y, rot, R.uniform(3.2, 6), R.uniform(2.6, 4.2), R.uniform(3, 5)))
            if r['s'] in (BRICK, STONE) and 20 < h < 190 and STYLE['tank'] and R.random() < STYLE['tank'] and (q := place(2.6)): props['tank'].append((q.x, y, -q.y, R.uniform(0, 6.28), *([R.uniform(.85, 1.25)]*3)))
            for _ in range(min(9, int(area / 170) + R.randrange(3))):
                if q := place(1.8): NYC and props['unit'].append((q.x, y, -q.y, rot + R.choice([0, math.pi/2]), *([R.uniform(.85, 1.35)]*3))) or not NYC and props['hvac'].append((q.x, y, -q.y, rot + R.choice([0, math.pi/2]), R.uniform(1.6, 3.6), R.uniform(1.1, 2.1), R.uniform(1.4, 2.6)))
            for _ in range(R.randrange(2, 6)):
                if q := place(.6): props['vent'].append((q.x, y, -q.y, 0, *([R.uniform(.7, 1.5)]*3)))
            if NYC and area > 130:
                F = random.Random(r['id']+77); R0, R = R, F
                if area > 420 and h > 24:
                    for _ in range(min(3, 1+int(area/1400))):
                        if q := place(3.1): props['tower'].append((q.x, y, -q.y, rot, *([F.uniform(.85, 1.15)]*3))); F.random() < .22 and props['steam'].append((q.x, y+4.2, -q.y, 0, 1.9, 1.9, 1.9))
                for _ in range(min(5, 1+int(area/330))):
                    if q := place(1.7): props['cond'].append((q.x, y, -q.y, rot+F.choice([0, math.pi/2]), *([F.uniform(.95, 1.35)]*3)))
                R = R0
            if h > 45 and R.random() < .1 and (q := place(.5)): props['steam'].append((q.x, y + 2, -q.y, 0, 1.6, 1.6, 1.6))

# ---------------------------------------------------------------- coastline and far city
wide = load('wide')
if os.path.exists(f'data/raw/{CITY}/coast.json'): wide = [e for e in wide if e.get('tags', {}).get('natural') != 'coastline'] + load('coast')      # a wider cut, so that shorelines cross the frame
X0, Y0, X1, Y1 = -8400, -9400, 8400, 10900
frame = box(X0, Y0, X1, Y1)
coast = [LineString([P(g) for g in e['geometry']]) for e in wide if e.get('tags', {}).get('natural') == 'coastline' and len(e['geometry']) > 1]
merged = unary_union([c.intersection(frame) for c in coast] + [frame.exterior])
cells = list(polygonize(merged)); ctree = STRtree(cells); score = [0.0]*len(cells)
for c in coast:
    co = np.asarray(c.coords)
    for a, b in zip(co[:-1], co[1:]):
        L = math.hypot(*(b-a))
        if L < 2: continue
        d = (b-a)/L; m = (a+b)/2; left = Point(m[0]-d[1]*1., m[1]+d[0]*1.); right = Point(m[0]+d[1]*1., m[1]-d[0]*1.)
        for i in ctree.query(left, 'within'): score[i] += L     # OSM: land lies on the left
        for i in ctree.query(right, 'within'): score[i] -= L
land = unary_union([c for c, s in zip(cells, score) if s > 0]) if coast else frame; print('land km2', round(land.area/1e6, 1), 'of', round(frame.area/1e6), 'landmark on land', land.contains(Point(0, 0)))
if True:            # rivers and lakes are mapped as areas
    wet = [q for e in [*wide, *osm] if e.get('tags', {}).get('natural') == 'water' and e['type'] != 'node' and (q := poly_of(e)) is not None and q.area > 350]
    land = land.difference(unary_union(wet)).buffer(0); print('water areas', len(wet), 'land km2', round(land.area/1e6, 1))
core_box = box(-1740, -1740, 1740, 1740); ISLE = None; BRIDGES = Polygon()
if NYC:             # piers, the small islands of the harbour, and the corridors of the two bridges
    import isle; land = land.union(unary_union([q for e in osm if e.get('tags', {}).get('man_made') == 'pier' and (q := poly_of(e)) is not None and q.area > 120]).buffer(.3)).buffer(-.2).buffer(.2)
    ISLE = Polygon(isle.shore(CFG, next((l['at'][0], -l['at'][2]) for l in CFG['landmark'] if l['model'] == 'libertyisle'))); land = land.difference(ISLE.buffer(4)); BRIDGES = unary_union([LineString([(1407+.691*a, -806-.7225*a), (1407+.691*b, -806-.7225*b)]).buffer(24) for a, b in ((-560, 1060),)]+[LineString([(1889-.3895*770, -610+.921*770), (1889+.3895*770, -610-.921*770)]).buffer(26)]); small = unary_union([q for q in polys(land) if q.area < 2.5e6]); isles_ = load('isles'); [e['tags'].setdefault('height', '13' if e['type'] == 'relation' else '9') for e in isles_]; wide += isles_
far = Sink()
def simple_box(S, p, h, s, c, seed):
    p = shapely.orient_polygons(p); r = dict(s=s, seed=seed, c=c, mn=0, part=True)
    walls(S, r, p, 0, h, False); flat(S, p, h, (s, *seed, ROOF), (*c, 0))
nfar = 0; tall = []
for e in wide:
    t = e.get('tags', {})
    if 'building' not in t or not ('height' in t or 'building:levels' in t): continue
    g = poly_of(e)
    if g is None: continue
    h = min(num(t.get('height')) or num(t.get('building:levels'), 10)*3.5, 545)
    for q in polys(shapely.simplify(g, 2.0)):
        if q.area < 60 or core_box.contains(q.centroid) or q.centroid.distance(core_box) < 1: continue
        s = {'glass': GLASS, 'brick': BRICK}.get(t.get('building:material')) or rng.choices([BRICK, STONE, GLASS, MODERN], [.35, .2, .25, .2])[0]
        c = colour(t.get('building:colour')) or rng.choice(STYLE.get('pal', PAL)[s]); c = [int(v) for v in c]; tall.append(q); nfar += 1
        if h > 200 and q.area > 900:   # taper supertalls a little so they do not read as slabs
            simple_box(far, q, h*.82, s, c, (rng.randrange(256), rng.randrange(256))); q2 = shapely.affinity.scale(q, .7, .7); simple_box(far, q2, h, s, c, (9, 9))
        else: simple_box(far, q, h, s, c, (rng.randrange(256), rng.randrange(256)))
parkp = unary_union([q for e in wide if e.get('tags', {}).get('leisure') == 'park' and (q := poly_of(e)) is not None and q.area > 5e4 and q.distance(core_box) > 5])
ttree = STRtree(tall); nfill = 0; cR, sR = math.cos(-GRID_ROT), math.sin(-GRID_ROT); landp = shapely.prepared.prep(land.buffer(-25)); corep = core_box.buffer(30); prk = shapely.prepared.prep(unary_union([parkp.buffer(25), BRIDGES.buffer(20), *([small] if NYC else [])]))
for iu in range(-110, 111):
    for iv in range(-150, 151):
        u, v = iu*96 + 48, iv*66 + 33
        x, n = u*cR - v*sR, u*sR + v*cR
        if not (X0 < x < X1 and Y0 < n < Y1) or (x*x+n*n) > 9200**2: continue
        q = Point(x, n)
        if not landp.contains(q) or corep.contains(q) or prk.contains(q) or 'fill' in STYLE and rng.random() > STYLE['fill']*(1.7 if math.hypot(x, n) < 3400 else 1): continue
        near = math.hypot(x, n) < 4200
        for sub in ((-22, 0), (22, 0)) if near else ((0, 0),):
            w, d = (17 + rng.random()*4, 21 + rng.random()*4) if near else (38, 23)
            cx, cn = x + sub[0]*cR, n + sub[0]*sR
            q = Polygon([(cx + a*cR - b*sR, cn + a*sR + b*cR) for a, b in ((-w, -d), (w, -d), (w, d), (-w, d))])
            if len(ttree.query(q, 'intersects')): continue
            s = rng.choices([BRICK, STONE, MODERN], STYLE['farmix'])[0]; c = rng.choice(STYLE.get('pal', PAL)[s]); nfill += 1
            simple_box(far, q, rng.uniform(*STYLE['far'][0]) if x > -2600 else rng.uniform(*STYLE['far'][1]), s, c, (rng.randrange(256), rng.randrange(256)))
print('far tall', nfar, 'fill', nfill)

# ---------------------------------------------------------------- streets
W = dict(motorway=15, trunk=15, primary=17.5, secondary=16.5, tertiary=12, residential=9.6, unclassified=9.6, living_street=7, service=4.5, motorway_link=7, trunk_link=7, primary_link=8, secondary_link=8); W = STYLE.get('W', W)
roads = []; decks = []; spans = []
for e in osm:
    t = e.get('tags', {}); hw = t.get('highway')
    if e['type'] != 'way' or hw not in W or t.get('tunnel') == 'yes' or t.get('area') == 'yes' or num(t.get('layer'), 0) < 0 or NYC and (t.get('bridge') and hw.endswith('_link') or 'Bridge' in t.get('name', '') and t.get('bridge')) or t.get('service') in ('parking_aisle', 'driveway'): continue
    if CITY == 'dubai': hw = {'motorway': 'trunk', 'motorway_link': 'primary_link'}.get(hw, hw)       # these run at street level
    lanes = num(t.get('lanes')); w = W[hw]
    if CITY == 'paris' and hw == 'service' and t.get('name', '').startswith('Pont'): hw, w, lanes = 'tertiary', 9, 1      # Pont d'Iéna is mapped as a building site at the moment
    if lanes and hw != 'service': w = min(44 if t.get('junction') in ('roundabout', 'circular') else 24, lanes*3.2 + (4.6 if hw not in ('motorway', 'motorway_link') else 1)) 
    if hw in ('residential', 'unclassified'): w = max(9.2, min(w, 12)) if NYC else W[hw]
    if len(e['geometry']) > 1 and (t.get('bridge') or num(t.get('layer'), 0) > 0):
        l = LineString([P(g) for g in e['geometry']])
        if hw == 'motorway': decks.append(dict(l=l, w=max(9, (lanes or 2)*3.4 + 2.4), lanes=int(lanes or 2), one=t.get('oneway') == 'yes')); continue      # elevated expressway
        spans.append(l.buffer(w/2 + 2.6, cap_style='flat'))
    elif not NYC and hw in ('motorway', 'motorway_link'): continue
    roads.append(dict(l=LineString([P(g) for g in e['geometry']]), w=w, hw=hw, name=t.get('name', ''), one=t.get('oneway') == 'yes', lanes=int(lanes or 0)))
if CITY == 'dubai':     # the metro viaduct along Sheikh Zayed Road
    for e in osm:
        t = e.get('tags', {})
        if e['type'] == 'way' and t.get('railway') in ('subway', 'light_rail') and (t.get('bridge') or num(t.get('layer'), 0) > 0): decks.append(dict(l=LineString([P(g) for g in e['geometry']]), w=5, lanes=1, one=True, rail=True))
clip = box(-1780, -1780, 1780, 1780)
if spans: land = land.union(unary_union(spans).buffer(6).buffer(-5.5))       # bridges across water
R = unary_union([r['l'].buffer(r['w']/2, cap_style='round' if r['hw'] != 'service' else 'flat') for r in roads]).buffer(STYLE['close']).buffer(-STYLE['close']).simplify(.08)
bu = unary_union([r['p'].buffer(.01) for r in B if r['mn'] < 3 and r['p'].area > 30 and not r.get('model')])
R = R.difference(bu).buffer(-.6).buffer(.6)
walk = clip.intersection(land).difference(R)
parks = []
for e in osm:
    t = e.get('tags', {})
    if t.get('leisure') in ('park', 'garden') or (STYLE.get('sand') and t.get('landuse') == 'grass'):
        g = poly_of(e)
        if g is not None and g.area > 150: parks.append(g)
print('roads done')
green = unary_union(parks).intersection(clip).difference(R.buffer(2.6)).difference(bu)
paths = unary_union([LineString([P(g) for g in e['geometry']]).buffer(num(e['tags'].get('width'), 2.6)/2) for e in osm if e['type'] == 'way' and e.get('tags', {}).get('highway') in ('footway', 'pedestrian', 'steps') and len(e['geometry']) > 1])
green = green.difference(paths).buffer(-.3).buffer(.3).simplify(.1)
ASPH, SIDE, GRASS, PAINT, WATER, CURB, YELLOW, LAND, STEEL, BALLAST = range(10)
gsinks = {}
def gsink(x, n): return gsinks.setdefault((int(x // CH), int(n // CH)), Sink())
def gflat(g, y, m, wall=0):
    x0, y0, x1, y1 = g.bounds
    for i in range(int(x0//CH), int(x1//CH)+1):
        for j in range(int(y0//CH), int(y1//CH)+1):
            for q in polys(g.intersection(box(i*CH, j*CH, (i+1)*CH, (j+1)*CH))):
                if q.area < .3: continue
                S = gsink((i+.5)*CH, (j+.5)*CH); q = shapely.orient_polygons(q); flat(S, q, y, (m, 0, 0, 0), (255, 255, 255, 0))
                if wall:
                    for ring in [q.exterior, *q.interiors]:
                        co = np.asarray(ring.coords)
                        for a, b in zip(co[:-1], co[1:]):
                            L = math.hypot(*(b-a))
                            if L > .02: quad(S, a, b, y-wall, y, ((b[1]-a[1])/L, 0, (b[0]-a[0])/L), [(0, 0, L, y), (L, 0, L, y), (L, wall, L, y), (0, wall, L, y)], (CURB, 0, 0, 0), (255, 255, 255, 0))
gflat(clip.intersection(land), 0, ASPH)
if STYLE.get('sand'):       # open ground beyond the pavements is desert
    sand = walk.difference(green.buffer(1)).difference(R.buffer(5.5)).difference(unary_union([r['p'] for r in B if r['mn'] < 3 and (r['p'].area > 900 or r['h'] > 20)]).buffer(9)).difference(bu.buffer(1.4)).difference(paths).difference(Point(-22, 2.6).buffer(190)).buffer(-3).buffer(3).simplify(.2)
    sand = unary_union([q for q in polys(sand) if q.area > 250]); print('sand', round(sand.area/1e6, 2), 'km2'); gflat(sand, .15, LAND)
else: sand = Polygon()
paved = walk.difference(green.buffer(-.01)); gflat(paved.difference(sand.buffer(-.01)) if STYLE.get('sand') else paved, .16, SIDE, .16)
gflat(green, .22, GRASS, .06)
far_land = land.difference(clip).simplify(4); 
fl = Sink()
for q in polys(far_land):
    if q.area > 2000: flat(fl, shapely.orient_polygons(q), 1.2 if False else 0, (LAND, 0, 0, 0), (120, 112, 100, 0))
for q in polys(parkp.intersection(land)): flat(fl, shapely.orient_polygons(q), 9, (GRASS, 0, 0, 0), (255, 255, 255, 0))

print('ground meshes done')
trains = []; transit = []
if STYLE.get('rails'):      # the railway yard on its bed of ballast, and tram tracks set flush in the streets
    line = lambda kind: [LineString([P(g) for g in e['geometry']]) for e in osm if e['type'] == 'way' and e.get('tags', {}).get('railway') == kind and e['tags'].get('tunnel') != 'yes' and num(e['tags'].get('layer'), 0) >= 0 and len(e['geometry']) > 1]
    main_, tram = line('rail'), line('tram'); bed = unary_union([l.buffer(2.3) for l in main_]).buffer(1.2).buffer(-1.2).intersection(clip).difference(bu).simplify(.1); gflat(bed, .2, BALLAST, .2)
    def rail(l, y, half, w, h):
        l = l.intersection(clip)
        for l in (l.geoms if hasattr(l, 'geoms') else [l]):
            if l.is_empty or l.length < 1: continue
            for o in (q for s in (-1, 1) for g in [l.offset_curve(s*half)] for q in (g.geoms if hasattr(g, 'geoms') else [g])):
                co = np.asarray(o.coords)
                for a, b in zip(co[:-1], co[1:]):
                    L = math.hypot(*(b-a))
                    if L < .05: continue
                    d = (b-a)/L; n = np.array([-d[1], d[0]])*w/2; S = gsink(*((a+b)/2)); q = [a-n, b-n, b+n, a+n]
                    S.poly([(v[0], y+h, -v[1]) for v in q], [0, 1, 2, 0, 2, 3], (0, 1, 0), [(v[0], v[1], 0, 0) for v in q], (STEEL, 0, 0, 0), (255, 255, 255, 0))
                    if h > .05:
                        for e0, e1, m in ((a-n, b-n, -n), (b+n, a+n, n)): quad(S, e0, e1, y, y+h, (m[0]*2/w, 0, -m[1]*2/w), [(0, 0, L, 1)]*4, (STEEL, 0, 0, 0), (255, 255, 255, 0))
    for l in main_: rail(l, .2, .762, .075, .16)
    # platforms: .55 m above the rails, edged with pale slabs and a white line
    quay = unary_union([g for e in osm if e['type'] == 'way' and e.get('tags', {}).get('railway') == 'platform' and e['tags'].get('name', '').startswith('Laituri') for g in [poly_of(e)] if g is not None]).buffer(.3).buffer(-.3)
    quay = quay.difference(unary_union([l.buffer(1.75) for l in main_])).difference(bu); quay = unary_union([q for q in polys(quay) if q.area > 30]); PY = .91
    rim = quay.difference(quay.buffer(-.95)); line_ = quay.buffer(-.95).difference(quay.buffer(-1.09)); gflat(quay.buffer(-1.09), PY, SIDE); gflat(rim, PY, CURB, .75); gflat(line_, PY, PAINT)
    for n in range(14, 260, 44):       # lamps along the platforms, between the masts of the overhead line
        for q in (quay.intersection(LineString([(-400, n), (-190, n)])).geoms if quay.intersects(LineString([(-400, n), (-190, n)])) else ()):
            if q.length > 5: c = q.centroid; props['lamp'].append((c.x, PY, -c.y, math.pi/2, .8, .8, .8))
    import rails as RW
    ends = {e['tags']['railway:track_ref']: P(e['geometry'][0]) if P(e['geometry'][0])[1] < P(e['geometry'][-1])[1] else P(e['geometry'][-1]) for e in osm if e['type'] == 'way' and e.get('tags', {}).get('railway') == 'rail' and 'railway:track_ref' in e['tags'] and min(P(g)[1] for g in e['geometry']) < 25}
    ways = RW.routes([[P(g) for g in e['geometry']] for e in osm if e['type'] == 'way' and e.get('tags', {}).get('railway') == 'rail' and e['tags'].get('tunnel') != 'yes'], dict(sorted(ends.items())), lambda p: p[1] > 1870, bu, quay)
    trains = [dict(track=int(w['name']), clear=round(w['clear'], 1), platform=round(w['platform'], 1), meets={int(k): v for k, v in w['meets'].items()}, pts=[[round(x, 2), round(-y, 2)] for x, y in w['pts']]) for w in ways]
    for w in trains: print('track', w['track'], 'length', len(w['pts'])*4, 'clear', w['clear'], 'platform', w['platform'], 'meets', w['meets'])
    for l in tram: rail(l, .012, .5, .07, .012)
    print('rails', len(main_), 'tram', len(tram), 'bed', round(bed.area))
def mark(cx, cn, dx, dn, L, w, m):   # painted rectangle, long axis along (dx, dn)
    a = np.array([dx, dn])*L/2; b = np.array([-dn, dx])*w/2; c = np.array([cx, cn])
    pts = [c-a-b, c+a-b, c+a+b, c-a+b]
    gsink(cx, cn).poly([(p[0], .025, -p[1]) for p in pts], [0, 1, 2, 0, 2, 3], (0, 1, 0), [(p[0], p[1], 0, 0) for p in pts], (m, 0, 0, 0), (255, 255, 255, 0))
from collections import defaultdict
big = [r for r in roads if r['hw'] not in ('service', 'motorway', 'motorway_link', 'living_street')]
nodes = defaultdict(set)
for i, r in enumerate(big):
    for c in r['l'].coords: nodes[(round(c[0], 1), round(c[1], 1))].add((r['name'], round((math.atan2(*(np.subtract(r['l'].coords[-1], r['l'].coords[0])[::-1])) % math.pi) / .5)))
isec = [Point(k) for k, v in nodes.items() if len(v) > 1]
if True:            # only where there really are lights, one per crossing
    lights = STRtree([Point(P(e)) for e in osm if e['type'] == 'node' and e['tags'].get('highway') == 'traffic_signals']); keep = []
    for p in isec:
        if len(lights.query(p, 'dwithin', 22)) and all(p.distance(q) > 16 for q in keep): keep.append(p)
    isec = keep
iz = unary_union([p.buffer(15) for p in isec]); izp = shapely.prepared.prep(iz); Rp = shapely.prepared.prep(R); rtree = STRtree([r['l'] for r in big])
ncw = 0; Rparts = polys(R.buffer(-.3)); Rpt = STRtree(Rparts)
for e in osm:
    if e['type'] == 'way' and e.get('tags', {}).get('footway') == 'crossing':
        l0 = LineString([P(g) for g in e['geometry']]); segs = []
        for j in Rpt.query(l0, 'intersects'):
            l = l0.intersection(Rparts[j]); segs += [l] if isinstance(l, LineString) else [x for x in l.geoms if isinstance(x, LineString)]
        for s in segs:
            if s.is_empty or s.length < 4 or s.length > 40: continue
            a, b = np.array(s.coords[0]), np.array(s.coords[-1]); d = (b-a)/np.hypot(*(b-a)); ncw += 1
            j = rtree.nearest(s.centroid); rl = big[j]['l']; q = rl.project(s.centroid); m = np.subtract(rl.interpolate(q+1).coords[0], rl.interpolate(q-1).coords[0]); m = m/(np.hypot(*m) or 1)
            if abs(m@d) > .7: m = np.array([-d[1], d[0]])
            for k in range(int(s.length/1.25)):
                c = a + d*(.6 + k*1.25); mark(*c, *m, 3.3, .62, PAINT)
for r in big:
    n = r['lanes'] or (3 if r['w'] > 14 else 1)
    if n < 2 or (not NYC and r['w'] < 9): continue
    lw = 3.2; L = r['l'].length; q = 2.0
    while q < L - 2:
        c = r['l'].interpolate(q); f = np.subtract(r['l'].interpolate(q+.8).coords[0], r['l'].interpolate(q-.8).coords[0]); f = f/(np.hypot(*f) or 1)
        if not izp.contains(c):
            for k in range(1, n):
                o = (k - n/2)*lw; mid = (not r['one']) and k == n//2
                x, y_ = c.x - f[1]*o, c.y + f[0]*o
                if mid and not NYC: mark(x, y_, *f, 3.02, .15, PAINT)
                elif mid: mark(x - f[1]*.14, y_ + f[0]*.14, *f, 3.02, .11, YELLOW); mark(x + f[1]*.14, y_ - f[0]*.14, *f, 3.02, .11, YELLOW)
                elif int(q/3) % 4 == 0: mark(x, y_, *f, 3, .13, PAINT)
        q += 3
print('crosswalks', ncw, 'intersections', len(isec))

# ---------------------------------------------------------------- traffic paths
groups = defaultdict(list)
for r in big:
    if r['name'] or r['w'] >= 9: groups[(r['name'] or r['hw'], r['one'])].append(r)
DECK = 11.4; traffic = []; itree = STRtree(isec)
for (name, one), rs in groups.items():
    # keep digitised direction (one-way = travel direction): chain by endpoints
    starts = defaultdict(list)
    for r in rs: starts[tuple(np.round(r['l'].coords[0], 1))].append(r)
    ends = {tuple(np.round(r['l'].coords[-1], 1)) for r in rs}; seen = set()
    for r in sorted(rs, key=lambda r: tuple(np.round(r['l'].coords[0], 1)) in ends):
        if id(r) in seen: continue
        ch, co, cur = [], list(r['l'].coords), r
        while cur is not None:
            seen.add(id(cur)); ch.append(cur)
            if cur is not r: co += cur['l'].coords[1:]
            cur = next((x for x in starts[tuple(np.round(cur['l'].coords[-1], 1))] if id(x) not in seen), None)
        l = LineString(co).simplify(.15)
        if l.length < 220: continue
        w = float(np.median([x['w'] for x in ch])); n = int(np.median([x['lanes'] or (3 if x['w'] > 14 else 1) for x in ch]))
        d = np.subtract(co[-1], co[0]); ax = 0 if abs(d @ np.array([math.sin(GRID_ROT), math.cos(GRID_ROT)])) > abs(d @ np.array([math.cos(GRID_ROT), -math.sin(GRID_ROT)])) else 1
        st = sorted({round(l.project(isec[i])) for i in itree.query(l.buffer(6)) if isec[i].distance(l) < 5}); st = [s for i, s in enumerate(st) if i == 0 or s - st[i-1] > 25]
        for rev in ([False] if one else [False, True]):
            q = l.reverse() if rev else l
            traffic.append(dict(name=name, w=w, lanes=max(1, n if one else n//2), one=one, axis=ax, pts=[[round(x, 2), round(-y, 2)] for x, y in q.coords], stops=[round(l.length - s) for s in reversed(st)] if rev else st))
for k, d in enumerate(decks):        # expressways: chain the pieces, then run them eleven metres up
    d['name'] = 'deck'
dl = [linemerge(unary_union([d['l'] for d in decks]))] if decks else []; dl = [l for g in dl for l in (g.geoms if hasattr(g, 'geoms') else [g])]
if decks:
    starts = defaultdict(list); seen = set(); key = lambda c: tuple(np.round(c, 1))
    for d in decks: starts[key(d['l'].coords[0])].append(d)
    ends = {key(d['l'].coords[-1]) for d in decks}
    for d in sorted(decks, key=lambda d: key(d['l'].coords[0]) in ends):
        if id(d) in seen: continue
        co, cur = list(d['l'].coords), d
        while cur is not None:
            seen.add(id(cur)); co += cur['l'].coords[1:] if cur is not d else []
            cur = next((x for x in starts[key(cur['l'].coords[-1])] if id(x) not in seen), None)
        l = LineString(co).simplify(.15)
        if l.length > 220 and not d.get('rail'): traffic.append(dict(name='deck', w=d['w'], lanes=d['lanes'], one=True, axis=0, y=DECK, pts=[[round(x, 2), round(-y, 2)] for x, y in l.coords], stops=[]))
if NYC:       # both ways over the Brooklyn Bridge, two lanes each; `h` is how high the road is at each point
    zr = lambda a: 41.5-3.5*(a/243)**2 if abs(a) < 243 else 38-11*(abs(a)-243)/284 if abs(a) < 527 else max(.25, 27-26.75*(abs(a)-527)/(398 if a < 0 else 560))
    for way in (1, -1):
        A = [a for a in range(-920, 1000, 20)][::way]; traffic.append(dict(name='Brooklyn Bridge', w=8.6, lanes=2, one=True, axis=0, y=20, pts=[[round(1407+.691*a+.7225*-8.1*way, 2), round(806+.7225*a+.691*8.1*way, 2)] for a in A], h=[round(zr(a), 2) for a in A], stops=[]))
print('traffic paths', len(traffic), round(sum(LineString(t['pts']).length for t in traffic)/1000), 'km')

# ---------------------------------------------------------------- street furniture
for r in big:
    L = r['l'].length; q = 8.0
    while q < L:
        c = r['l'].interpolate(q); f = np.subtract(r['l'].interpolate(q+.5).coords[0], r['l'].interpolate(q-.5).coords[0]); f = f/(np.hypot(*f) or 1); s = 1 if int(q/29) % 2 else -1
        x, y_ = c.x - f[1]*s*(r['w']/2+.7), c.y + f[0]*s*(r['w']/2+.7)
        if not Rp.contains(Point(x, y_)): props['lamp'].append((x, .16, -y_, math.atan2(f[0]*s, -f[1]*s) + math.pi/2, 1, 1, 1))
        # street trees fill gaps the OSM survey missed
        if (r['hw'] in STYLE['palms'] if 'palms' in STYLE else r['hw'] == 'tertiary' and not NYC) and rng.random() < .55:
            o = -s*(r['w']/2+1.3); x, y_ = c.x - f[1]*o + f[0]*9, c.y + f[0]*o + f[1]*9; pt = Point(x, y_)
            if not Rp.contains(pt) and not len(btree.query(pt.buffer(1.6), 'intersects')) and not any(q.contains(pt) for q in spans): props['tree'].append((x, .16, -y_, rng.uniform(0, 6.28), *([rng.uniform(.55, .95)]*3)))
        if rng.random() < .05: props['steam'].append((c.x - f[1]*r['w']*.2, .03, -(c.y + f[0]*r['w']*.2), 0, 1, 1, 1))
        q += 29
for r in big:      # parked cars line most side streets
    if not STYLE['parked'] or r['hw'] not in ('residential', 'unclassified', 'secondary', 'tertiary') or r['w'] < STYLE.get('minpark', 9): continue
    L = r['l'].length
    for s in (-1, 1):
        q = rng.uniform(2, 6)
        while q < L - 2:
            c = r['l'].interpolate(q); f = np.subtract(r['l'].interpolate(q+.5).coords[0], r['l'].interpolate(q-.5).coords[0]); f = f/(np.hypot(*f) or 1); o = s*(r['w']/2-1.12)
            x, y_ = c.x - f[1]*o, c.y + f[0]*o
            if rng.random() < STYLE['parked'] and not izp.contains(c) and Rp.contains(Point(x, y_)): props['parked'].append((x, .01, -y_, math.atan2(f[1], f[0]) + (0 if r['one'] or s < 0 else math.pi), 1, 1, 1))
            q += rng.uniform(5.7, 6.9)
for e in osm:
    if e['type'] != 'node': continue
    x, n = P(e); t = e['tags']
    if t.get('natural') == 'tree' and not Rp.contains(Point(x, n)): props['tree'].append((x, .16, -n, rng.uniform(0, 6.28), *([rng.uniform(.7, 1.25)]*3)))
import streetlife as SL
for g in polys(green):
    if g.area < 300: continue
    x0, y0, x1, y1 = g.bounds
    for _ in range(int(g.area/75)):
        q = Point(rng.uniform(x0, x1), rng.uniform(y0, y1))
        if g.contains(q) and not SL.on_lawn(CITY, q.x, q.y): props['tree'].append((q.x, .2, -q.y, rng.uniform(0, 6.28), *([rng.uniform(.8, 1.5)]*3)))
if STYLE.get('signs'):      # vertical signs, stacked up the corners of the smaller buildings on busy streets
    props['sign'] = []; busy = STRtree([r['l'] for r in big if r['w'] >= 9])
    for r in B:
        k = random.Random(r['id'] + 5)
        if r.get('home') or r['mn'] > 1 or not 9 < r['h'] < 48 or r['p'].area > 1300 or k.random() > STYLE['signs']: continue
        co = np.asarray(r['p'].exterior.coords); best = None
        for a, b in zip(co[:-1], co[1:]):
            L = math.hypot(*(b-a)); m = (a+b)/2
            if L < 3.5: continue
            nr = np.array([b[1]-a[1], a[0]-b[0]])/L; j = busy.nearest(Point(*m)); l = busy.geometries[j]; d = l.distance(Point(*m))
            if d < 19 and l.distance(Point(*(m+nr*2))) < d - 1 and (best is None or L > best[0]): best = (L, a, b, nr)
        if not best: continue
        L, a, b, nr = best
        for e in ([0], [1], [0, 1])[k.randrange(3)]:
            p = a + (b-a)*((.35 + e*(L-.7))/L); y = 5.2 + k.random()*1.5
            if len(btree.query(Point(*(p+nr*.9)), 'within')): continue
            while y < r['h'] - 4 and k.random() < .86:
                z = k.uniform(.85, 1.25); H = (3, 2, 2, 3, 2, 4, 2, 1, 2, 2)[len(props['sign']) % 10]*1.02 + .24      # letters on sign0..9 in build_landmarks.py; the game picks the model by index
                props['sign'].append((p[0], y, -p[1], math.atan2(nr[1], nr[0]), z, z, z)); y += z*H + k.uniform(.25, 1.2)
    print('signs', len(props['sign']))
props['lamp'] = [q for q in props['lamp'] if not len(btree.query(Point(q[0], -q[2]), 'within'))]

# ---------------------------------------------------------------- life in the streets
key = random.Random(17); solid_ = [r['p'] for r in B if r['mn'] < 3]; ppl = clip.buffer(-12).intersection(land.buffer(-1)); pplp = shapely.prepared.prep(ppl)
tramway = [[P(g) for g in e['geometry']] for e in osm if e['type'] == 'way' and e.get('tags', {}).get('railway') == 'tram' and e['tags'].get('service') != 'yard' and e['tags'].get('tunnel') != 'yes' and len(e['geometry']) > 1]
halts = lambda k, v: [Point(P(e)) for e in life if e['type'] == 'node' and e['tags'].get(k) == v]
bstop = halts('highway', 'bus_stop'); tstop = halts('railway', 'tram_stop') if tramway else []; props['shelter'] = []; props['waiting'] = []; side = -1 if CFG['leftHand'] else 1; roadway = R
if tramway:
    transit += SL.trams(tramway, tstop); tl = STRtree([LineString(w) for w in tramway]); near_track = lambda q, d: len(tl.query(Point(q[0], -q[2]), 'dwithin', d)) > 0
    for k, d in dict(parked=2.45, lamp=1.75, tree=2.2).items(): n0 = len(props[k]); props[k] = [q for q in props[k] if not near_track(q, d)]; print(k, 'moved off the tram tracks', n0 - len(props[k]))
    roadway = unary_union([R, *[LineString(w).buffer(1.45) for w in tramway]]); walls = STRtree(solid_)
    ok_ = shapely.prepared.prep(R.buffer(.35)); props['wire'], props['pole'] = SL.wires(tramway, walls, clip.buffer(-8), lambda p: not ok_.contains(Point(p)) and not near_track((p[0], 0, -p[1]), 1.7) and not len(btree.query(Point(p), 'dwithin', .4)))
for pts, lines in ((tstop, [LineString(w) for w in tramway]), (bstop, [r['l'] for r in big if r['w'] >= 7])):
    a, b = SL.shelters(pts, lines, roadway, ppl, btree, key, side); props['shelter'] += [q for q in a if all(math.dist(q[:3], o[:3]) > 9 for o in props['shelter'])]; props['waiting'] += b
print('shelters', len(props['shelter']), 'waiting', len(props['waiting']))
stopt = STRtree(bstop); nb = 0
for t in traffic:       # where buses pull in: stops on the kerb side of a lane
    l = LineString([(x, -z) for x, z in t['pts']]); t['bus'] = []
    if t.get('y') or not len(bstop): continue
    for i in stopt.query(l, 'dwithin', t['w']/2+5):
        s = l.project(bstop[i]); c, f = SL.at(l, s); d = (np.array(bstop[i].coords[0])-c)@np.array([f[1], -f[0]])*side
        if 30 < s < l.length-30 and d > 0: t['bus'].append(round(s, 1))
    t['bus'] = [s for i, s in enumerate(sorted(t['bus'])) if i == 0 or s - sorted(t['bus'])[i-1] > 40]; nb += len(t['bus'])
print('bus stops on lanes', nb, 'on', sum(1 for t in traffic if t['bus']), 'of', len(traffic), 'paths')
import roadnet as RN
heads = [P(e) for e in osm if e['type'] == 'node' and e['tags'].get('highway') == 'traffic_signals']; holes = {tuple(np.round(P(e['geometry'][k]), 1)) for e in osm if e['type'] == 'way' and e.get('tags', {}).get('highway') in W and e['tags'].get('tunnel') == 'yes' for k in (0, -1)}
net = RN.build(big, heads, [q.coords[0] for q in bstop], holes, side, speeds=dict(trunk=16, primary=12.5, secondary=12, tertiary=10.5, residential=8.5, unclassified=8.5, primary_link=9, secondary_link=9, trunk_link=10), wave=(math.sin(GRID_ROT), math.cos(GRID_ROT)))
props['signal'] = []; net['heads'] = []      # one mast per approach: New York hangs them across the junction, the others stand them at the line
for h in net.pop('_heads'):
    done = False
    for c, f, w, n in ((h['far'], h['near']) if NYC else (h['near'], h['far'])):
        for back in (0, 1.5, 3, -1.5, 5, -3):
            for o in np.arange(n*1.55+.6, n*1.55+9, .5):
                o_ = o*side; x, y_ = c[0]+f[1]*o_+f[0]*(back if NYC else -back), c[1]-f[0]*o_+f[1]*(back if NYC else -back); q = Point(x, y_)
                if Rp.contains(q) or roadway.distance(q) < .35: continue
                if len(btree.query(q, 'dwithin', .3)): break
                f0 = h['near'][1]; props['signal'].append((x, .16, -y_, math.atan2(f0[1], f0[0]), 1, 1, 1)); net['heads'].append([round(x, 2), round(-y_, 2), round(math.atan2(f0[1], f0[0]), 3), h['j'], h['ph'], round(o-n*1.55/2, 1)]); done = True; break
            if done: break
        if done: break
print('traffic lights', len(net['heads']))
if len(sys.argv) > 2 and sys.argv[2] == 'net': json.dump(net, open(f'{OUT}/net.json', 'w'), separators=(',', ':')); sys.exit()
if CITY == 'helsinki':       # ploughed snow along the kerbs, with gaps where people cross and trams stop
    k = random.Random(23); gap = STRtree([Point(P(e)) for e in osm if e['type'] == 'node' and e.get('tags', {}).get('highway') in ('crossing', 'traffic_signals')]+bstop+tstop+isec); props['bank'] = []
    for g in polys(R):
        for ring in (g.exterior, *g.interiors):
            q = k.uniform(0, 3)
            while q < ring.length-2:
                c, a, b = [np.array(ring.interpolate(q+d).coords[0]) for d in (0, -1.9, 1.9)]; f = b-a; L = math.hypot(*f); q += 3.7
                if L < 3.7 or k.random() < .10: continue
                f /= L; m = np.array([f[1], -f[0]]); m = m if not Rp.contains(Point(*(c+m*.8))) else -m; p = c+m*.42
                if not ppl.contains(Point(*p)) or len(gap.query(Point(*p), 'dwithin', 5.5)) or len(btree.query(Point(*p), 'dwithin', 1.5)) or near_track((p[0], 0, -p[1]), 1.9) or Rp.contains(Point(*(c+m*2.4))): continue
                z = k.uniform(.75, 1.2); props['bank'].append((p[0], .1, -p[1], math.atan2(f[1], f[0])+(math.pi if k.random() < .5 else 0), 1, z, k.uniform(.8, 1.1)))
    print('banks of snow', len(props['bank']))
seats = SL.terraces(CITY, [(P(e), e['tags'].get('outdoor_seating')) for e in life if e['type'] == 'node' and 'amenity' in e['tags'] and clip.contains(Point(P(e)))], [g for e in life if e['type'] == 'way' and (g := poly_of(e)) is not None and clip.contains(g)], B, btree, roadway, clip.intersection(land),
    lambda p: big[rtree.nearest(Point(p))]['l'].distance(Point(p)), props); props.update(seats)
foot = [LineString([P(g) for g in e['geometry']]) for e in osm if e['type'] == 'way' and e.get('tags', {}).get('highway') in ('footway', 'pedestrian', 'path') and e['tags'].get('footway') not in ('sidewalk', 'crossing') and e['tags'].get('tunnel') != 'yes' and e['tags'].get('area') != 'yes' and num(e['tags'].get('layer'), 0) == 0 and len(e['geometry']) > 1]
props['lamp'] += SL.park_lamps(green, foot, props['tree'], lambda q: pplp.contains(Point(q)) and not len(btree.query(Point(q), 'dwithin', 1)) and not Rp.contains(Point(q)))
props.update(SL.evening(CITY, green, roadway, clip.intersection(land), btree, props, [q for q in wet if q.contains(Point(202, -165))] if CITY == 'dubai' else ()))
for l in CFG['landmark']:       # Liberty Island brings its own trees and lamps, between the fort and the promenade
    if l['model'] != 'libertyisle': continue
    k = random.Random(4); at_ = (l['at'][0], -l['at'][2]); c, s_ = math.cos(l['yaw']), math.sin(l['yaw']); S_ = [isle.local(p, at_, l['yaw']) for p in isle.shore(CFG, at_)]; hs = [Polygon(q).buffer(3) for q, _ in isle.houses(CFG)]
    def put_(K, r, a, z, *q):
        x, n = at_[0]+r*(math.cos(a)*c-math.sin(a)*s_), at_[1]+r*(math.cos(a)*s_+math.sin(a)*c)
        if not any(o.contains(Point(x, n)) for o in hs): props[K].append((x, z, -n, *q))
    for i in range(10):
        a0, a1 = math.tau*i/10+.07, math.tau*(i+1)/10-.07; far_ = max(66, min(isle.radius(S_, a0+(a1-a0)*j/6) for j in range(7))-11)
        for _ in range(int((far_**2-69**2)*.0016)):
            a = k.uniform(a0, a1); r = math.sqrt(k.uniform(70**2, max(71, far_)**2)); put_('tree', r, a, .95, k.uniform(0, 6.28), *([k.uniform(.7, 1.1)]*3))
        put_('lamp', 64.5, math.tau*i/10, .9, k.uniform(0, 6.28), .6, .6, .6); put_('lamp', isle.radius(S_, math.tau*i/10)-4, math.tau*i/10, .9, k.uniform(0, 6.28), .6, .6, .6)
Rw = shapely.prepared.prep(roadway); blocks = [q for q in polys(ppl.difference(roadway)) if q.area > 250]
walks = SL.walks(blocks, solid_, foot, lambda p: pplp.contains(Point(p)) and not Rw.contains(Point(p)))
print({k: len(v) for k, v in props.items()})

# expressway decks: slab, parapets and T piers, in the same concrete as the buildings so they block, shade and collide like them
if decks:
    D = unary_union([d['l'].buffer(d['w']/2, cap_style='flat') for d in decks]).buffer(1.2).buffer(-1.2).intersection(clip).simplify(.15); cc = (150, 146, 140, 200); bb = (MODERN, 90, 90, TRIM)
    edge = D.difference(D.buffer(-.35)); tiles = lambda g: [(q, sink(q.centroid.x, q.centroid.y)) for i in range(-5, 5) for j in range(-5, 5) for q in polys(g.intersection(box(i*CH, j*CH, (i+1)*CH, (j+1)*CH))) if q.area > .05]
    def solid(g, y0, y1):
        for q, S in tiles(g):
            q = shapely.orient_polygons(q); flat(S, q, y1, bb, cc); flat(S, q, y0, bb, cc, -1)
            for ring in [q.exterior, *q.interiors]:
                co = np.asarray(ring.coords)
                for a, b in zip(co[:-1], co[1:]):
                    L = math.hypot(*(b-a))
                    if L > .02: quad(S, a, b, y0, y1, ((b[1]-a[1])/L, 0, (b[0]-a[0])/L), [(0, y0, L, y1), (L, y0, L, y1), (L, y1, L, y1), (0, y1, L, y1)], bb, cc)
    solid(D, DECK-1.9, DECK-.02); solid(edge, DECK-.02, DECK+1.05)
    for q in polys(D.buffer(-.4)):
        x0, y0, x1, y1 = q.bounds
        for i in range(int(x0//CH), int(x1//CH)+1):
            for j in range(int(y0//CH), int(y1//CH)+1):
                for z in polys(q.intersection(box(i*CH, j*CH, (i+1)*CH, (j+1)*CH))):
                    if z.area > .3: flat(gsink((i+.5)*CH, (j+.5)*CH), shapely.orient_polygons(z), DECK, (ASPH, 0, 0, 0), (255, 255, 255, 0))
    piers = []
    for d in decks:
        q = 14.0
        while q < d['l'].length:
            c = d['l'].interpolate(q); q += 32
            if all(c.distance(o) > 20 for o in piers) and clip.contains(c) and not any(B[j]['mn'] < 2 for j in btree.query(c, 'within')): piers.append(c)
        n = d['lanes']
        for k in range(1, n):
            q = 3.0
            while q < d['l'].length - 3:
                c = d['l'].interpolate(q); f = np.subtract(d['l'].interpolate(q+.8).coords[0], d['l'].interpolate(q-.8).coords[0]); f = f/(np.hypot(*f) or 1); o = (k-n/2)*3.2; x, y_ = c.x - f[1]*o, c.y + f[0]*o; q += 12
                a_ = f*1.6; b_ = np.array([-f[1], f[0]])*.07; pts = [np.array([x, y_])+v for v in (-a_-b_, a_-b_, a_+b_, -a_+b_)]
                gsink(x, y_).poly([(p[0], DECK+.025, -p[1]) for p in pts], [0, 1, 2, 0, 2, 3], (0, 1, 0), [(p[0], p[1], 0, 0) for p in pts], (PAINT, 0, 0, 0), (255, 255, 255, 0))
    for c in piers: solid(c.buffer(1.25, quad_segs=3), 0, DECK-1.9); solid(c.buffer(2.6, quad_segs=3), DECK-3.0, DECK-1.9)
    print('expressway', round(D.area), 'm2, piers', len(piers))
    lines = sorted((d['l'] for d in decks if d.get('rail')), key=lambda l: l.length)[-2:]      # the metro: one track each way, on the right
    halts_ = [Point(np.mean([P(g) for g in e['geometry']], axis=0)) for e in osm if e['type'] == 'way' and e.get('tags', {}).get('railway') == 'platform']
    for l in lines:
        q = l.intersection(box(-2050, -2050, 2050, 2050)); q = max(q.geoms, key=lambda g: g.length) if hasattr(q, 'geoms') else q; o = max((m for m in lines if m is not l), key=lambda m: m.length); c, f = SL.at(q, q.length/2, 5); d = np.subtract(o.interpolate(o.project(Point(c))).coords[0], c)
        if d @ np.array([f[1], -f[0]]) > 0: q = q.reverse()
        q = q.simplify(.05); s = sorted({round(q.project(h)) for h in halts_ if q.distance(h) < 14}); s = [v for i, v in enumerate(s) if i == 0 or v - s[i-1] > 100]; transit.append(dict(kind='metro', y=round(DECK+.16, 2), pts=SL.flat(q.coords), stops=s)); print('metro line', round(q.length), 'm, stops', s, 'tracks', round(float(np.hypot(*d)), 1), 'm apart')
        for off in (-.7175, .7175):
            for a, b in zip(*(lambda co: (co[:-1], co[1:]))(np.asarray(q.intersection(clip).offset_curve(off).coords))):
                L = math.hypot(*(b-a)); m = np.array([-(b-a)[1], (b-a)[0]])/max(L, 1e-6)*.036; pts = [a-m, b-m, b+m, a+m]
                if L > .05: gsink(*((a+b)/2)).poly([(p[0], DECK+.15, -p[1]) for p in pts], [0, 1, 2, 0, 2, 3], (0, 1, 0), [(p[0], p[1], 0, 0) for p in pts], (STEEL, 0, 0, 0), (255, 255, 255, 0))
# walls down to the water
if True:
    for g in polys(clip.intersection(land)):
        for ring in [g.exterior, *g.interiors]:
            co = np.asarray(ring.coords)
            for a, b in zip(co[:-1], co[1:]):
                L = math.hypot(*(b-a))
                if L > .05 and max(abs(a[0]), abs(a[1])) < 1779: quad(gsink(*((a+b)/2)), a, b, -2.4, 0, ((b[1]-a[1])/L, 0, (b[0]-a[0])/L), [(0, 0, L, 2), (L, 0, L, 2), (L, 2, L, 2), (0, 2, L, 2)], (CURB, 0, 0, 0), (255, 255, 255, 0))

# ---------------------------------------------------------------- rasters (height, albedo, water)
s = MAP_RES / MAP_SIZE; hi = Image.new('F', (MAP_RES, MAP_RES), 0); co = Image.new('RGB', (MAP_RES//2,)*2, (92, 90, 88)); dh = ImageDraw.Draw(hi); dc = ImageDraw.Draw(co)
px = lambda c, k=1: [((x + MAP_SIZE/2)*s*k, (MAP_SIZE/2 - n)*s*k) for x, n in c]
for g in polys(walk): dc.polygon(px(g.exterior.coords, .5), fill=(140, 134, 126)); [dc.polygon(px(q.coords, .5), fill=(70, 70, 72)) for q in g.interiors]
for g in polys(green): dc.polygon(px(g.exterior.coords, .5), fill=(88, 92, 44))
for g in polys(sand): dc.polygon(px(g.exterior.coords, .5), fill=(168, 140, 104))
for r in sorted(B, key=lambda r: r['h']):
    dh.polygon(px(r['p'].exterior.coords), fill=float(r['h'])); dc.polygon(px(r['p'].exterior.coords, .5), fill=tuple(int(v*(.6 if r['s'] == GLASS else .88)) for v in r['c']))
    for q in r['p'].interiors: dh.polygon(px(q.coords), fill=0.0)
np.asarray(hi, np.float16).tofile(f'{OUT}/height.bin'); co.save(f'{OUT}/albedo.png')

# ---------------------------------------------------------------- write
blob, meta, off = open(f'{OUT}/city.bin', 'wb'), {}, 0
def put(a):
    global off
    b = a.tobytes(); b += b'\0'*(-len(b) % 4); blob.write(b); o = off; off += len(b); return [o, int(a.size)]
def emit(S):
    v = np.array(S.v, np.float32); n = np.zeros((len(v), 4), np.int8); n[:, :3] = np.round(np.array(S.n)*127)
    return dict(pos=put(v), nor=put(n), uv=put(np.array(S.w, np.float32)), bld=put(np.array(S.b, np.uint8)), col=put(np.clip(np.array(S.c), 0, 255).astype(np.uint8)), idx=put(np.array(S.i, np.uint32)),
                min=[float(x) for x in v.min(0)], max=[float(x) for x in v.max(0)])
if props['parked']:       # nobody parks away from the kerb, in a lane, or on top of another car (streets mapped side by side share a middle)
    edge = STRtree([LineString(g.coords[i:i+40]) for q in polys(R) for g in (q.exterior, *q.interiors) for i in range(0, len(g.coords)-1, 39)]); lanes_ = STRtree([LineString([(x, -z) for x, z in (l['p'] if isinstance(l['p'][0], (list, tuple)) else zip(l['p'][::2], l['p'][1::2]))]) for l in net['lanes']]); kept = []; ptree = STRtree([Point(q[0], -q[2]) for q in props['parked']]); out_ = set()
    for i, q in enumerate(props['parked']):
        c = Point(q[0], -q[2]); fx, fn = math.cos(q[3]), math.sin(q[3])
        if not len(edge.query(c, 'dwithin', 1.75)) or len(lanes_.query(c, 'dwithin', 1.95)) or any(j < i and j not in out_ and abs((d := (props['parked'][j][0]-q[0], q[2]-props['parked'][j][2]))[0]*fx+d[1]*fn) < 5.1 and abs(d[1]*fx-d[0]*fn) < 2.1 for j in ptree.query(c, 'dwithin', 5.6)): out_.add(i)
        else: kept.append(q)
    # here and there a delivery van takes the place of two cars
    vr = random.Random(31); ptree = STRtree([Point(q[0], -q[2]) for q in kept]); taken_ = set(); props['delivery'] = []
    for i, q in enumerate(kept):
        if i in taken_ or vr.random() > .055: continue
        fx, fn = math.cos(q[3]), math.sin(q[3]); two = [j for j in ptree.query(Point(q[0], -q[2]), 'dwithin', 7.4) if j != i and j not in taken_ and abs(-(kept[j][2]-q[2])*fx-(kept[j][0]-q[0])*fn) < 1]
        if not two: continue
        side = {}
        for j in two: a = (kept[j][0]-q[0])*fx-(kept[j][2]-q[2])*fn; side.setdefault(a > 0, []).append((abs(a), j, a))
        k_, (d_, j, a) = vr.choice(sorted((k, min(v)) for k, v in side.items())); taken_ |= {i, j}; props['delivery'].append((q[0]+fx*a/2, q[1], q[2]-fn*a/2, q[3], 1, 1, 1))
    kept = [q for i, q in enumerate(kept) if i not in taken_]; print('parked cars', len(kept), 'in the way', len(out_), 'delivery vans', len(props['delivery'])); props['parked'] = kept
import kerbside
KIT_ = dict(nyc='hydrant bin bench postbox subway docks cart escape shed poster', tokyo='bench postbox subway docks vending poster', paris='bin bench postbox subway column poster docks', dubai='hydrant bin bench docks poster', helsinki='bin bench postbox subway column poster docks')[CITY].split()
more, keep_ = kerbside.place(CITY, KIT_, load('shops'), P, R, B, props, lambda q: pplp.contains(Point(q)), ring_runs, None, dict(BRICK=BRICK)); props.update({k: v for k, v in more.items() if v})
if NYC and props.get('delivery'): props['foodtruck'] = props['delivery'][::9]; props['delivery'] = [q for i, q in enumerate(props['delivery']) if i % 9]
import pickle; pickle.dump(dict(B=[dict(p=r['p'], h=r['h'], mn=r['mn'], s=r['s'], c=r['c'], home=bool(r.get('home')), model=bool(r.get('model')), id=r['id'], part=r['part']) for r in B], R=R, keep=keep_), open(f'{OUT}/plan.pkl', 'wb'))      # for scripts/shops.py
meta['buildings'] = [emit(S) for S in sinks.values()]; meta['ground'] = [emit(S) for S in gsinks.values()]; meta['far'] = [emit(far)]; meta['farGround'] = [emit(fl)]
meta['props'] = {k: put(np.array(v, np.float32)) for k, v in props.items()}
meta['traffic'] = [t for t in traffic if t.get('y')]; meta['net'] = net; meta['trains'] = trains; meta['transit'] = transit; meta['walks'] = walks; meta['mapSize'] = MAP_SIZE; meta['mapRes'] = MAP_RES
json.dump(meta, open(f'{OUT}/city.json', 'w'), separators=(',', ':'))
tot = lambda L: (sum(m['pos'][1]//3 for m in L), sum(m['idx'][1]//3 for m in L))
print('buildings v/t', tot(meta['buildings']), 'ground', tot(meta['ground']), 'far', tot(meta['far']), 'MB', off/1e6)
