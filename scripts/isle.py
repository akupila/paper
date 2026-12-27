"""Liberty Island as surveyed (data/raw/nyc/statue.json and coast.json): its shore and small buildings, around the statue. Shared by build_city.py and monuments.py."""
import json, math, os
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
def project(cfg): k = 111320*math.cos(math.radians(cfg['lat'])); return lambda g: ((g['lon']-cfg['lon'])*k, (g['lat']-cfg['lat'])*110950)
def load(n): return json.load(open(f'{ROOT}/data/raw/nyc/{n}.json'))['elements']
def shore(cfg, at, reach=420):
    """The closed coastline around `at` (x, north), counter-clockwise."""
    P = project(cfg); E = [[P(g) for g in e['geometry']] for e in load('coast') if e.get('tags', {}).get('natural') == 'coastline']; E = [q for q in E if len(q) > 1 and math.dist(q[len(q)//2], at) < reach]; ring = E.pop(0)
    while math.dist(ring[0], ring[-1]) > .5:
        i = next(i for i, q in enumerate(E) if math.dist(q[0], ring[-1]) < .5 or math.dist(q[-1], ring[-1]) < .5); q = E.pop(i); ring += (q if math.dist(q[0], ring[-1]) < .5 else q[::-1])[1:]
    ring = ring[:-1]; out = [p for i, p in enumerate(ring) if math.dist(p, ring[i-1]) > 3]; a = sum(p[0]*q[1]-q[0]*p[1] for p, q in zip(out, out[1:]+out[:1])); return out if a > 0 else out[::-1]
def houses(cfg):
    """Everything on the island but the monument: (outline, height)."""
    P = project(cfg); out = []
    for e in load('statue'):
        t = e.get('tags', {}); h = float(t.get('height', 0) or 0)
        if e['type'] == 'way' and ('building' in t or 'building:part' in t) and 2.5 < h < 16 and e['id'] not in (32965412, 229651143, 229651147): out.append(([P(g) for g in e['geometry']][:-1], h))
    return out
def local(p, at, yaw): c, s = math.cos(yaw), math.sin(yaw); x, y = p[0]-at[0], p[1]-at[1]; return (x*c+y*s, y*c-x*s)
def radius(S, a):
    """How far the shore is from the statue in direction `a`; the island can be seen whole from where she stands."""
    d = (math.cos(a), math.sin(a)); best = 0
    for p, q in zip(S, S[1:]+S[:1]):
        ex, ey = q[0]-p[0], q[1]-p[1]; den = d[0]*ey-d[1]*ex
        if abs(den) < 1e-9: continue
        t = (p[0]*ey-p[1]*ex)/den; u = (p[0]*d[1]-p[1]*d[0])/den
        if t > 0 and 0 <= u <= 1: best = max(best, t)
    return best
