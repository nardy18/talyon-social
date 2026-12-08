"""Anteprima: fotogrammi della composizione a tempi scelti, in un foglio unico o a misura piena.

uso: python3 preview.py TEMPI OUT [colonne] [scala]
  TEMPI: elenco separato da virgole, es. 0,0.2,1.5
  scala 1 con una colonna = fotogramma a misura piena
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
out = sys.argv[2]
cols = int(sys.argv[3]) if len(sys.argv) > 3 else 4
scale = float(sys.argv[4]) if len(sys.argv) > 4 else 0.34

with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path=CHROME,
        args=['--force-color-profile=srgb', '--hide-scrollbars', '--allow-file-access-from-files'],
    )
    page = browser.new_page(viewport={'width': 1080, 'height': 1920}, device_scale_factor=1)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    page.goto(PAGINA)
    page.wait_for_function('window.__ready === true', timeout=30000)
    shots = []
    for t in times:
        page.evaluate('t => window.render(t)', t)
        shots.append((t, Image.open(io.BytesIO(page.screenshot(type='png'))).convert('RGB')))
    targets = page.evaluate('window.__targets')
    browser.close()

if errors:
    print('ERRORI:', errors[:5])
print('bersagli:', {k: [round(v[0]), round(v[1])] for k, v in targets.items()})

w, h = int(1080 * scale), int(1920 * scale)
rows = (len(shots) + cols - 1) // cols
sheet = Image.new('RGB', (cols * w + (cols + 1) * 8, rows * (h + 30) + 8), (40, 40, 40))
draw = ImageDraw.Draw(sheet)
for i, (t, im) in enumerate(shots):
    r, c = divmod(i, cols)
    x, y = 8 + c * (w + 8), 8 + r * (h + 30)
    sheet.paste(im if scale == 1 else im.resize((w, h), Image.LANCZOS), (x, y + 24))
    draw.text((x, y + 6), f'{t:.2f} s', fill=(255, 90, 90))
sheet.save(out, quality=90)
print('salvato', out, sheet.size)
