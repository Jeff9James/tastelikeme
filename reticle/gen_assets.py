#!/usr/bin/env python3
"""Rebuild the series assets from assets/craft.png.

    python3 gen_assets.py

Writes, into assets/:
  craft-solid.png      flat ink silhouette, transparent ground
  craft-outline.png    hairline contour, transparent ground
  craft-halftone.png   the object as a dot screen on paper
  craft-halftone-a.png the same, transparent outside the hull (place on any ground)
  craft-inv.png        paper dots on an ink rectangle (dark variant)
  terrain.png          ASCII terrain field, 1080x1350
  contours.json        contour paths for the field map
  trace.json           waveform samples for the signal poster

The hull mask is the dark region of craft.png that the frame border can reach
flood-filled from the edge, so the pale interior of the saucer stays solid.
"""
from PIL import Image, ImageFilter
import numpy as np, subprocess, json, math, os
from collections import deque

HERE = os.path.dirname(os.path.abspath(__file__))
A = os.path.join(HERE, 'assets')
im = Image.open(os.path.join(A, 'craft.png')).convert('L')
a = np.asarray(im, dtype=float) / 255.
dark = a < 0.58
h, w = dark.shape
free = ~dark
seen = np.zeros_like(free, bool)
q = deque()
for x in range(w):
    for y in (0, h - 1):
        if free[y, x] and not seen[y, x]:
            seen[y, x] = True
            q.append((y, x))
for y in range(h):
    for x in (0, w - 1):
        if free[y, x] and not seen[y, x]:
            seen[y, x] = True
            q.append((y, x))
while q:
    cy, cx = q.popleft()
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        ny, nx = cy + dy, cx + dx
        if 0 <= ny < h and 0 <= nx < w and free[ny, nx] and not seen[ny, nx]:
            seen[ny, nx] = True
            q.append((ny, nx))
solid = ~seen
ys, xs = np.where(solid)
x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
print('hull bbox', x0, x1, y0, y1)


def crop_mask(m, pad=6):
    return m[y0 - pad:y1 + pad, x0 - pad:x1 + pad]


m = crop_mask(solid)
h2, w2 = m.shape
SS = 3
big = Image.fromarray((m * 255).astype('uint8')).resize((w2 * SS, h2 * SS), Image.LANCZOS)

solid_img = Image.new('RGBA', big.size, (33, 32, 30, 0))
solid_img.putalpha(big.point(lambda v: 255 if v > 127 else 0))
solid_img.save(os.path.join(A, 'craft-solid.png'))

b = np.asarray(big) > 127


def shift(mm, dy, dx):
    out = np.zeros_like(mm)
    ys0, ys1 = max(0, dy), min(mm.shape[0], mm.shape[0] + dy)
    xs0, xs1 = max(0, dx), min(mm.shape[1], mm.shape[1] + dx)
    out[ys0:ys1, xs0:xs1] = mm[ys0 - dy:ys1 - dy, xs0 - dx:xs1 - dx]
    return out


d = b.copy()
er = b.copy()
for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
    d = d | shift(b, dy, dx)
    er = er & shift(b, dy, dx)
edge = (d & ~b) | (b & ~er)
out_img = Image.new('RGBA', big.size, (33, 32, 30, 0))
ea = Image.fromarray((edge * 255).astype('uint8')).filter(ImageFilter.GaussianBlur(0.6))
out_img.putalpha(ea.point(lambda v: min(255, int(v * 1.6))))
out_img.resize((w2, h2), Image.LANCZOS).save(os.path.join(A, 'craft-outline.png'))

crop = im.crop((x0 - 6, y0 - 6, x1 + 6, y1 + 6))
crop.save('/tmp/c.png')
FX = os.path.join(HERE, 'bitmap_fx.py')
subprocess.run(['python3', FX, 'dots', '/tmp/c.png', '/tmp/cd.png', '--ink', 'dark',
                '--fg', '#21201E', '--bg', '#E7E7E5', '--cell', '10', '--levels', '5',
                '--contrast', '1.18', '--floor', '0.03'], check=True, stdout=subprocess.DEVNULL)
dots = Image.open('/tmp/cd.png').convert('RGB')
paper = Image.new('RGB', dots.size, (231, 231, 229))
mm = Image.fromarray((crop_mask(solid).astype('uint8') * 255)).resize(dots.size, Image.LANCZOS)
comp = Image.composite(dots, paper, mm)
comp.save(os.path.join(A, 'craft-halftone.png'))
tr = comp.convert('RGBA')
tr.putalpha(mm)
tr.save(os.path.join(A, 'craft-halftone-a.png'))

subprocess.run(['python3', FX, 'dots', '/tmp/c.png', '/tmp/ci.png', '--ink', 'dark',
                '--fg', '#E7E7E5', '--bg', '#21201E', '--cell', '9', '--levels', '5',
                '--contrast', '1.25', '--floor', '0.04'], check=True, stdout=subprocess.DEVNULL)
inv = Image.open('/tmp/ci.png').convert('RGB')
mm2 = Image.fromarray((crop_mask(solid).astype('uint8') * 255)).resize(inv.size, Image.LANCZOS)
Image.composite(inv, Image.new('RGB', inv.size, (33, 32, 30)), mm2).save(
    os.path.join(A, 'craft-inv.png'))

subprocess.run(['python3', FX, 'ascii', '--source', 'terrain', os.path.join(A, 'terrain.png'),
                '--size', '1080x1350', '--fg', '#6f6d68', '--bg', '#E7E7E5',
                '--charset', 'terrain', '--cols', '120', '--seed', '7'],
               check=True, stdout=subprocess.DEVNULL)


def contour(cx, cy, base, wob, seed, amp=1.0):
    rnd = np.random.RandomState(seed)
    ph = rnd.rand(5) * math.tau
    pts = []
    for i in range(160):
        t = i / 160 * math.tau
        r = base * (1 + amp * (0.05 * math.sin(3 * t + ph[0]) + 0.035 * math.sin(5 * t + ph[1])
                               + 0.02 * math.sin(8 * t + ph[2]) + 0.012 * math.sin(13 * t + ph[3])))
        pts.append((round(cx + r * math.cos(t), 1), round(cy + r * math.sin(t) * wob, 1)))
    return 'M' + ' L'.join(f'{x} {y}' for x, y in pts) + ' Z'


json.dump({'a': [contour(520, 700, 40 + i * 38, 0.78, i * 3 + 1, 1.4) for i in range(16)],
           'b': [contour(880, 300, 30 + i * 30, 0.62, 100 + i * 7, 1.9) for i in range(9)]},
          open(os.path.join(A, 'contours.json'), 'w'))

rnd = np.random.RandomState(11)
pts = []
for i in range(0, 1081):
    t = i / 1080
    base = (math.sin(t * 90) + 0.6 * math.sin(t * 233 + 1.1) + 0.35 * math.sin(t * 517 + 2.2)) * 0.10
    n = rnd.normal(0, 0.035)
    burst = 0.0
    if 0.46 < t < 0.60:
        burst = (0.55 + 0.25 * math.sin(t * 900)) * math.exp(-((t - 0.53) / 0.045) ** 2) * abs(math.sin(t * 700))
    pts.append((i, round(0.06 + abs(base) + abs(n) + burst, 3)))
json.dump(pts, open(os.path.join(A, 'trace.json'), 'w'))
print('assets rebuilt')
