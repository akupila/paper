# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy==2.*", "scipy", "shapely>=2.1", "pillow>=11.3", "arabic-reshaper", "python-bidi", "fonttools"]
# ///
"""Puts the shops, cafes, banks and hotels that OpenStreetMap knows onto the walls where they are, with their names over the door. Run after build_city.py: uv run scripts/shops.py <city>
Writes public/world/<city>/shops.json and public/world/<city>/signs.webp, one distance field per name. The lettering is set in free fonts and each company's colours; no logo artwork is used."""
import json, math, os, pickle, random, re, sys
import numpy as np
from scipy import ndimage as nd
from shapely.geometry import LineString, Point
from shapely.strtree import STRtree
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
import arabic_reshaper
from bidi.algorithm import get_display
CITY = sys.argv[1]; CFG = json.load(open('cities.json'))[CITY]; LAT0, LON0 = CFG['lat'], CFG['lon']; KX, KY = 111320*math.cos(math.radians(LAT0)), 110950
plan = pickle.load(open(f'data/world/{CITY}/plan.pkl', 'rb')); B, R = plan['B'], plan['R']; FAR = 1650
# ---------------------------------------------------------------- what a company looks like: ground, lettering, font, kind of sign (box: lit from inside, face: painted board, bare: letters only)
W_, K_ = (250, 250, 248), (18, 18, 20)
BRAND = {
    'Starbucks|スターバックス|ستاربكس': ((0, 98, 65), W_, 'mont', 'face'), "McDonald's|マクドナルド|ماكدونالدز": ((200, 16, 24), (255, 199, 24), 'fred', 'box'), 'Subway': ((0, 122, 58), (255, 204, 10), 'arch', 'box'), "Dunkin'|دانكن": (W_, (240, 100, 20), 'fred', 'box'), 'Duane Reade': ((0, 60, 130), W_, 'work', 'box'),
    'Chase': (W_, (17, 85, 165), 'mont', 'box'), 'Bank of America': ((1, 33, 105), W_, 'work', 'box'), 'Chipotle': ((70, 22, 12), W_, 'slab', 'face'), 'Citibank|Citi': ((0, 60, 130), W_, 'work', 'box'), 'CVS Pharmacy|CVS': (W_, (204, 0, 0), 'arch', 'box'), 'TD Bank': ((0, 135, 62), W_, 'mont', 'box'), 'T-Mobile': ((226, 0, 116), W_, 'mont', 'box'), '7-Eleven|7-ELEVEN|セブン-イレブン|セブンイレブン': (W_, (0, 126, 62), 'arch', 'konbini'),
    'Joe & The Juice': ((236, 150, 170), K_, 'osw', 'face'), 'Pret A Manger': ((120, 20, 44), W_, 'work', 'face'), 'United States Post Office|United States Postal Service|USPS': ((0, 48, 120), W_, 'arch', 'face'), 'Sweetgreen|sweetgreen': ((20, 60, 40), W_, 'work', 'bare'), 'Van Leeuwen Ice Cream': ((250, 220, 120), K_, 'mont', 'face'), 'Burger King': ((236, 100, 20), W_, 'fred', 'box'), 'Le Pain Quotidien': ((70, 46, 30), W_, 'play', 'face'), 'FedEx Office': ((77, 20, 140), W_, 'mont', 'box'), 'The UPS Store': ((66, 33, 11), (255, 181, 0), 'work', 'box'),
    'Verizon': (K_, W_, 'mont', 'box'), 'Whole Foods Market': ((0, 70, 50), W_, 'work', 'face'), 'J.Crew': (K_, W_, 'play', 'bare'), 'Shake Shack': (K_, (120, 200, 60), 'jose', 'bare'), 'AT&T': (W_, (0, 159, 219), 'mont', 'box'), 'Popeyes': ((240, 110, 20), W_, 'fred', 'box'), 'Blue Bottle Coffee': (W_, (0, 160, 210), 'jose', 'bare'), 'KFC': ((190, 10, 30), W_, 'arch', 'box'), "Trader Joe's": ((170, 20, 30), W_, 'slab', 'face'), 'Target': ((204, 0, 0), W_, 'mont', 'box'), 'Best Buy': ((0, 70, 190), (255, 230, 0), 'arch', 'box'), 'Apple|Apple Store': ((200, 200, 202), W_, 'work', 'bare'), 'Walgreens': ((225, 24, 40), W_, 'paci', 'box'),
    'FamilyMart|ファミリーマート': (W_, (0, 140, 200), 'mont', 'famima'), 'LAWSON|ローソン': ((0, 104, 183), W_, 'mont', 'box'), 'NATURAL LAWSON|ナチュラルローソン': ((140, 30, 50), W_, 'mont', 'box'), 'タリーズコーヒー|TULLY\'S COFFEE': ((20, 60, 40), W_, 'jp', 'face'), 'ドトール|ドトールコーヒーショップ': ((40, 26, 18), (250, 200, 40), 'jp', 'box'), 'エクセルシオール カフェ': ((20, 40, 90), W_, 'jp', 'face'), 'みずほ銀行': ((10, 30, 120), W_, 'jp', 'box'), '三井住友銀行': ((0, 80, 50), W_, 'jp', 'box'), '三菱UFJ銀行': ((230, 0, 20), W_, 'jp', 'box'), '吉野家': ((240, 110, 0), W_, 'jp', 'box'), 'すき家': ((220, 20, 30), W_, 'jp', 'box'), '松屋': ((250, 190, 0), (200, 20, 30), 'jp', 'box'), 'マツモトキヨシ': ((255, 220, 0), (20, 40, 140), 'jp', 'box'), 'NTT docomo|ドコモショップ': (W_, (204, 0, 40), 'mont', 'box'), 'au|auショップ': ((236, 100, 20), W_, 'mont', 'box'), 'SoftBank|ソフトバンク': (W_, (90, 95, 100), 'mont', 'box'), 'まいばすけっと': ((210, 20, 80), W_, 'jp', 'box'), 'CoCo壱番屋': ((250, 220, 40), (90, 40, 20), 'jp', 'box'), 'TSUTAYA': ((0, 60, 160), (255, 230, 0), 'mont', 'box'), 'ENEOS': ((230, 90, 20), W_, 'mont', 'box'), 'Daily YAMAZAKI|デイリーヤマザキ': ((220, 20, 30), (255, 230, 0), 'jp', 'box'), '日高屋': ((200, 20, 20), W_, 'jp', 'box'), '富士そば|名代 富士そば': (W_, (200, 20, 30), 'jp', 'box'),
    'Franprix': ((238, 114, 3), W_, 'mont', 'box'), 'Carrefour City|Carrefour Express|Carrefour Market': (W_, (0, 90, 170), 'mont', 'box'), 'Nicolas|Maison Nicolas': ((120, 16, 34), (240, 200, 90), 'play', 'face'), 'SG|Société Générale': ((228, 0, 40), W_, 'mont', 'box'), 'LCL': (W_, (30, 60, 140), 'mont', 'box'), 'BNP Paribas': ((0, 145, 90), W_, 'mont', 'box'), 'Picard': ((0, 90, 170), W_, 'mont', 'box'), 'Monoprix': ((226, 0, 26), W_, 'mont', 'box'), 'CIC': ((0, 110, 190), W_, 'mont', 'box'), 'Crédit Agricole': (W_, (0, 130, 120), 'mont', 'box'), 'G20': ((220, 20, 30), W_, 'arch', 'box'), 'La Poste': ((255, 206, 0), (0, 50, 130), 'mont', 'box'), "Caisse d'Épargne": ((210, 20, 40), W_, 'mont', 'box'), 'BRED': ((0, 90, 150), W_, 'mont', 'box'), 'Marionnaud': (W_, (180, 0, 90), 'mont', 'box'), 'Naturalia': ((90, 130, 40), W_, 'work', 'face'), 'Dior': ((236, 234, 230), K_, 'corm', 'bare'), 'Sephora': (K_, W_, 'jose', 'box'), 'Louis Vuitton': ((60, 40, 28), (230, 200, 140), 'jose', 'bare'), 'Chanel|CHANEL': (K_, W_, 'mont', 'bare'), 'Petit Bateau': (W_, (0, 60, 130), 'work', 'face'), 'Eric Kayser': ((60, 40, 30), W_, 'corm', 'face'), 'Avia': ((210, 20, 30), W_, 'mont', 'box'),
    'Spinneys': ((0, 110, 60), W_, 'play', 'box'), 'Emirates NBD': ((0, 60, 130), (255, 190, 0), 'mont', 'box'), 'كاريبو كوفي|Caribou Coffee': ((30, 60, 90), W_, 'slab', 'face'), '% Arabica': (W_, K_, 'work', 'bare'), 'Pizza Hut': ((200, 16, 30), W_, 'lobs', 'box'), 'تيم هورتونز|Tim Hortons': ((190, 10, 30), W_, 'lobs', 'box'), 'Baskin-Robbins': ((240, 90, 160), (30, 60, 160), 'fred', 'box'), 'Zara': (K_, W_, 'play', 'bare'), 'H&M': (W_, (220, 0, 24), 'lobs', 'box'), 'Adidas': (K_, W_, 'mont', 'box'), 'Five Guys': (W_, (200, 16, 30), 'arch', 'box'), 'Krispy Kreme|كرسبي كريم': ((0, 100, 60), W_, 'lobs', 'box'),
    'K-Market|K-Supermarket|K-market': ((240, 100, 0), W_, 'mont', 'box'), 'Alepa': ((226, 0, 34), W_, 'fred', 'box'), 'Alko': ((190, 14, 40), W_, 'mont', 'box'), 'Espresso House': (K_, W_, 'work', 'face'), 'R-Kioski|Ärrä|R-kioski': ((0, 80, 170), (255, 220, 0), 'fred', 'box'), 'Hesburger': ((0, 100, 60), (255, 200, 20), 'fred', 'box'), 'Kotipizza': ((190, 20, 30), W_, 'work', 'box'), 'S-market': ((0, 130, 60), W_, 'mont', 'box'), 'Lidl': ((0, 80, 170), (255, 230, 0), 'arch', 'box'), 'Instrumentarium': ((0, 60, 120), W_, 'mont', 'box'), 'Synsam': (K_, W_, 'mont', 'box'), 'Silmäasema': ((0, 130, 180), W_, 'mont', 'box'), 'Marimekko': (W_, K_, 'work', 'bare'), 'Nordea': ((0, 0, 160), W_, 'mont', 'box'), 'Fazer|Fazer Café': ((0, 40, 110), (230, 190, 90), 'paci', 'face'), 'Stockmann': (W_, (0, 80, 50), 'corm', 'bare'), 'Lindex': ((190, 20, 40), W_, 'mont', 'box'), 'Clas Ohlson': ((0, 60, 130), W_, 'mont', 'box'), 'Neste': ((0, 130, 60), W_, 'mont', 'box'), 'Telia': ((120, 20, 160), W_, 'mont', 'box'), 'DNA': ((230, 0, 126), W_, 'mont', 'box'), 'Elisa': ((0, 90, 200), W_, 'mont', 'box'), 'Suomalainen Kirjakauppa': ((180, 20, 40), W_, 'slab', 'box'), 'Finnkino': (K_, (255, 200, 0), 'mont', 'box'), 'Scandic Hotels|Scandic': (W_, (190, 20, 60), 'work', 'box'),
}
LOOK = {k: v for ks, v in BRAND.items() for k in ks.split('|')}
FONT = {k: (f'data/raw/font/{f}.ttf', v) for k, f, v in (('mont', 'Montserrat', 700), ('osw', 'Oswald', 600), ('play', 'Playfair', 700), ('corm', 'Cormorant', 600), ('paci', 'Pacifico', 0), ('lobs', 'Lobster', 0), ('jose', 'Josefin', 600), ('arch', 'Archivo', 0), ('work', 'WorkSans', 600), ('kufi', 'Kufi', 700), ('fred', 'Fredoka', 600), ('slab', 'Slab', 0), ('jp', 'NotoSansJP', 800))}
CMAP = {k: set(TTFont(p, fontNumber=0).getBestCmap()) for k, (p, _) in FONT.items()}
def font(k, size):
    p, w = FONT[k]; f = ImageFont.truetype(p, size)
    if w:
        ax = f.get_variation_axes(); f.set_variation_by_axes([w if a['name'] in (b'Weight', 'Weight') else a['default'] for a in ax])
    return f
