# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy==2.*"]
# ///
"""Where the boats go: the mapped ferry lines and the river, smoothed, as public/world/<city>/boats.json. usage: uv run scripts/waterways.py <city>"""
import json, math, sys
import numpy as np
CITY = sys.argv[1]; CFG = json.load(open('cities.json'))[CITY]; KX, KY = 111320*math.cos(math.radians(CFG['lat'])), 110950; EDGE = 3300
# line on the map: (kind of boat, how many, metres apart from the line, metres per second, does it turn round at the ends)
PLAN = dict(
    nyc={29185504: ('siferry', 2, 0, 8, False), 37860421: ('tug', 1, 0, 4, True), 207411163: ('nyferry', 1, 8, 11, True), 285578513: ('taxi', 1, 6, 8, True), 285585246: ('nyferry', 1, 8, 11, True), 718436925: ('taxi', 1, 6, 8, True), 894440577: ('nyferry', 1, 8, 12, True), 1082108758: ('nyferry', 1, 5, 9, True), 941482366: ('nyferry', 1, 14, 12, True), 1082108755: ('taxi', 1, 10, 9, True), 459202666: ('tug', 1, 60, 5, True), 978417772: ('nyferry', 1, 10, 12, True), 894440578: ('taxi', 1, 6, 8, True)},
    tokyo={905003475: ('yakata', 2, 5, 3, True), 905018176: ('yakata', 2, 8, 3, True), 1286900865: ('waterbus', 1, 5, 6, True), 905041631: ('yakata', 2, 8, 3, True), 202529533: ('waterbus', 1, 10, 9, True), 905252387: ('waterbus', 1, 9, 6, True)},
    paris={99555155: ('mouche', 3, 13, 4.2, True), 150372229: ('batobus', 1, 10, 4.6, True), 1228850165: ('batobus', 2, 4, 4.8, True), 1228850164: ('mouche', 1, 3, 3.6, True)},
    dubai={364038277: ('dhow', 3, 9, 2.6, True), 819231092: ('abra', 2, 5, 4, True), 819233631: ('abra', 1, 5, 4, True), 819234386: ('abra', 1, 5, 4, True)},
    helsinki={26317836: ('harbour', 1, 6, 5, True), 123403659: ('suokki', 2, 7, 5.5, False), 520940480: ('harbour', 1, 7, 5, True), 1164836114: ('harbour', 1, 6, 5, True), 1273150422: ('harbour', 1, 5, 4, True), 1514825060: ('motor', 1, 6, 4, True), 1517730156: ('motor', 1, 6, 4, True), 1517730159: ('motor', 1, 6, 4, True), 1517797437: ('motor', 1, 6, 4, True)})[CITY]
def smooth(P, step=9.):
    P = np.array(P, float)
    for _ in range(3): P = np.vstack([P[:1], np.stack([P[:-1]*.75+P[1:]*.25, P[:-1]*.25+P[1:]*.75], 1).reshape(-1, 2), P[-1:]])
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; n = max(2, int(d[-1]/step)); s = np.linspace(0, d[-1], n); return np.stack([np.interp(s, d, P[:, 0]), np.interp(s, d, P[:, 1])], 1)
out = []
for e in json.load(open(f'data/raw/{CITY}/boats.json'))['elements']:
    if e['id'] not in PLAN: continue
    kind, n, off, v, turn = PLAN[e['id']]; P = [((g['lon']-CFG['lon'])*KX, (g['lat']-CFG['lat'])*KY) for g in e['geometry']]
    P = [p for a, b in zip(P, P[1:]) for p in [tuple(np.array(a)+(np.array(b)-np.array(a))*f) for f in np.linspace(0, 1, max(2, int(math.dist(a, b)/60)), endpoint=False)]]+[P[-1]]; runs, cur = [], []
    for p in P:
        if max(map(abs, p)) < EDGE: cur.append(p)
        elif cur: runs.append(cur); cur = []
    if cur: runs.append(cur)
    q = max(runs, key=len, default=[])
    if len(q) < 3: continue
    q = smooth(q); pier = [bool(max(abs(q[i])) < EDGE-90) for i in (0, -1)]; out.append(dict(kind=kind, n=n, off=off, v=v, turn=turn, pier=pier, pts=[round(float(c), 1) for x, y in q for c in (x, -y)]))
json.dump(out, open(f'public/world/{CITY}/boats.json', 'w'), separators=(',', ':')); print(CITY, 'boat lines', [(o['kind'], o['n'], len(o['pts'])//2*9) for o in out])
