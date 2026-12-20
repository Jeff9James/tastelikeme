#!/usr/bin/env python3
"""Render every poster in out/ to png/ at 2x, with headless Chrome.

    python3 make.py            # templates -> out/*.html
    python3 build.py           # out/*.html -> png/*.png   (2160x2700)

Everything a page needs lives inside this directory, so the static server is
rooted here. Serving from the repo root instead breaks the relative CSS paths.
"""
import os, subprocess, sys, time, glob

HERE = os.path.dirname(os.path.abspath(__file__))
PNG = os.path.join(HERE, 'png')
os.makedirs(PNG, exist_ok=True)
PORT = 8822

files = sys.argv[1:] or sorted(glob.glob(os.path.join(HERE, 'out', '*.html')))
srv = subprocess.Popen(['python3', '-m', 'http.server', str(PORT)], cwd=HERE,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.4)
try:
    for f in files:
        name = os.path.splitext(os.path.basename(f))[0]
        out = os.path.join(PNG, name + '.png')
        subprocess.run(['google-chrome', '--headless=new', '--disable-gpu', '--no-sandbox',
                        '--hide-scrollbars', '--force-device-scale-factor=2',
                        '--window-size=1080,1350', '--virtual-time-budget=8000',
                        f'--screenshot={out}',
                        f'http://localhost:{PORT}/out/{name}.html'],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print('rendered', name)
finally:
    srv.terminate()