# kinds of room behind the glass, numbered as in scripts/rooms.py
ROOM = dict(cafe=0, restaurant=1, clothes=2, grocery=3, pharmacy=4, bank=5, bakery=6, books=7, tech=8, bar=9, salon=10, hotel=11)
def room(t):
    a, s = t.get('amenity', ''), t.get('shop', ''); q = a or s
    if t.get('tourism'): return 'hotel'
    return {'cafe': 'cafe', 'ice_cream': 'bakery', 'restaurant': 'restaurant', 'fast_food': 'cafe', 'bar': 'bar', 'pub': 'bar', 'bank': 'bank', 'post_office': 'bank', 'pharmacy': 'pharmacy', 'cinema': 'hotel', 'theatre': 'hotel', 'bakery': 'bakery', 'pastry': 'bakery', 'confectionery': 'bakery', 'chocolate': 'bakery', 'deli': 'bakery', 'cheese': 'bakery', 'butcher': 'bakery', 'convenience': 'grocery', 'supermarket': 'grocery', 'greengrocer': 'grocery', 'kiosk': 'grocery', 'alcohol': 'grocery', 'wine': 'grocery', 'tobacco': 'grocery', 'variety_store': 'grocery', 'beauty': 'pharmacy', 'cosmetics': 'pharmacy', 'chemist': 'pharmacy', 'perfumery': 'pharmacy', 'optician': 'pharmacy', 'hairdresser': 'salon', 'massage': 'salon', 'tattoo': 'salon', 'laundry': 'salon', 'dry_cleaning': 'salon', 'books': 'books', 'gift': 'books', 'stationery': 'books', 'toys': 'books', 'florist': 'books', 'art': 'books', 'electronics': 'tech', 'mobile_phone': 'tech', 'computer': 'tech', 'hifi': 'tech'}.get(q, 'clothes')
