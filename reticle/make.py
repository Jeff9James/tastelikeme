#!/usr/bin/env python3
"""Assemble the RETICLE poster series: computed SVG + hand-written templates."""
import json, math, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out')
os.makedirs(OUT, exist_ok=True)


def sphere():
    cx, cy, r = 880, 750, 500
    o = ['<svg class="sphere" viewBox="0 0 1080 1350" fill="none" stroke="#6b6965" '
         'stroke-width="1" aria-hidden="true">']
    o.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" stroke="#3a3936" stroke-width="1.5"/>')
    for k in (0.34, 0.62, 0.86):
        o.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{r*k:.1f}" ry="{r}" stroke-dasharray="1 4"/>')
    for dy in range(-420, 421, 105):
        rx = math.sqrt(max(r * r - dy * dy, 0))
        o.append(f'<ellipse cx="{cx}" cy="{cy+dy}" rx="{rx:.1f}" ry="{rx*0.2:.1f}"/>')
    for deg in range(0, 360, 5):
        t = math.radians(deg - 90)
        ln = 18 if deg % 30 == 0 else 9
        x1, y1 = cx + (r + 2) * math.cos(t), cy + (r + 2) * math.sin(t)
        x2, y2 = cx + (r + 2 + ln) * math.cos(t), cy + (r + 2 + ln) * math.sin(t)
        o.append(f'<path d="M{x1:.1f} {y1:.1f} L{x2:.1f} {y2:.1f}" stroke="#3a3936"/>')
    for deg in (0, 90, 180, 270):
        t = math.radians(deg - 90)
        x1, y1 = cx + (r + 4) * math.cos(t), cy + (r + 4) * math.sin(t)
        x2, y2 = cx + (r + 34) * math.cos(t), cy + (r + 34) * math.sin(t)
        o.append(f'<path d="M{x1:.1f} {y1:.1f} L{x2:.1f} {y2:.1f}" stroke="#21201E" stroke-width="1.3"/>')
    for k in (0.34, 0.67):
        o.append(f'<circle cx="{cx}" cy="{cy}" r="{r*k:.1f}" stroke-dasharray="4 7" stroke="#3a3936"/>')
    # pass track
    o.append('<path d="M420 900 Q620 300 1120 600" stroke="#21201E" stroke-width="1.6" stroke-dasharray="7 6"/>')
    o.append('<path d="M1120 600 l-16 -3 l7 -9 z" fill="#21201E" stroke="none"/>')
    o.append('<path d="M420 900 l15 2 l-6 10 z" fill="#21201E" stroke="none"/>')
    # reticle crosshair through the object
    o.append('<path d="M380 505 L1080 505" stroke="#3a3936" stroke-width=".8" stroke-dasharray="1 5"/>')
    o.append('<path d="M690 150 L690 1250" stroke="#3a3936" stroke-width=".8" stroke-dasharray="1 5"/>')
    o.append('<path d="M690 505 m-16 0 h-18 M690 505 m16 0 h18 M690 505 m0 -16 v-18 M690 505 m0 16 v18" stroke="#21201E" stroke-width="1.2"/>')
    o.append('</svg>')
    return ''.join(o)

    return ''.join(o)


def contours():
    d = json.load(open(os.path.join(HERE, 'assets', 'contours.json')))
    o = ['<svg class="topo" viewBox="0 0 1080 1350" fill="none" stroke="#6b6965" stroke-width="1" aria-hidden="true">']
    for p in d['b']:
        o.append(f'<path d="{p}" stroke="#b3b2ae" stroke-width=".9"/>')
    for i, p in enumerate(d['a']):
        w = 1.5 if i % 5 == 0 else 0.9
        c = '#3a3936' if i % 5 == 0 else '#6b6965'
        o.append(f'<path d="{p}" stroke="{c}" stroke-width="{w}"/>')
    o.append('</svg>')
    return ''.join(o)


def trace():
    pts = json.load(open(os.path.join(HERE, 'assets', 'trace.json')))
    W, mid, H = 1080, 0, 0
    o = ['<svg class="trace" viewBox="0 0 1080 420" fill="none" aria-hidden="true">']
    # spectrogram bars
    for i in range(0, 1080, 6):
        v = pts[min(i, len(pts) - 1)][1]
        hgt = min(150, v * 210)
        o.append(f'<rect x="{i}" y="{160-hgt/2:.1f}" width="3" height="{hgt:.1f}" fill="#3a3936" opacity=".55"/>')
    poly = ' '.join(f'{x},{200 - v*260:.1f}' for x, v in pts[::2])
    o.append(f'<polyline points="{poly}" stroke="#21201E" stroke-width="1.1"/>')
    o.append('<path d="M0 200 H1080" stroke="#b3b2ae" stroke-width=".8"/>')
    o.append('</svg>')
    return ''.join(o)


def svg(name):
    return {'SPHERE': sphere, 'CONTOURS': contours, 'TRACE': trace}[name]()


if __name__ == '__main__':
    tpl_dir = os.path.join(HERE, 'tpl')
    for f in sorted(os.listdir(tpl_dir)):
        if not f.endswith('.html'):
            continue
        s = open(os.path.join(tpl_dir, f)).read()
        for k in ('SPHERE', 'CONTOURS', 'TRACE'):
            s = s.replace('{{%s}}' % k, svg(k))
        open(os.path.join(OUT, f), 'w').write(s)
        print('wrote', f)
