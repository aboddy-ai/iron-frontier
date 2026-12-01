# Pack rendered sheets into one WebP atlas (+ team mask atlas) per faction.
import json, os, sys
from PIL import Image
SRC = os.environ.get('RENDER_DIR', 'build/render'); DST = sys.argv[1] if len(sys.argv) > 1 else 'assets'
os.makedirs(DST, exist_ok=True)
out = {}
for fac in ('accord', 'union', 'syndicate', 'ore'):
    d = f'{SRC}/{fac}'
    if not os.path.exists(f'{d}/meta.json'): print('skip', fac); continue
    meta = json.load(open(f'{d}/meta.json'))
    items = []
    for name, m in meta.items():
        im = Image.open(f'{d}/{name}.png').convert('RGBA')
        mk = Image.open(f'{d}/{name}_m.png').convert('RGBA')
        r = mk.getchannel('R'); a = Image.new('RGBA', mk.size, (255, 255, 255, 0)); a.putalpha(r)
        items.append((name, m, im, a))
    items.sort(key=lambda t: -t[2].height)
    W = 2048; x = y = rowh = 0; pos = {}
    for name, m, im, a in items:
        if x + im.width > W: x = 0; y += rowh + 2; rowh = 0
        pos[name] = (x, y); x += im.width + 2; rowh = max(rowh, im.height)
    H = y + rowh
    atlas = Image.new('RGBA', (W, H), (0, 0, 0, 0)); mask = Image.new('RGBA', (W, H), (255, 255, 255, 0))
    for name, m, im, a in items:
        px, py = pos[name]; atlas.paste(im, (px, py)); mask.paste(a, (px, py))
        m['x'], m['y'] = px, py
        if 'w' not in m: m['w'], m['h'] = im.width, im.height
    atlas.save(f'{DST}/{fac}.webp', 'WEBP', quality=90, method=6)
    if fac != 'ore': mask.save(f'{DST}/{fac}_m.webp', 'WEBP', quality=85, method=6)
    out[fac] = meta
    print(fac, atlas.size, os.path.getsize(f'{DST}/{fac}.webp')//1024, 'KB')
json.dump(out, open(f'{DST}/meta.json', 'w'), separators=(',', ':'))
open(f'{DST}/meta.js','w').write('globalThis.ASSET_META='+json.dumps(out, separators=(',', ':'))+';')
print('meta bytes', os.path.getsize(f'{DST}/meta.json'))