WIDE = dict(supermarket=(11, 16), department_store=(12, 18), convenience=(6.5, 9), bank=(7, 11), hotel=(7, 11), cinema=(9, 13), theatre=(9, 13), restaurant=(5.5, 9), cafe=(4.5, 7.5), fast_food=(5, 8), clothes=(5, 9), pharmacy=(5.5, 8), post_office=(7, 10), museum=(8, 12), bar=(4.2, 6.5), pub=(5, 7.5))
def label(t):
    b = t.get('brand'); n = t.get('name') or b or ''
    if b in LOOK and (n.startswith(b) or CITY == 'tokyo' or b.startswith(('K-', 'S-')) or len(n) > 18): n = b
    if CITY == 'dubai': n = t.get('name:en') or t.get('brand:en') or (n if re.search('[A-Za-z]', n) else n)
    n = re.split(r' - | – | \| |\(|,|:| / |/ ', n)[0].strip(' "\'')
    if CITY == 'tokyo': n = re.sub(r'[ 　][^ 　]*店$', '', n)
    lim = 15 if CITY == 'tokyo' and not n.isascii() else 24
    while len(n) > lim and ' ' in n: n = n.rsplit(' ', 1)[0].rstrip(' &-+')
    n = re.sub(r'\s+(\w|and|of|the|de|du|la|le|et|&|ja|by)$', '', n) if ' ' in n and len(n) > 12 else n
    return n if 1 < len(n) <= lim+4 else ''
