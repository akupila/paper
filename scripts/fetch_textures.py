# /// script
# requires-python = ">=3.12"
# dependencies = ["pillow", "numpy"]
# ///
"""Downloads CC0 textures (Poly Haven, ambientCG) and packs them into arrays-of-tiles the game loads."""
import json, os, urllib.request, zipfile, io, sys
UA = {'User-Agent': 'asset-fetch/1.0'}
def get(u, p):
    if not os.path.exists(p):
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA)) as r: open(p, 'wb').write(r.read())
    return p
PH = sys.argv[1:] or ['red_brick_03', 'concrete_wall_008', 'asphalt_02', 'concrete_pavement', 'tarred_gravel', 'leafy_grass', 'bark_platanus', 'white_sandstone_bricks_03']
for k in PH:
    f = json.load(urllib.request.urlopen(urllib.request.Request(f'https://api.polyhaven.com/files/{k}', headers=UA)))
    for m, s in (('Diffuse', 'd'), ('nor_gl', 'n'), ('Rough', 'r')):
        get(f[m]['1k']['jpg']['url'], f'data/raw/tex/{k}_{s}.jpg')
for k in ('LeafSet001', 'LeafSet005', 'LeafSet009', 'LeafSet014', 'LeafSet017', 'LeafSet019', 'LeafSet022', 'LeafSet024', 'LeafSet026', 'LeafSet029'):
    p = get(f'https://ambientcg.com/get?file={k}_1K-PNG.zip', f'data/raw/leaf/{k}.zip')
    z = zipfile.ZipFile(p)
    for n in z.namelist():
        b = os.path.basename(n)
        if any(b.endswith(s) for s in ('Color.png', 'Opacity.png', 'NormalGL.png')): open(f'data/raw/leaf/{b}', 'wb').write(z.read(n))
