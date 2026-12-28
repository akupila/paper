"""The street network cars drive on: lanes, junctions, the ways through them, which of those cross, and the phases of the traffic lights. Used by build_city.py; src/roads.ts drives on it.
Works in (x, north) metres, writes (x, z)."""
import math
from collections import defaultdict
import numpy as np
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

LW = 3.1; NEAR = 2.35       # lane width; two ways through a junction closer than this can't be used together
def unit(v): v = np.asarray(v, float); return v/(np.hypot(*v) or 1)
def heading(l, s, e=2.0): return unit(np.subtract(l.interpolate(min(l.length, s+e)).coords[0], l.interpolate(max(0, s-e)).coords[0]))
def angle(a, b): return math.atan2(a[0]*b[1]-a[1]*b[0], a[0]*b[0]+a[1]*b[1])

def split_ways(roads, edge):
    """Pieces of street between shared points. Streets that cross without a shared point get one."""
    clip = box(-edge, -edge, edge, edge); L = []
    for r in roads:
        g = r['l'].intersection(clip)
        for l in ([g] if g.geom_type == 'LineString' else getattr(g, 'geoms', [])):
            if l.geom_type == 'LineString' and l.length > 1: L.append((dict(r), [tuple(np.round(c, 1)) for c in l.coords]))
    lines = [LineString(c) for _, c in L]; tree = STRtree(lines); extra = defaultdict(set)
    for i, l in enumerate(lines):
        for j in tree.query(l, 'crosses'):
            if j <= i: continue
            x = l.intersection(lines[j])
            for p in ([x] if x.geom_type == 'Point' else [q for q in getattr(x, 'geoms', []) if q.geom_type == 'Point']):
                k = tuple(np.round(p.coords[0], 1))
                for m in (i, j):
                    if k not in L[m][1]: extra[m].add(k)
    for m, ks in extra.items():
        r, co = L[m]
        for k in ks:
            d = [LineString(co[i:i+2]).distance(Point(k)) if co[i] != co[i+1] else 1e9 for i in range(len(co)-1)]; co.insert(int(np.argmin(d))+1, k)
    use = defaultdict(int)
    for _, co in L:
        for i, c in enumerate(co): use[c] += 1 if 0 < i < len(co)-1 else 2
    out = []
    for r, co in L:
        a = 0
        for i in range(1, len(co)):
            if i == len(co)-1 or use[co[i]] > 1:
                p = co[a:i+1]; a = i
                if LineString(p).length > .3: out.append(dict(p=p, w=r['w'], one=r['one'], n=r['lanes'] or (3 if r['w'] > 14 else 1), hw=r['hw']))
    return out

