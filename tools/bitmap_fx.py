#!/usr/bin/env python3
"""
bitmap_fx.py - texture generators for the Brass Hands visual style.
Needs only Pillow + numpy.

  dots     image -> dot-matrix / halftone (PNG or SVG). The "bitmap flower" look.
  ascii    image or procedural terrain -> ASCII / binary character field (PNG).
  duotone  image -> two-colour print look (electric-blue-on-paper, etc.)
  grain    add paper / film grain (+ optional vignette)
  glitch   slice-shift bands and scanlines (the split mountain, line-scan tulip)

Colours are hex strings. Run `python bitmap_fx.py <command> -h` for options.
Examples:
  python bitmap_fx.py dots flower.jpg out.png --cell 9 --ink light --fg "#FBEDCD" --bg "#2B3422"
  python bitmap_fx.py ascii --source terrain out.png --size 1472x1840 --fg "#4A4640" --bg "#DED6CB"
  python bitmap_fx.py ascii moth.png out.png --charset binary --cols 90 --ink light --fg "#8C8680" --bg "#1D1814"
  python bitmap_fx.py duotone face.jpg out.png --shadow "#3966FB" --highlight "#FEFDF8"
  python bitmap_fx.py glitch mountain.jpg out.png --bands 7 --max-shift 60 --lines 3
"""
import argparse
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

RAMPS = {
    "terrain": " .:-=+",          # sparse contour-field look
    "dense": " .:-=+*#%@",
    "blocks": " ░▒▓█",
    "binary": "01",
}
MONO_FONTS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
    "/Library/Fonts/Courier New.ttf",
    "C:/Windows/Fonts/consola.ttf",
]


def rgb(h):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def ink_map(path, ink, contrast, gamma, blur=0.0):
    """Return float array in [0,1] where 1 = full ink."""
    im = Image.open(path).convert("L")
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(blur))
    g = np.asarray(im, dtype=float) / 255.0
    v = 1 - g if ink == "dark" else g
    v = np.clip((v - 0.5) * contrast + 0.5, 0, 1)
    return v ** gamma


def noise_field(w, h, seed, scales=(0.012, 0.03, 0.08)):
    """Smooth multi-scale noise via FFT low-pass; returns [0,1] array (h, w)."""
    rng = np.random.default_rng(seed)
    out = np.zeros((h, w))
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.fftfreq(w)[None, :]
    r = np.sqrt(fx ** 2 + fy ** 2)
    for i, s in enumerate(scales):
        spec = np.fft.fft2(rng.standard_normal((h, w))) * np.exp(-(r / s) ** 2)
        layer = np.real(np.fft.ifft2(spec))
        layer = (layer - layer.min()) / (layer.max() - layer.min() + 1e-9)
        out += layer * (1.0 / (i + 1))
    out = (out - out.min()) / (out.max() - out.min() + 1e-9)
    return out


