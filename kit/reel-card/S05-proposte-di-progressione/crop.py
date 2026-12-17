"""Ritagli a misura piena di alcuni fotogrammi, affiancati in un foglio.

uso: python3 crop.py TEMPI X0,Y0,X1,Y1 OUT
"""
import io
import os
import sys

from PIL import Image, ImageDraw
from pathlib import Path

from playwright.sync_api import sync_playwright

PAGINA = (Path(__file__).resolve().parent / 'composition.html').as_uri()
# Chrome se c'è, altrimenti il Chromium di Playwright (python3 -m playwright install chromium)
CHROME = '/usr/bin/google-chrome' if os.path.exists('/usr/bin/google-chrome') else None

times = [float(x) for x in sys.argv[1].split(',')]
box = tuple(int(v) for v in sys.argv[2].split(','))
out = sys.argv[3]

with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path=CHROME,
        args=['--force-color-profile=srgb', '--hide-scrollbars', '--allow-file-access-from-files'],
    )
    page = browser.new_page(viewport={'width': 1080, 'height': 1920}, device_scale_factor=1)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto(PAGINA)
    page.wait_for_function('window.__ready === true', timeout=30000)
    shots = []
    for t in times:
        page.evaluate('t => window.render(t)', t)
        im = Image.open(io.BytesIO(page.screenshot(type='png'))).convert('RGB')
        shots.append((t, im.crop(box)))
    browser.close()

if errors:
    print('ERRORI:', errors[:5])
w, h = box[2] - box[0], box[3] - box[1]
sheet = Image.new('RGB', (w + 16, len(shots) * (h + 30) + 8), (40, 40, 40))
d = ImageDraw.Draw(sheet)
for i, (t, im) in enumerate(shots):
    y = 8 + i * (h + 30)
    sheet.paste(im, (8, y + 24))
    d.text((8, y + 6), f'{t:.3f} s', fill=(255, 90, 90))
sheet.save(out, quality=92)
print('salvato', out, sheet.size)