def build(roads, signals, buses, tunnels, side=1, edge=1776, speeds=None, wave=(0, 1)):
    speeds = speeds or {}; E = split_ways(roads, edge); at = lambda c: max(abs(c[0]), abs(c[1])) > edge-1.5; seen = set(); U = []
    for e in E:       # the same piece mapped twice
        k = frozenset((e['p'][0], e['p'][-1], round(LineString(e['p']).length)))
        if k not in seen and e['p'][0] != e['p'][-1]: seen.add(k); U.append(e)
        elif e['p'][0] == e['p'][-1] and len(e['p']) > 3: m = len(e['p'])//2; U += [dict(e, p=e['p'][:m+1]), dict(e, p=e['p'][m:])]
    E = U
    # --- join pieces that just continue, so that a link runs from junction to junction
    ends = defaultdict(list)
    for e in E: ends[e['p'][0]].append(e); ends[e['p'][-1]].append(e)
    same = lambda a, b: a['one'] == b['one'] and a['n'] == b['n'] and abs(a['w']-b['w']) < 2.5
    for c in list(ends):
        v = ends[c]
        if len(v) != 2 or v[0] is v[1] or not same(*v): continue
        a, b = v
        if a['p'][-1] != c:
            if b['p'][-1] == c and a['one']: a, b = b, a
            elif a['one']: continue
            else: a['p'] = a['p'][::-1]
        if b['p'][0] != c:
            if b['one']: continue
            b['p'] = b['p'][::-1]
        if a['p'][-1] != c or b['p'][0] != c or a['p'][0] == b['p'][-1]: continue
        a['p'] = a['p']+b['p'][1:]; b['dead'] = True; f = b['p'][-1]; ends[f] = [a if x is b else x for x in ends[f]]; ends[c] = []
    E = [e for e in E if not e.get('dead')]
    # --- junctions: points where links meet, and those only a few steps apart taken together
    N = sorted({c for e in E for c in (e['p'][0], e['p'][-1])}); up = {c: c for c in N}
    def find(c):
        while up[c] != c: up[c] = up[up[c]]; c = up[c]
        return c
    members = {c: [c] for c in N}; deg = defaultdict(int)
    for e in E: deg[e['p'][0]] += 1; deg[e['p'][-1]] += 1
    def join(a, b, wide=52):
        a, b = find(a), find(b)
        if a == b: return True
        m = members[a]+members[b]
        if max(math.dist(p, q) for p in m for q in m) > wide: return False
        up[b] = a; members[a] = m; return True
    for e in sorted(E, key=lambda e: LineString(e['p']).length):
        a, b = e['p'][0], e['p'][-1]; L = LineString(e['p']).length
        if at(a) or at(b): continue
        if L < (20 if deg[a] > 2 and deg[b] > 2 else 9): join(a, b)
    for attempt in range(9):
        J = defaultdict(list); inner = defaultdict(list)
        for e in E:
            a, b = find(e['p'][0]), find(e['p'][-1]); l = LineString(e['p'])
            if a == b and l.length < 90: inner[a].append(e); continue
            J[a].append((e, 0)); J[b].append((e, 1))
        # how far each arm stays back from the middle: beyond the other arms' roadways, and the zebra crossing where there are lights
        trim = {}; sigt = STRtree([Point(p) for p in signals]); lights = {}
        for c, arms in J.items():
            hull = unary_union([Point(q) for q in members[c]]).convex_hull
            lights[c] = len(arms) > 2 and len(sigt.query(hull, 'dwithin', 24)) > 0
            for e, k in arms:
                l = LineString(e['p'][::-1] if k else e['p']); others = [LineString(o['p']).buffer(o['w']/2-.4, cap_style='flat') for o, _ in arms if o is not e]+[LineString(o['p']).buffer(o['w']/2-.4, cap_style='flat') for o in inner[c]]
                if len(arms) == 2 and not inner[c]: trim[id(e), k] = 5. ; continue
                if len(arms) < 2: trim[id(e), k] = 0. if at(l.coords[0]) else 1.; continue
                g = unary_union(others) if others else None; s = 0; far = 0
                while s < 34 and s < l.length:
                    if g is not None and g.distance(l.interpolate(s)) < e['w']*.22: far = s
                    s += 1
                trim[id(e), k] = min(far+(6.2 if lights[c] else 3.0), 36)
        short = [e for e in E if find(e['p'][0]) != find(e['p'][-1]) and LineString(e['p']).length-trim[id(e), 0]-trim[id(e), 1] < 13]; moved = False
        for e in short:
            if not at(e['p'][0]) and not at(e['p'][-1]) and join(e['p'][0], e['p'][-1], 90): moved = True
        if not moved: break
    # --- lanes, one line each, counted from the kerb
    lanes = []; into = defaultdict(list); outof = defaultdict(list); links = []
    for e in E:
        a, b = find(e['p'][0]), find(e['p'][-1]); l0 = LineString(e['p'])
        if a == b and l0.length < 90: continue
        t0, t1 = trim[id(e), 0], trim[id(e), 1]
        keep = min(12, l0.length*.6)
        if l0.length-t0-t1 < keep: f = (l0.length-keep)/(t0+t1); t0 *= f; t1 *= f
        for rev in ([False] if e['one'] else [False, True]):
            l = LineString(e['p'][::-1]) if rev else l0; s0, s1 = (t1, t0) if rev else (t0, t1); n = max(1, e['n'] if e['one'] else e['n']//2); ids = []; li = len(links)
            q = [s0]+[s for s in (l.project(Point(c)) for c in l.simplify(.12).coords) if s0+1.5 < s < l.length-s1-1.5]+[l.length-s1]
            for k in range(n):
                off = ((n-1)/2-k)*LW if e['one'] else (n-1-k+.5)*max(LW, 3.0); off *= side; pts = []
                for s in q:
                    c = np.array(l.interpolate(s).coords[0]); f = heading(l, s); pts.append(c+np.array([f[1], -f[0]])*off)
                ids.append(len(lanes)); lanes.append(dict(p=pts, link=li, k=k, hw=e['hw'], w=e['w'], e=e, rev=rev, one=e['one'], bus=[], edge=at(l.coords[-1]), src=at(l.coords[0]), tun=tuple(l.coords[-1]) in tunnels, tin=tuple(l.coords[0]) in tunnels))
            na, nb = (b, a) if rev else (a, b); links.append(dict(lanes=ids, a=na, b=nb, first=l.coords[0], last=l.coords[-1], e=e, w=e['w'], din=heading(l, l.length-s1), dout=heading(l, s0))); into[nb].append(li); outof[na].append(li)
    # --- streets mapped so close to each other that their lanes would run into one another: the smaller one gives up those lanes
    fine = [LineString(q['p']) for q in lanes]; lt = STRtree(fine); gone = set()
    for i in sorted(range(len(lanes)), key=lambda i: (len(links[lanes[i]['link']]['lanes']), lanes[i]['w'], fine[i].length)):
        for j in lt.query(fine[i], 'dwithin', 1.9):
            if j in gone or lanes[j]['link'] == lanes[i]['link']: continue
            if fine[i].intersection(fine[j].buffer(1.9)).length > min(14, fine[i].length*.7): gone.add(i); break
    for i in gone: links[lanes[i]['link']]['lanes'].remove(i)
    print('lanes left out for lying on top of others', len(gone))
    for li, q in enumerate(links):
        if q['lanes']: continue
        into[q['b']].remove(li); outof[q['a']].remove(li)
    for q in links:
        for k, i in enumerate(q['lanes']): lanes[i]['k'] = k
    # --- ways through each junction
    moves = []; juncs = []
    for c in sorted(set(into) | set(outof)):
        nxt = defaultdict(set)
        for e in inner.get(c, []):
            nxt[e['p'][0]].add(e['p'][-1])
            if not e['one']: nxt[e['p'][-1]].add(e['p'][0])
        def reach(p):
            S = {p}; st = [p]
            while st:
                for q in nxt[st.pop()]:
                    if q not in S: S.add(q); st.append(q)
            return S
        J = []; bent = len(members[c]) > 1
        for i in into[c]:
            A = links[i]; ok = reach(A['last']); opts = []
            for o in outof[c]:
                B = links[o]
                if B['e'] is A['e'] or bent and B['first'] not in ok: continue
                th = angle(A['din'], B['dout'])*side      # positive to the far side of the road, negative to the kerb
                if abs(th) > 2.65: continue
                opts.append((o, th))
            if not opts:       # nothing legal: turn round if the street goes both ways
                opts = [(o, 3.0) for o in outof[c] if links[o]['e'] is A['e'] and not (at(A['last']) or A['last'] in tunnels)]
            na = len(A['lanes'])
            for o, th in opts:
                B = links[o]; nb = len(B['lanes']); straight = abs(th) < .62 or abs(th) == min(abs(x) for _, x in opts) and abs(th) < 1.0
                if straight: pairs = [(k, min(k, nb-1)) for k in range(na)] if na <= nb else [(k, round(k*(nb-1)/(na-1))) for k in range(na)]
                elif th < 0: pairs = [(0, 0)]+([(1, 1)] if na > 3 and nb > 1 else [])
                else: pairs = [(na-1, nb-1)]+([(na-2, nb-2)] if na > 3 and nb > 1 else [])
                for k, m in pairs: J.append([A['lanes'][k], B['lanes'][m], 0 if straight else (1 if th < 0 else 2) if abs(th) < 2.9 else 3])
            have = {m[0] for m in J}; targets = [links[o] for o, _ in opts]
            for k, ln in enumerate(A['lanes']):       # a lane that leads nowhere follows its neighbour
                if ln not in have and opts:
                    o, th = min(opts, key=lambda q: abs(q[1])); B = links[o]; J.append([ln, B['lanes'][min(k, len(B['lanes'])-1)], 0 if abs(th) < .62 else 1 if th < 0 else 2])
        if not J: continue
        ji = len(juncs); ms = []
        for a, b, kind in J:
            P0, P3 = lanes[a]['p'][-1], lanes[b]['p'][0]; d0 = unit(lanes[a]['p'][-1]-lanes[a]['p'][-2]); d3 = unit(lanes[b]['p'][1]-lanes[b]['p'][0]); D = float(np.hypot(*(P3-P0)))
            if D < .5: continue
            k = D*(.36 if kind == 0 else .42) if kind < 3 else max(6, D); n = max(3, int(D/1.6)+1); t = np.linspace(0, 1, n)[:, None]; C = (1-t)**3*P0+3*(1-t)**2*t*(P0+d0*k)+3*(1-t)*t*t*(P3-d3*k)+t**3*P3
            ms.append(len(moves)); moves.append(dict(a=a, b=b, kind=kind, p=C, j=ji))
        # what can't be used at the same time
        fine = [LineString(moves[m]['p']) for m in ms]; hot = {m: set() for m in ms}; hard = defaultdict(int)
        for x in range(len(ms)):
            for y in range(x):
                a, b = moves[ms[x]], moves[ms[y]]
                if a['a'] == b['a']: continue
                if a['b'] == b['b'] or fine[x].distance(fine[y]) < NEAR:
                    if lanes[a['a']]['link'] == lanes[b['a']]['link'] and a['b'] != b['b'] and not fine[x].crosses(fine[y]): continue
                    hot[ms[x]].add(ms[y]); hot[ms[y]].add(ms[x])
                    if a['kind'] < 2 and b['kind'] < 2 and not (a['kind'] == 1 and b['kind'] == 1): hard[frozenset((lanes[a['a']]['link'], lanes[b['a']]['link']))] += 1
        for m in ms: moves[m]['hot'] = sorted(hot[m])
        ins = sorted({lanes[moves[m]['a']]['link'] for m in ms}, key=lambda i: -links[i]['w']); lit = bool(lights.get(c)) and len(hard) > 0; phase = {}
        for i in ins:       # approaches that don't cross share a green
            opp = lambda j: abs(math.sin(angle(links[i]['din'], links[j]['din']))) < .64
            for ph in range(9):
                if all(not hard[frozenset((i, j))] and opp(j) for j, q in phase.items() if q == ph): phase[i] = ph; break
        while lit and len(set(phase.values())) > 4: phase = {i: min(q, 3) for i, q in phase.items()}
        ctr = np.mean(members[c], 0); wide = [0.]*(max(phase.values())+1)
        for i, q in phase.items(): wide[q] = max(wide[q], links[i]['w'])
        juncs.append(dict(x=ctr[0], n=ctr[1], lit=lit, share=[round(w/sum(wide), 3) for w in wide] if lit else [], moves=ms))
        for m in ms: i = lanes[moves[m]['a']]['link']; moves[m]['ph'] = phase[i]; moves[m]['prio'] = round(links[i]['w']+(3 if moves[m]['kind'] == 0 else 0), 1)
    # --- leave out streets one can't get out of again
    alive = set(range(len(lanes)))-gone; nexts = defaultdict(list)
    for m in moves: nexts[m['a']].append(m['b'])
    while True:
        bad = [i for i in alive if not (lanes[i]['edge'] or lanes[i]['tun']) and not any(b in alive for b in nexts[i])]
        if not bad: break
        alive -= set(bad)
    mi = {}; li = {i: k for k, i in enumerate(sorted(alive))}
    for i, m in enumerate(moves):
        if m['a'] in alive and m['b'] in alive: mi[i] = len(mi)
    fed = {moves[i]['b'] for i in mi}
    # --- buses pull in on the lane at the kerb
    bt = STRtree([Point(b) for b in buses]) if len(buses) else None
    for i in alive:
        q = lanes[i]
        if q['k'] or bt is None: continue
        l = LineString(q['p'])
        for b in bt.query(l, 'dwithin', 9):
            s = l.project(Point(buses[b])); f = heading(l, s) if l.length > 1 else (1, 0); d = float((np.array(buses[b])-l.interpolate(s).coords[0])@np.array([f[1], -f[0]]))*side
            if 16 < s < l.length-9 and d > 0 and all(abs(s-x) > 40 for x in q['bus']): q['bus'].append(round(s, 1))
        q['bus'].sort()
    flat = lambda P: [v for x, n in P for v in (round(float(x), 2), round(float(-n), 2))]
    rl = defaultdict(list); twin = defaultdict(list)
    for i in sorted(alive): rl[lanes[i]['link']].append(li[i]); twin[id(lanes[i]['e']), lanes[i]['rev']].append(li[i])
    out = dict(lanes=[dict(p=flat(lanes[i]['p']), k=lanes[i]['k'], l=lanes[i]['link'], w=round(lanes[i]['w'], 1), v=speeds.get(lanes[i]['hw'], 11.5), **(dict(one=1) if lanes[i]['one'] else {}), **(dict(bus=lanes[i]['bus']) if lanes[i]['bus'] else {}), **(dict(end=1) if lanes[i]['edge'] or lanes[i]['tun'] else {}), **(dict(src=1) if lanes[i]['src'] or lanes[i]['tin'] else {}), rev=(twin[id(lanes[i]['e']), not lanes[i]['rev']] or [-1])[-1]) for i in sorted(alive)],
               moves=[dict(a=li[moves[i]['a']], b=li[moves[i]['b']], t=moves[i]['kind'], j=moves[i]['j'], ph=moves[i]['ph'], pr=moves[i]['prio'], hot=[mi[h] for h in moves[i]['hot'] if h in mi]) for i in mi],
               juncs=[dict(x=round(float(j['x']), 1), z=round(float(-j['n']), 1), **(dict(share=j['share'], at=round(float(j['x']*wave[0]+j['n']*wave[1])/11.5, 1)) if j['lit'] else {})) for j in juncs])
    # where the lights stand: at the kerb by the line where cars stop, and across the junction
    hd = []; seen = set()
    for i in mi:
        m = moves[i]; a = lanes[m['a']]; j = juncs[m['j']]
        if not j['lit'] or m['kind'] or (a['link'], m['j']) in seen or not links[a['link']]['lanes'] or a['link'] not in rl: continue
        A = links[a['link']]; seen.add((a['link'], m['j'])); ends_ = [lanes[k]['p'][-1] for k in A['lanes']]; B = links[lanes[m['b']]['link']]; far = [lanes[k]['p'][0] for k in B['lanes'] if k in alive]
        hd.append(dict(near=[np.mean(ends_, 0), A['din'], A['w'], max(len(ends_), 1)], far=[np.mean(far, 0), B['dout'], B['w'], len(far)], one=lanes[m['a']]['one'], j=m['j'], ph=m['ph']))
    out['_heads'] = hd
    q = np.array([LineString(lanes[i]['p']).length for i in alive]); print('lanes shorter than 6, 10, 15 m:', [(q < v).sum() for v in (6, 10, 15)])
    n = len(out['lanes']); print(f"streets: {len(E)} links, {n} lanes ({len(lanes)-n} dead ends left out), {sum(LineString(lanes[i]['p']).length for i in alive)/1000:.0f} km, {len(out['moves'])} ways through {len(juncs)} junctions, {sum(j['lit'] for j in juncs)} with lights, phases {sorted(defaultdict(int, {k: sum(len(j['share']) == k for j in juncs) for k in range(1, 6)}).items())}, entries {sum(1 for l in out['lanes'] if l.get('src'))} exits {sum(1 for l in out['lanes'] if l.get('end'))}")
    return out