DULL = {'nyc': [(18, 20, 24), (26, 44, 36), (92, 22, 24), (24, 34, 66), (44, 40, 36), (228, 224, 214), (120, 82, 40)], 'paris': [(16, 38, 30), (96, 18, 26), (18, 26, 54), (22, 22, 24), (120, 78, 34), (52, 66, 58), (224, 214, 196), (128, 30, 22)], 'tokyo': [(30, 26, 24), (150, 24, 24), (236, 232, 222), (24, 48, 88), (70, 48, 30), (20, 80, 56)], 'dubai': [(24, 24, 26), (232, 226, 214), (92, 70, 40), (16, 54, 62), (100, 24, 36)], 'helsinki': [(24, 26, 30), (230, 228, 222), (20, 50, 84), (110, 24, 30), (34, 62, 48), (196, 150, 40)]}[CITY]
def dress(t, name, k):
    for q in (t.get('brand'), name):
        if q in LOOK: return LOOK[q]
    rm = room(t); lux = t.get('shop') in ('jewelry', 'watches', 'bag', 'boutique', 'perfumery', 'art', 'chocolate') or t.get('shop') == 'clothes' and k.random() < .5
    bg = k.choice(DULL); dark = sum(bg) < 380; fg = k.choice([W_, W_, (236, 200, 120), (250, 236, 206)] if dark else [K_, (30, 40, 70), (120, 24, 28)])
    if t.get('amenity') == 'pharmacy': return ((0, 130, 72) if k.random() < .6 else W_, W_ if k.random() < .0 else W_, 'work', 'box') if CITY != 'paris' else ((0, 112, 62), W_, 'mont', 'box')
    f = 'jose' if lux and k.random() < .5 else 'corm' if lux else k.choice(dict(cafe=['work', 'jose', 'slab', 'paci', 'play'], restaurant=['play', 'slab', 'osw', 'lobs', 'jose', 'corm'], bar=['osw', 'slab', 'lobs', 'play'], bakery=['play', 'paci', 'corm', 'lobs']).get(rm, ['mont', 'work', 'osw', 'arch', 'jose']))
    return bg, fg, f, 'box' if CITY == 'tokyo' and k.random() < .6 or not lux and k.random() < .22 else 'bare' if lux and k.random() < .6 else 'face'

