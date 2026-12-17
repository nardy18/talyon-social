"""Render di un pezzo del video: fotogrammi [start, end) a 60 fps, screenshot JPEG 92 dentro ffmpeg.

uso: python3 render.py START END USCITA.mp4
Il file si scrive con un nome temporaneo che finisce in .mp4 e si rinomina solo se ffmpeg esce con 0.
"""
import os
import subprocess
import sys
import time

from pathlib import Path

from playwright.sync_api import sync_playwright

PAGINA = (Path(__file__).resolve().parent / 'composition.html').as_uri()
# Chrome se c'è, altrimenti il Chromium di Playwright (python3 -m playwright install chromium)
CHROME = '/usr/bin/google-chrome' if os.path.exists('/usr/bin/google-chrome') else None

FPS = 60
start, end, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
tmp = out[:-4] + '.tmp.mp4'

ff = subprocess.Popen([
    'ffmpeg', '-hide_banner', '-loglevel', 'error', '-y',
    '-f', 'image2pipe', '-framerate', str(FPS), '-c:v', 'mjpeg', '-i', '-',
    '-vf', 'scale=in_range=pc:in_color_matrix=bt601:out_range=tv:out_color_matrix=bt709:flags=accurate_rnd+full_chroma_int,format=yuv420p',
    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-x264-params', 'aq-mode=3:aq-strength=0.9',
    '-g', '120', '-r', str(FPS),
    '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
    tmp,
], stdin=subprocess.PIPE)

t0 = time.time()
with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path=CHROME,
        args=['--force-color-profile=srgb', '--hide-scrollbars', '--allow-file-access-from-files'],
    )
    page = browser.new_page(viewport={'width': 1080, 'height': 1920}, device_scale_factor=1)
    page.goto(PAGINA)
    page.wait_for_function('window.__ready === true', timeout=30000)
    for i in range(start, end):
        page.evaluate('t => window.render(t)', i / FPS)
        ff.stdin.write(page.screenshot(type='jpeg', quality=92))
    browser.close()

ff.stdin.close()
code = ff.wait()
if code == 0:
    os.replace(tmp, out)
print(f'{out}: fotogrammi {start}-{end - 1}, {time.time() - t0:.1f} s, ffmpeg {code}')
sys.exit(code)
