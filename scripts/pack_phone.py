"""Half-size versions (name-s) of the largest pictures, for phones. usage: uv run scripts/pack_phone.py [city]"""
# /// script
# dependencies = ["pillow>=11.3"]
# ///
import glob, os, sys
from PIL import Image
only = sys.argv[1] if len(sys.argv) > 1 else '*'; Image.MAX_IMAGE_PIXELS = None
def small(f, parts=1, **o):
    a = Image.open(f); a = a if a.mode in ('L', 'RGB', 'RGBA') else a.convert('RGB'); h = a.height//parts; b = Image.new(a.mode, (a.width//2, a.height//2))
    for i in range(parts): b.paste(a.crop((0, i*h, a.width, i*h+h)).resize((a.width//2, h//2), Image.LANCZOS), (0, i*h//2))      # each layer by itself, or their edges mix
    n, e = os.path.splitext(f); b.save(f'{n}-s{e}', **o); print(f'{n}-s{e}', b.size, round(os.path.getsize(f'{n}-s{e}')/1e3), 'kB', flush=True)
small('public/tex/detail.avif', 8, quality=76, subsampling='4:4:4', speed=3); small('public/tex/nr.avif', 8, quality=78, subsampling='4:4:4', speed=3); small('public/tex/rooms.avif', 6, quality=64, speed=3)
for f in sorted(glob.glob(f'public/world/{only}/signs.webp')): small(f, quality=90, method=6)