# ---------------------------------------------------------------- onto the walls
solid = [r for r in B if r['mn'] < 2.5 and r['h'] > 4.2]; tree = STRtree([r['p'] for r in solid]); edges = []; own = []
from shapely.prepared import prep
rp = R.buffer(16); near_road = prep(rp)
for i, r in enumerate(solid):
    if r['model'] or r['mn'] > 1 or r['p'].area < 30: continue
    co = np.asarray(r['p'].exterior.coords)
    for a, b in zip(co[:-1], co[1:]):
        L = math.hypot(*(b-a))
        if L < 3.6: continue
        d = (b-a)/L; n = np.array([d[1], -d[0]]); m = (a+b)/2+n*1.6
        if max(abs(m)) > FAR: continue
        edges.append((a, d, L, n, i, near_road.contains(Point(m))))
et = STRtree([LineString([e[0], e[0]+e[1]*e[2]]) for e in edges]); taken = {j: [(s-r, s+r) for x, n, r in plan['keep'] if math.dist((x, n), (e[0]+e[1]*(s := float((np.array((x, n))-e[0])@e[1])))) < .9 and -r < s < e[2]+r] for j, e in enumerate(edges)} if plan['keep'] else {}; out = []; blockers = {}
P = lambda g: ((g['lon']-LON0)*KX, (g['lat']-LAT0)*KY); seen = set(); L = []
for e in json.load(open(f'data/raw/{CITY}/shops.json'))['elements']:
    t = e.get('tags', {}); g = e if 'lat' in e else e.get('center')
    if not g or not ('shop' in t or t.get('tourism') in ('hotel', 'museum') or t.get('amenity') in ('bank', 'pharmacy', 'fast_food', 'restaurant', 'cafe', 'bar', 'pub', 'ice_cream', 'cinema', 'theatre', 'post_office')) or t.get('shop') in ('vacant', 'mall'): continue
    lv = re.match(r'-?\d+', str(t.get('level', '0'))); name = label(t); q = P(g)
    if not name or max(map(abs, q)) > FAR or (lv and int(lv.group()) not in ((0, 1) if CITY != 'dubai' else (0,))) or (name, round(q[0]/12), round(q[1]/12)) in seen: continue
    seen.add((name, round(q[0]/12), round(q[1]/12))); L.append((0 if t.get('brand') in LOOK else 1 if t.get('brand') or t.get('tourism') else 2, e['id'], t, name, q))
