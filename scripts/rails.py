"""Train routes: from the end of every platform track at a terminus through the switches to the edge of the map, from the OpenStreetMap rails. Used by build_city.py."""
import heapq, math
import numpy as np
from shapely.geometry import LineString, Point
from shapely.ops import unary_union

STEP = 4.0
def turn(a, b, c):
    d = math.atan2(c[1]-b[1], c[0]-b[0])-math.atan2(b[1]-a[1], b[0]-a[0]); return abs((d+math.pi) % (2*math.pi)-math.pi)

def routes(rails, starts, goal, buildings, platforms):
    """rails: coordinate lists that share their joints; starts: name -> end of the track; goal: whether a point counts as having left the map.
    Gives per track the line from the buffer stop outwards in steps of STEP, where it comes out from under the buildings (`clear`), how long the platform is, and how far along each other track comes into its way (`meets`)."""
    nb = {}
    for q in rails:
        q = [(round(x, 1), round(y, 1)) for x, y in q]
        for a, b in zip(q, q[1:]):
            if a != b: nb.setdefault(a, set()).add(b); nb.setdefault(b, set()).add(a)
    out = []
    for name, s in starts.items():
        s = min(nb, key=lambda p: math.dist(p, s)); Q = [(0, s, p, ()) for p in nb[s]]; heapq.heapify(Q); best = {}; got = None
        while Q:
            L, a, b, tail = heapq.heappop(Q)
            if (a, b) in best: continue
            best[a, b] = tail; tail = (a, tail)
            if goal(b): got = (b, tail); break
            for c in nb[b]:
                t = turn(a, b, c)
                if t < .35: heapq.heappush(Q, (L+math.dist(a, b)*(1+t*6), b, c, tail))
        if not got: print('no way out from track', name); continue
        P = []
        while got: P.append(got[0]); got = got[1]
        l = LineString(P[::-1]); n = int(l.length//STEP); q = np.array([l.interpolate(i*STEP).coords[0] for i in range(n+1)])
        pad = np.vstack([2*q[0]-q[1:9][::-1], q, 2*q[-1]-q[-9:-1][::-1]]); w = np.exp(-np.arange(-8, 9)**2/8); w /= w.sum()       # easing in and out of the curves
        q = np.stack([np.convolve(pad[:, k], w, 'valid') for k in (0, 1)], 1); out.append(dict(name=name, pts=q, line=LineString(q)))
    for r in out:
        inside = [i for i, p in enumerate(r['pts'][:60]) if buildings.distance(Point(p)) < 1.9]; r['clear'] = (max(inside)+1)*STEP+2 if inside else 3.0
        near = [i for i, p in enumerate(r['pts']) if platforms.distance(Point(p)) < 3.2]; r['platform'] = max(near)*STEP if near else 120.0
        r['meets'] = {}
        for o in out:
            if o is r: continue
            hit = [i for i, p in enumerate(r['pts']) if o['line'].distance(Point(p)) < 3.7]
            if hit: r['meets'][o['name']] = hit[0]*STEP
    return out