# ----------------------------------------------------------------- dots
def cmd_dots(a):
    ink = ink_map(a.input, a.ink, a.contrast, a.gamma, a.blur)
    H, W = ink.shape
    c = a.cell
    gh, gw = H // c, W // c
    cells = ink[:gh * c, :gw * c].reshape(gh, c, gw, c).mean(axis=(1, 3))
    S = a.supersample
    fg = rgb(a.fg)
    bg = None if a.bg == "transparent" else rgb(a.bg)
    levels = max(1, a.levels)
    svg = a.output.lower().endswith(".svg")
    shapes = []
    if not svg:
        img = Image.new("RGBA", (gw * c * S, gh * c * S), (*bg, 255) if bg else (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
    for j in range(gh):
        for i in range(gw):
            v = cells[j, i]
            if v < a.floor:
                continue
            q = round(v * levels) / levels        # quantised size steps
            if q <= 0:
                continue
            r = (c / 2.0) * a.gain * np.sqrt(q)    # area-proportional radius
            r = min(r, c / 2.0)
            cx, cy = (i + 0.5) * c, (j + 0.5) * c
            shapes.append((cx, cy, r))
            if svg:
                continue
            box = [(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S]
            if a.shape == "circle":
                d.ellipse(box, fill=fg)
            elif a.shape == "square":
                d.rectangle(box, fill=fg)
            else:  # diamond
                d.polygon([(cx * S, (cy - r) * S), ((cx + r) * S, cy * S),
                           (cx * S, (cy + r) * S), ((cx - r) * S, cy * S)], fill=fg)
    if svg:
        parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {gw * c} {gh * c}">']
        if bg:
            parts.append(f'<rect width="100%" height="100%" fill="#{a.bg.lstrip("#")}"/>')
        col = "#" + a.fg.lstrip("#")
        for cx, cy, r in shapes:
            if a.shape == "circle":
                parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.2f}" fill="{col}"/>')
            elif a.shape == "square":
                parts.append(f'<rect x="{cx - r:.1f}" y="{cy - r:.1f}" width="{2 * r:.2f}" height="{2 * r:.2f}" fill="{col}"/>')
            else:
                parts.append(f'<polygon points="{cx:.1f},{cy - r:.1f} {cx + r:.1f},{cy:.1f} {cx:.1f},{cy + r:.1f} {cx - r:.1f},{cy:.1f}" fill="{col}"/>')
        parts.append("</svg>")
        with open(a.output, "w") as f:
            f.write("".join(parts))
    else:
        img = img.resize((gw * c, gh * c), Image.LANCZOS)
        img.save(a.output)
    print(f"dots: {len(shapes)} marks, {gw}x{gh} grid -> {a.output}")


# ---------------------------------------------------------------- ascii
def load_font(path, size):
    for p in ([path] if path else []) + MONO_FONTS:
        if p and os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def cmd_ascii(a):
    rnd = random.Random(a.seed)
    font = load_font(a.font, a.font_size)
    l, t, r, b = font.getbbox("M")
    cw, ch = max(1, r - l), int((b - t) * a.line_height)
    ramp = RAMPS.get(a.charset, a.charset)
    if a.source == "terrain":
        w, h = (int(x) for x in a.size.lower().split("x"))
        cols, rows = w // cw, h // ch
        f = noise_field(cols, rows, a.seed)
        # blank below threshold -> big empty gaps, dense "islands" above it
        lo = a.threshold
        grid = []
        for y in range(rows):
            row = ""
            for x in range(cols):
                v = f[y, x]
                if v < lo:
                    row += " "
                else:
                    t = (v - lo) / (1 - lo + 1e-9)
                    if rnd.random() > 0.30 + 0.70 * t:   # thin out island edges
                        row += " "
                        continue
                    k = int(t * (len(ramp) - 1)) + 1
                    row += ramp[min(k, len(ramp) - 1)]
            grid.append(row)
    else:
        if not a.input:
            sys.exit("ascii: give an input image or --source terrain")
        ink = ink_map(a.input, a.ink, a.contrast, a.gamma, a.blur)
        H, W = ink.shape
        cols = a.cols
        rows = max(1, int(H / W * cols * (cw / ch)))
        small = np.asarray(Image.fromarray((ink * 255).astype("uint8")).resize((cols, rows), Image.LANCZOS), float) / 255
        grid = []
        for y in range(rows):
            row = ""
            for x in range(cols):
                v = small[y, x]
                if a.charset == "binary":
                    row += rnd.choice("01") if v > rnd.random() * a.threshold_noise else " "
                else:
                    k = int(v * (len(ramp) - 1) + 0.5)
                    row += ramp[k]
            grid.append(row)
    W_, H_ = len(grid[0]) * cw, len(grid) * ch
    bg = None if a.bg == "transparent" else rgb(a.bg)
    img = Image.new("RGBA", (W_, H_), (*bg, 255) if bg else (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    fg = rgb(a.fg)
    for y, row in enumerate(grid):
        for x, chx in enumerate(row):
            if chx != " ":
                d.text((x * cw, y * ch), chx, font=font, fill=fg)
    img.save(a.output)
    print(f"ascii: {len(grid[0])}x{len(grid)} chars -> {a.output}")


# -------------------------------------------------------------- duotone
def cmd_duotone(a):
    g = np.asarray(Image.open(a.input).convert("L"), dtype=float) / 255
    g = np.clip((g - 0.5) * a.contrast + 0.5, 0, 1) ** a.gamma
    sh, hi = np.array(rgb(a.shadow), float), np.array(rgb(a.highlight), float)
    out = sh[None, None, :] * (1 - g[..., None]) + hi[None, None, :] * g[..., None]
    Image.fromarray(out.astype("uint8")).save(a.output)
    print(f"duotone -> {a.output}")


# ---------------------------------------------------------------- grain
def cmd_grain(a):
    im = np.asarray(Image.open(a.input).convert("RGB"), dtype=float)
    rng = np.random.default_rng(a.seed)
    n = rng.standard_normal(im.shape[:2]) * a.amount * 255
    if a.size > 1:
        n = np.asarray(Image.fromarray(np.clip(n + 128, 0, 255).astype("uint8")).filter(
            ImageFilter.GaussianBlur(a.size - 1)), float) - 128
    im = im + n[..., None]
    if a.vignette:
        H, W = im.shape[:2]
        yy, xx = np.mgrid[0:H, 0:W]
        d = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
        im = im * (1 - a.vignette * np.clip(d - 0.4, 0, 1)[..., None])
    Image.fromarray(np.clip(im, 0, 255).astype("uint8")).save(a.output)
    print(f"grain -> {a.output}")


# --------------------------------------------------------------- glitch
def cmd_glitch(a):
    rnd = random.Random(a.seed)
    im = np.asarray(Image.open(a.input).convert("RGB")).copy()
    H, W = im.shape[:2]
    if a.bands:
        cuts = sorted(rnd.sample(range(10, H - 10), min(a.bands, H - 20)))
        edges = [0] + cuts + [H]
        for y0, y1 in zip(edges[:-1], edges[1:]):
            s = rnd.randint(-a.max_shift, a.max_shift)
            im[y0:y1] = np.roll(im[y0:y1], s, axis=1)
    if a.vbands:  # vertical block shift: the split-panel mountain
        cuts = sorted(rnd.sample(range(10, W - 10), min(a.vbands, W - 20)))
        edges = [0] + cuts + [W]
        for x0, x1 in zip(edges[:-1], edges[1:]):
            s = rnd.randint(-a.max_shift, a.max_shift)
            im[:, x0:x1] = np.roll(im[:, x0:x1], s, axis=0)
    if a.lines:
        m = np.ones(H)
        m[::a.lines] = 1 - a.line_alpha
        im = (im * m[:, None, None]).astype("uint8")
    Image.fromarray(im).save(a.output)
    print(f"glitch -> {a.output}")


# ----------------------------------------------------------------- cli
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp, ink=True):
        if ink:
            sp.add_argument("--ink", choices=["dark", "light"], default="dark",
                            help="which source tones receive ink (use 'light' for pale subject on dark ground)")
            sp.add_argument("--contrast", type=float, default=1.4)
            sp.add_argument("--gamma", type=float, default=1.0)
            sp.add_argument("--blur", type=float, default=0.0, help="pre-blur radius to simplify detail")

    s = sub.add_parser("dots"); s.set_defaults(fn=cmd_dots)
    s.add_argument("input"); s.add_argument("output"); common(s)
    s.add_argument("--cell", type=int, default=9, help="grid pitch in px")
    s.add_argument("--shape", choices=["circle", "square", "diamond"], default="circle")
    s.add_argument("--levels", type=int, default=4, help="number of dot-size steps (3-5 = dot-matrix; 12 = smooth)")
    s.add_argument("--floor", type=float, default=0.12, help="drop cells fainter than this (opens negative space)")
    s.add_argument("--gain", type=float, default=1.0)
    s.add_argument("--fg", default="#FBEDCD"); s.add_argument("--bg", default="transparent")
    s.add_argument("--supersample", type=int, default=4)

    s = sub.add_parser("ascii"); s.set_defaults(fn=cmd_ascii)
    s.add_argument("input", nargs="?"); s.add_argument("output"); common(s)
    s.add_argument("--source", choices=["image", "terrain"], default="image")
    s.add_argument("--charset", default="terrain", help="terrain|dense|blocks|binary or a custom ramp string")
    s.add_argument("--cols", type=int, default=100)
    s.add_argument("--size", default="1472x1840", help="WxH canvas for --source terrain")
    s.add_argument("--threshold", type=float, default=0.60, help="terrain: noise level below which cells stay empty")
    s.add_argument("--threshold-noise", dest="threshold_noise", type=float, default=0.55,
                   help="binary: probability of a digit = ink / this value; lower = denser")
    s.add_argument("--seed", type=int, default=7)
    s.add_argument("--font", default=None); s.add_argument("--font-size", type=int, default=13)
    s.add_argument("--line-height", type=float, default=1.0)
    s.add_argument("--fg", default="#4A4640"); s.add_argument("--bg", default="transparent")

    s = sub.add_parser("duotone"); s.set_defaults(fn=cmd_duotone)
    s.add_argument("input"); s.add_argument("output")
    s.add_argument("--shadow", default="#3966FB"); s.add_argument("--highlight", default="#FEFDF8")
    s.add_argument("--contrast", type=float, default=1.9); s.add_argument("--gamma", type=float, default=1.35)

    s = sub.add_parser("grain"); s.set_defaults(fn=cmd_grain)
    s.add_argument("input"); s.add_argument("output")
    s.add_argument("--amount", type=float, default=0.05, help="0.03 paper, 0.08 film")
    s.add_argument("--size", type=float, default=1.0, help="grain clump size (1 = fine)")
    s.add_argument("--vignette", type=float, default=0.0); s.add_argument("--seed", type=int, default=1)

    s = sub.add_parser("glitch"); s.set_defaults(fn=cmd_glitch)
    s.add_argument("input"); s.add_argument("output")
    s.add_argument("--bands", type=int, default=0, help="horizontal slices shifted sideways")
    s.add_argument("--vbands", type=int, default=0, help="vertical slices shifted up/down")
    s.add_argument("--max-shift", dest="max_shift", type=int, default=40)
    s.add_argument("--lines", type=int, default=0, help="darken every Nth row (scanlines)")
    s.add_argument("--line-alpha", dest="line_alpha", type=float, default=0.35)
    s.add_argument("--seed", type=int, default=3)

    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
