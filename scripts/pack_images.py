"""Squeezes the pictures for the web: ground colours of each city (data/world) into lossless WebP, menu pictures (data/menu) into AVIF at two sizes. usage: uv run scripts/pack_images.py [city]"""
# /// script
# dependencies = ["pillow>=11.3"]
# ///
import glob, os, sys
from PIL import Image
only = sys.argv[1] if len(sys.argv) > 1 else ''
for f in sorted(glob.glob(f'data/world/{only or "*"}/albedo.png')):
    o = f.replace('data/', 'public/').replace('.png', '.webp'); os.makedirs(os.path.dirname(o), exist_ok=True); Image.open(f).save(o, lossless=True, quality=100, method=6)
os.makedirs('public/menu', exist_ok=True)
for f in sorted(glob.glob(f'data/menu/{only or "*"}-*.jpg')):
    a = Image.open(f).convert('RGB'); n = os.path.basename(f)[:-4]
    a.save(f'public/menu/{n}.avif', quality=62, speed=3)
    if n.endswith('-wide'): print(n, round(os.path.getsize(f'public/menu/{n}.avif')/1e3), 'kB', flush=True); continue      # for upright phones, one size
    a.resize((a.width*3//5, a.height*3//5), Image.LANCZOS).save(f'public/menu/{n}-s.avif', quality=62, speed=3)
    print(n, [round(os.path.getsize(f'public/menu/{n}{s}.avif')/1e3) for s in ('', '-s')], 'kB', flush=True)
