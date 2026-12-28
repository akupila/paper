# /// script
# requires-python = ">=3.12"
# dependencies = ["pillow", "numpy", "scipy"]
# ///
"""Packs data/raw textures into public/tex. Layer order is mirrored in src/world/textures.ts."""
import numpy as np, random
from PIL import Image, ImageFilter
from scipy import ndimage as nd
L = ['red_brick_03', 'white_sandstone_bricks_03', 'concrete_wall_008', 'concrete_pavement', 'asphalt_02', 'tarred_gravel', 'leafy_grass', 'bark_platanus']
R = 1024
lin = lambda a: np.where(a <= .04045, a/12.92, ((a+.055)/1.055)**2.4)
srgb = lambda a: np.where(a <= .0031308, a*12.92, 1.055*np.clip(a, 0, None)**(1/2.4)-.055)
D, N = [], []
for k in L:
    o = lambda s: np.asarray(Image.open(f'data/raw/tex/{k}_{s}.jpg').convert('RGB').resize((R, R), Image.LANCZOS), np.float32)/255
    d = lin(o('d'))
    if k != 'leafy_grass': d = d/d.mean((0, 1))*.25          # 0.25 linear == neutral, so the tint comes from the building
    D.append(np.clip(srgb(d), 0, 1)); n, r = o('n'), o('r'); N.append(np.dstack([n[..., 0], n[..., 1], r[..., 0]]))
Image.fromarray((np.vstack(D)*255).astype(np.uint8)).save('public/tex/detail.avif', quality=76, subsampling='4:4:4', speed=3)
Image.fromarray((np.vstack(N)*255).astype(np.uint8)).save('public/tex/nr.avif', quality=78, subsampling='4:4:4', speed=3)

# individual leaves, cut from the scans
leaves = []
for k in ('LeafSet014', 'LeafSet024', 'LeafSet001'):
    c = Image.open(f'data/raw/leaf/{k}_1K-PNG_Color.png').convert('RGB'); a = np.asarray(Image.open(f'data/raw/leaf/{k}_1K-PNG_Opacity.png').convert('L'))
    lab, n = nd.label(a > 128)
    for s in nd.find_objects(lab):
        h, w = s[0].stop-s[0].start, s[1].stop-s[1].start
        if h*w < 12000: continue
        g = np.asarray(c.crop((s[1].start, s[0].start, s[1].stop, s[0].stop)), np.float32)/255; m = a[s]
        l = g.mean(2); l = l/l[m > 128].mean()*.62
        leaves.append(Image.fromarray(np.dstack([np.clip(l, 0, 1)*255]*3 + [m]).astype(np.uint8), 'RGBA'))
print(len(leaves), 'leaves')
rnd = random.Random(3)
def bleed(im):  # flood colour under transparent pixels so mips do not darken edges
    a = np.asarray(im).copy(); idx = nd.distance_transform_edt(a[..., 3] < 100, return_distances=False, return_indices=True); a[..., :3] = a[idx[0], idx[1], :3]; return a
cards = []
for q in range(4):     # 2x2 atlas of twigs, each a spray of overlapping leaves
    im = Image.new('RGBA', (512, 512))
    for i in range(46):
        t = i/46; ang = rnd.uniform(-1.9, 1.9); r = 205*(1-t)**.7*rnd.uniform(.55, 1); bx, by = 256+np.sin(ang)*r, 275-np.cos(ang)*r*.95
        l = rnd.choice(leaves); s = rnd.uniform(78, 118)/l.height; l = l.resize((int(l.width*s*rnd.uniform(.55, 1)), int(l.height*s)), Image.LANCZOS)
        v = rnd.uniform(.72, 1.18); b = l.split(); l = Image.merge('RGBA', [b[j].point(lambda x: min(255, int(x*v))) for j in range(3)]+[b[3]])
        l = l.rotate(-np.degrees(ang)+rnd.uniform(-50, 50), expand=True, resample=Image.BICUBIC); im.alpha_composite(l, (max(0, min(511-l.width, int(bx-l.width/2))), max(0, min(511-l.height, int(by-l.height/2)))))
    cards.append(im)
A = Image.new('RGBA', (1024, 1024)); [A.paste(c, (i % 2*512, i//2*512)) for i, c in enumerate(cards)]
b = bleed(A); Image.fromarray(np.dstack([b[..., 0], b[..., 3], b[..., 3]*0])).save('public/tex/foliage.webp', lossless=True, quality=100, method=6)    # R = luminance, G = coverage
S = Image.new('RGBA', (1024, 256))
for i in range(4):
    l = leaves[i*3+1]; s = 240/l.height; l = l.resize((int(l.width*s), 240), Image.LANCZOS); S.paste(l, (i*256+128-l.width//2, 8))
b = bleed(S); Image.fromarray(np.dstack([b[..., 0], b[..., 3], b[..., 3]*0])).save('public/tex/leaf.webp', lossless=True, quality=100, method=6)

# rooms behind the shop windows (scripts/rooms.py), brought closer to each other in brightness: four pictures wide, two of each kind
rooms = np.zeros((2112, 2560, 3), np.float32)
for i in range(12):
    for v in range(2): k = i*2+v; a = lin(np.asarray(Image.open(f'data/rooms/{i:02d}{v}.png').convert('RGB'), np.float32)/255); a = a*(.17/a.mean())**.8; rooms[k//4*352:k//4*352+352, k % 4*640:k % 4*640+640] = np.clip(srgb(np.minimum(a, 1)), 0, 1)
Image.fromarray((rooms*255).astype(np.uint8)).save('public/tex/rooms.avif', quality=64, speed=3)