L.sort(key=lambda x: x[:2]); miss = 0
for pr, id_, t, name, q in L:
    k = random.Random(id_); pt = Point(q); lo, hi = WIDE.get(t.get('shop') or t.get('amenity') or t.get('tourism'), (4.4, 7)); want = k.uniform(lo, hi); best = None
    for j in et.query(pt, 'dwithin', 26):
        a, d, EL, n, i, road = edges[j]; s = float((np.array(q)-a)@d); c = min(max(s, 0), EL); gap = math.dist(q, a+d*c); inside = solid[i]['p'].contains(pt)
        w = min(want, EL-.5)
        if w < 3.1: continue
        # the free place on this wall that is closest to where the map puts it
        T = taken.setdefault(j, []); spots = [min(max(s, w/2+.25), EL-w/2-.25)]+[x for u, v in T for x in (u-w/2-.05, v+w/2+.05)]
        for x in spots:
            if x < w/2+.2 or x > EL-w/2-.2 or any(x+w/2 > u and x-w/2 < v for u, v in T) or abs(x-s) > 16: continue
            cost = gap+abs(x-c)*.7+(0 if road else 9)+(0 if inside else 5)+(4 if w < want*.7 else 0)
            if best is None or cost < best[0]: best = (cost, j, x, w)
    if best is None or best[0] > 30: miss += 1; continue
    _, j, x, w = best; a, d, EL, n, i, road = edges[j]; c = a+d*x
    if any(tree.geometries[o].contains(Point(c+n*o_+d*f*w/2)) for f in (-.8, 0, .8) for o_ in (.6, 2.0) for o in tree.query(Point(c+n*o_), 'dwithin', w) if o != i): miss += 1; taken[j].append((x-w/2, x+w/2)) if False else None; continue
    taken[j].append((x-w/2, x+w/2)); H = min(4.55, solid[i]['h']-.5); out.append(dict(x=c[0], z=-c[1], yaw=math.atan2(n[1], n[0]), w=w, H=H, name=name, t=t, k=k, look=dress(t, name, k), room=ROOM[room(t)]))
print(CITY, 'businesses', len(L), 'placed', len(out), 'no wall free', miss)

# ---------------------------------------------------------------- lettering
EM, PAD, WID = 28, 4, 4096
def draw(txt, f, size=EM*4):
    """Coverage at four times the size, cropped, as a distance field at the final one."""
    ar = bool(re.search('[\u0600-\u06ff]', txt)); f = 'kufi' if ar else f if all(ord(c) in CMAP[f] or c == ' ' for c in txt) else 'work' if all(ord(c) in CMAP['work'] or c == ' ' for c in txt) else 'jp'
    if ar: txt = get_display(arabic_reshaper.reshape(txt))
    F = font(f, size); gap = {'jose': .06, 'corm': .03}.get(f, 0)*size if txt.isupper() or f == 'jose' else 0; x = 0; im = Image.new('L', (int(F.getlength(txt)+gap*len(txt))+size, int(size*1.9)), 0); dr = ImageDraw.Draw(im)
    if gap:
        for c in txt: dr.text((size//2+x, size//4), c, 255, F); x += F.getlength(c)+gap
    else: dr.text((size//2, size//4), txt, 255, F)
    a = np.asarray(im) > 127; ys, xs = np.nonzero(a)
    if not len(xs): return None
    a = a[ys.min():ys.max()+1, xs.min():xs.max()+1]; hh = EM*4; s = hh/a.shape[0]; w = max(4, round(a.shape[1]*s)); a = np.asarray(Image.fromarray(a).resize((w, hh))) if a.shape[0] != hh else a
    a = np.pad(a, PAD*4); a = np.pad(a, ((0, 0), (0, -a.shape[1] % 4))); d = nd.distance_transform_edt(a)-nd.distance_transform_edt(~a); h, w = a.shape; d = d[:h//4*4, :w//4*4].reshape(h//4, 4, w//4, 4).mean((1, 3))/4
    return np.clip(128+d*127/PAD, 0, 255).astype(np.uint8)
ROW = EM+2*PAD; cells = {}; order = []
for o in out:
    n = o['name']; f = o['look'][2]
    if o['look'][2] in ('jose',) or o['look'][3] == 'bare' and f in ('mont', 'corm') or f == 'osw' and o['k'].random() < .6: n = n.upper()
    if CITY == 'dubai' and (ar := o['t'].get('name:ar') or o['t'].get('brand:ar') or (o['t'].get('name') if re.search('[\u0600-\u06ff]', o['t'].get('name', '')) else None)) and len(ar) < 22 and ar != n: o['ar'] = ar
    o['key'] = (n, f, o.get('ar'))
    if o['key'] not in cells: cells[o['key']] = None; order.append(o['key'])
for key in order:
    n, f, ar = key; a = draw(n, f)
    if a is not None and ar:
        b = draw(ar, 'kufi')
        if b is not None: a = np.hstack([a, np.zeros((ROW, 14), np.uint8), b])
    e = draw(next((c for c in n if c.isalnum()), n[0]), f)
    if a is None or e is None: continue
    if e.shape[1] > ROW: e = np.asarray(Image.fromarray(e).resize((ROW, ROW)))
    e = np.pad(e, ((0, 0), ((ROW-e.shape[1])//2, ROW-e.shape[1]-(ROW-e.shape[1])//2))); cells[key] = np.hstack([a, e]) if a.shape[1]+ROW < WID else None
rows = []; at = {}
for key in sorted((k for k in order if cells[k] is not None), key=lambda k: -cells[k].shape[1]):
    w = cells[key].shape[1]
    r = next((r for r in range(len(rows)) if rows[r]+w <= WID), None)
    if r is None: rows.append(0); r = len(rows)-1
    at[key] = (rows[r], r); rows[r] += w
HGT = -(-len(rows)*ROW//256)*256; atlas = np.zeros((HGT, WID), np.uint8)
for key, (x, r) in at.items(): a = cells[key]; atlas[r*ROW:r*ROW+ROW, x:x+a.shape[1]] = a
os.makedirs(f'public/world/{CITY}', exist_ok=True); Image.fromarray(atlas).convert('RGB').save(f'public/world/{CITY}/signs.webp', quality=72, method=6)
STY = dict(face=0, box=1, bare=2, konbini=3, famima=4); rec = []
for o in out:
    if o['key'] not in at: continue
    x, r = at[o['key']]; tw = cells[o['key']].shape[1]-ROW; bg, fg, f, st = o['look']; k = o['k']; am = o['t'].get('amenity'); sh = o['t'].get('shop')
    awn = 1 if st == 'face' and (am in ('cafe', 'restaurant') or sh in ('bakery', 'florist', 'greengrocer', 'butcher', 'deli', 'chocolate', 'wine')) and k.random() < dict(paris=.7, nyc=.5, helsinki=.3).get(CITY, .15) else 0
    blade = 2 if am == 'pharmacy' and CITY in ('paris', 'helsinki', 'nyc') else 1 if k.random() < dict(nyc=.34, paris=.4, helsinki=.45, tokyo=.35, dubai=.05)[CITY] else 0
    rec.append([round(o['x'], 2), .16, round(o['z'], 2), round(o['yaw'], 4), round(o['w'], 2), round(o['H'], 2), o['room']+round(k.random()*.98, 3), awn*4+blade, x, r*ROW, tw, ROW, *bg, STY[st], *fg, 1 if am in ('restaurant', 'bar', 'pub', 'cafe', 'fast_food', 'cinema', 'theatre') or o['t'].get('tourism') or sh in ('convenience', 'supermarket') else 0])
json.dump(dict(atlas=[WID, HGT], shops=rec), open(f'public/world/{CITY}/shops.json', 'w'), separators=(',', ':'))
print('names', len(at), 'atlas', WID, HGT, round(os.path.getsize(f'public/world/{CITY}/signs.webp')/1e3), 'kB; on the walls', len(rec))
