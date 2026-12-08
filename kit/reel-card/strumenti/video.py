"""Video finito di un reel nello stile «card che si trasforma», con i controlli.

uso: python3 kit/reel-card/strumenti/video.py PROGETTO USCITA NN --copertina SECONDI [--durata 28]
                                              [--sorgenti kit/reel-card/RNN-slug] [--solo-controlli]

PROGETTO  cartella del progetto (composition.html, music.py, render.py…), es. /tmp/reel-07
USCITA    cartella del reel nel repository, es. reel/R07-il-record-lo-confermi-tu
NN        numero del reel a due cifre (07): il video si chiama talyon-reelNN.mp4

In ordine: la musica (music.py), il render in due metà in parallelo (render.py), l'unione con -c copy e l'audio
in AAC 256k con -c:v copy. Poi i controlli: formato, fotogrammi e durata, volume (−14 LUFS) e picco vero (sotto
−1 dB), il giro senza stacchi (l'ultimo fotogramma come il primo), la giunta tra le due metà, i testi dentro le
zone sicure di Instagram e dentro la card. Infine la copertina (il fotogramma a SECONDI, preso dalla pagina, che
deve stare nel ritaglio 3:4 della griglia) e il foglio controllo.jpg (un fotogramma al secondo con le zone sicure).
Con --sorgenti copia i sorgenti del progetto nel kit. Con --solo-controlli non rifà musica e render: controlla il
video che c'è già in USCITA.
Esce con 0 solo se tutto va bene.
"""
import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

FPS = 60
W, H = 1080, 1920
SAFE = {'l': 65, 'r': 1015, 't': 269, 'b': 1248}   # 6% ai lati, 14% in alto, 35% in basso
GRID = (240, 1680)                                    # ritaglio 3:4 della griglia del profilo
CHROME = '/usr/bin/google-chrome' if os.path.exists('/usr/bin/google-chrome') else None
SORGENTI = ('composition.html', 'music.py', 'render.py', 'preview.py', 'crop.py', 'LEGGIMI.txt')

problemi = []


def esito(ok, testo):
    print(('ok    ' if ok else 'NO    ') + testo)
    if not ok:
        problemi.append(testo)


def esegui(cmd, cwd=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-2000:], r.stderr[-2000:])
    return r


def fotogrammi_grigi(video, indici):
    """I fotogrammi con quegli indici, in scala di grigi (numpy, float)."""
    sel = '+'.join(f'eq(n\\,{i})' for i in indici)
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(video), '-vf', f"select='{sel}'", '-vsync', '0',
                          '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], capture_output=True).stdout
    a = np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)
    return dict(zip(sorted(indici), a))


def diff(a, b):
    return float(np.abs(a - b).mean())


# Testi visibili fuori dalle zone sicure o fuori dalla card ferma, al tempo t
JS_TESTI = """
(t) => {
  const boxAt = tt => { window.render(tt); const r = document.getElementById('box').getBoundingClientRect();
                        return [r.left, r.top, r.right, r.bottom]; };
  const dopo = boxAt(t + 0.03);
  const ora = boxAt(t);
  const ferma = ora.every((v, i) => Math.abs(v - dopo[i]) < 0.5);
  const eff = el => {
    let o = 1;
    for (let e = el; e && e.id !== 'stage'; e = e.parentElement) {
      const cs = getComputedStyle(e);
      if (cs.display === 'none' || cs.visibility === 'hidden') return 0;
      o *= parseFloat(cs.opacity);
    }
    return o;
  };
  const out = [];
  for (const el of document.querySelectorAll('#stage *')) {
    const proprio = Array.from(el.childNodes).some(n => n.nodeType === 3 && n.textContent.trim());
    if (!proprio) continue;
    const o = eff(el);
    if (o < 0.05) continue;
    const rg = document.createRange();
    rg.selectNodeContents(el);
    const r = rg.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    const testo = el.textContent.trim().replace(/\\s+/g, ' ').slice(0, 48);
    const inScena = !!el.closest('.scene');
    // le scene sono ritagliate sulla card: di un testo in scena conta solo la parte dentro la card
    let [vl, vt, vr, vb] = [r.left, r.top, r.right, r.bottom];
    if (inScena) {
      vl = Math.max(vl, ora[0]); vt = Math.max(vt, ora[1]); vr = Math.min(vr, ora[2]); vb = Math.min(vb, ora[3]);
      if (vr - vl < 1 || vb - vt < 1) continue;
    }
    if (vl < %(l)d || vr > %(r)d || vt < %(t)d || vb > %(b)d)
      out.push(['fuori dalle zone sicure', testo, Math.round(vl), Math.round(vt), Math.round(vr), Math.round(vb)]);
    if (ferma && o > 0.5 && inScena) {
      const [l, tp, rr, bb] = ora;
      if (r.left < l + 2 || r.right > rr - 2 || r.top < tp + 2 || r.bottom > bb - 2)
        out.push(['esce dalla card', testo, Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)]);
    }
  }
  return out;
}
""" % SAFE


def persistenti(trovati, minimo=3):
    """I problemi dei testi che durano almeno `minimo` campioni di fila (0,1 s l'uno).

    trovati: {(tipo, testo): [(campione, riquadro), …]} in ordine di campione. Un testo tagliato per un istante,
    mentre entra o mentre la card cambia misura, è voluto e non conta.
    Restituisce [(inizio in s, durata in s, tipo, testo, riquadro)] ordinati per inizio.
    """
    seri = []
    for (tipo, testo), campioni in trovati.items():
        corsa, inizio = 1, campioni[0]
        migliore = (1, campioni[0])
        for prima, dopo in zip(campioni, campioni[1:]):
            if dopo[0] == prima[0] + 1:
                corsa += 1
            else:
                corsa, inizio = 1, dopo
            if corsa > migliore[0]:
                migliore = (corsa, inizio)
        if migliore[0] >= minimo:
            seri.append((migliore[1][0] / 10, migliore[0] / 10, tipo, testo, migliore[1][1]))
    return sorted(seri)


def controlla_pagina(progetto, durata, copertina, uscita):
    """Testi nelle zone sicure e nella card (ogni 0,1 s), poi la copertina dalla pagina."""
    from playwright.sync_api import sync_playwright
    pagina = (progetto / 'composition.html').as_uri()
    trovati = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME,
                                    args=['--force-color-profile=srgb', '--hide-scrollbars', '--allow-file-access-from-files'])
        page = browser.new_page(viewport={'width': W, 'height': H}, device_scale_factor=1)
        errori = []
        page.on('pageerror', lambda e: errori.append(str(e)))
        page.goto(pagina)
        page.wait_for_function('window.__ready === true', timeout=30000)
        for k in range(int(round(durata * 10))):
            t = k / 10
            for tipo, testo, *r in page.evaluate(JS_TESTI, t):
                trovati.setdefault((tipo, testo), []).append((k, r))
        esito(not errori, 'pagina senza errori' + (f': {errori[:2]}' if errori else ''))
        page.evaluate('t => window.render(t)', copertina)
        box = page.evaluate("() => { const r = document.getElementById('box').getBoundingClientRect(); return [r.top, r.bottom]; }")
        img = Image.open(io.BytesIO(page.screenshot(type='png'))).convert('RGB')
        img.save(uscita / 'copertina.jpg', quality=92)
        browser.close()
    seri = persistenti(trovati)
    for a, durata_s, tipo, testo, r in seri:
        esito(False, f'testo {tipo} da {a:.1f} s per {durata_s:.1f} s: «{testo}» (riquadro {r})')
    if not seri:
        esito(True, 'testi dentro le zone sicure e dentro la card')
    esito(GRID[0] <= box[0] and box[1] <= GRID[1],
          f'copertina a {copertina} s: la card (y {box[0]:.0f}–{box[1]:.0f}) sta nel ritaglio 3:4 (y {GRID[0]}–{GRID[1]})')


def foglio_controllo(video, durata, uscita):
    """Un fotogramma al secondo (a metà di ogni secondo) con le zone sicure, in un foglio."""
    sc = 0.25
    w, h = int(W * sc), int(H * sc)
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', '0.5', '-i', str(video), '-vf', f'fps=1,scale={w}:{h}:flags=area',
                          '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
    n = len(raw) // (w * h * 3)
    cols = 7
    rows = (n + cols - 1) // cols
    foglio = Image.new('RGB', (cols * w + (cols + 1) * 6, rows * (h + 24) + 6), (40, 40, 40))
    d = ImageDraw.Draw(foglio)
    for i in range(n):
        im = Image.frombytes('RGB', (w, h), raw[i * w * h * 3:(i + 1) * w * h * 3])
        dr = ImageDraw.Draw(im)
        for y in (SAFE['t'], SAFE['b']):
            dr.line([(0, y * sc), (w, y * sc)], fill=(230, 40, 40), width=1)
        for x in (SAFE['l'], SAFE['r']):
            dr.line([(x * sc, 0), (x * sc, h)], fill=(230, 40, 40), width=1)
        r, c = divmod(i, cols)
        x, y = 6 + c * (w + 6), 6 + r * (h + 24)
        foglio.paste(im, (x, y + 18))
        d.text((x, y + 3), f'{i + 0.5:.1f} s', fill=(255, 110, 110))
    foglio.save(uscita / 'controllo.jpg', quality=88)
    print(f'      controllo.jpg: {n} fotogrammi, uno al secondo, con le zone sicure in rosso')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('progetto')
    ap.add_argument('uscita')
    ap.add_argument('nn')
    ap.add_argument('--copertina', type=float, required=True)
    ap.add_argument('--durata', type=float, default=28.0)
    ap.add_argument('--sorgenti')
    ap.add_argument('--solo-controlli', action='store_true')
    a = ap.parse_args()

    progetto, uscita = Path(a.progetto).resolve(), Path(a.uscita).resolve()
    if not re.fullmatch(r'\d\d', a.nn):
        sys.exit('NN deve avere due cifre, es. 07')
    uscita.mkdir(parents=True, exist_ok=True)
    tmp = progetto / 'out'
    tmp.mkdir(exist_ok=True)
    finale = uscita / f'talyon-reel{a.nn}.mp4'
    n = int(round(a.durata * FPS))
    meta = n // 2

    if not a.solo_controlli:
        r = esegui([sys.executable, 'music.py', str(tmp / 'musica.wav')], cwd=progetto)
        if r.returncode != 0:
            sys.exit('la musica non è uscita (music.py)')
        print(r.stdout.strip())
        parti = [tmp / 'part1.mp4', tmp / 'part2.mp4']
        procs = [subprocess.Popen([sys.executable, 'render.py', str(s), str(e), str(f)], cwd=progetto)
                 for s, e, f in ((0, meta, parti[0]), (meta, n, parti[1]))]
        if any(pr.wait() != 0 for pr in procs):
            sys.exit('il render non è riuscito (render.py)')
        (tmp / 'lista.txt').write_text(''.join(f"file '{f}'\n" for f in parti))
        unito = tmp / 'video.tmp.mp4'
        if esegui(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0',
                   '-i', str(tmp / 'lista.txt'), '-c', 'copy', str(unito)]).returncode != 0:
            sys.exit("l'unione delle due metà non è riuscita")
        prov = uscita / f'talyon-reel{a.nn}.tmp.mp4'
        if esegui(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', str(unito), '-i', str(tmp / 'musica.wav'),
                   '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-shortest',
                   '-movflags', '+faststart', str(prov)]).returncode != 0:
            sys.exit("l'audio non è entrato nel video")
        os.replace(prov, finale)
        unito.unlink()
    if not finale.exists():
        sys.exit(f'manca {finale}')

    # formato, fotogrammi, durata
    info = json.loads(esegui(['ffprobe', '-v', 'error', '-count_frames', '-show_streams', '-show_format', '-of', 'json',
                              str(finale)]).stdout)
    v = next(s for s in info['streams'] if s['codec_type'] == 'video')
    au = [s for s in info['streams'] if s['codec_type'] == 'audio']
    esito((v['width'], v['height'], v['codec_name'], v['pix_fmt'], v['r_frame_rate']) == (W, H, 'h264', 'yuv420p', '60/1'),
          f"video {v['width']}×{v['height']} {v['codec_name']} {v['pix_fmt']} a {v['r_frame_rate']}")
    esito(int(v['nb_read_frames']) == n, f"fotogrammi {v['nb_read_frames']} (attesi {n})")
    dur = float(info['format']['duration'])
    esito(abs(dur - a.durata) < 0.03, f'durata {dur:.3f} s (attesa {a.durata:.3f})')
    esito(len(au) == 1 and au[0]['codec_name'] == 'aac' and au[0]['sample_rate'] == '48000' and au[0]['channels'] == 2,
          'audio AAC 48 kHz stereo')
    mb = os.path.getsize(finale) / 1e6
    esito(mb < 100, f'peso {mb:.1f} MB')

    # volume e picco vero
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(finale), '-af', 'ebur128=peak=true:framelog=quiet',
                        '-f', 'null', '-'], capture_output=True, text=True).stderr
    somm = r[r.rfind('Summary:'):]
    lufs = float(re.search(r'I:\s+(-?[\d.]+) LUFS', somm).group(1))
    picco = float(re.search(r'True peak:\s+Peak:\s+(-?[\d.]+|-inf) dBFS', somm).group(1))
    esito(-14.5 <= lufs <= -13.5, f'volume {lufs:.1f} LUFS (atteso −14)')
    esito(picco <= -1.0, f'picco vero {picco:.1f} dBFS (sotto −1)')

    # giro senza stacchi e giunta tra le due metà
    f = fotogrammi_grigi(finale, [0, 1, n - 2, n - 1, meta - 2, meta - 1, meta, meta + 1])
    giro, rif = diff(f[n - 1], f[0]), max(diff(f[0], f[1]), diff(f[n - 2], f[n - 1]))
    esito(giro <= max(0.3, 4 * rif), f'giro: ultimo → primo {giro:.3f} (vicini {rif:.3f})')
    giunta = diff(f[meta - 1], f[meta])
    vicini = max(diff(f[meta - 2], f[meta - 1]), diff(f[meta], f[meta + 1]))
    esito(giunta <= max(0.3, 3 * vicini), f'giunta {meta - 1} → {meta}: {giunta:.3f} (vicini {vicini:.3f})')

    controlla_pagina(progetto, a.durata, a.copertina, uscita)
    foglio_controllo(finale, a.durata, uscita)

    if a.sorgenti:
        dest = Path(a.sorgenti).resolve()
        (dest / 'fonts').mkdir(parents=True, exist_ok=True)
        for nome in SORGENTI:
            if (progetto / nome).exists():
                shutil.copy2(progetto / nome, dest / nome)
        for font in (progetto / 'fonts').iterdir():
            shutil.copy2(font, dest / 'fonts' / font.name)
        print(f'      sorgenti copiati in {dest}')

    print()
    if problemi:
        print(f'{len(problemi)} problemi: il video non va ancora bene.')
        sys.exit(1)
    print(f'Tutto a posto: {finale.name}, copertina.jpg e controllo.jpg in {uscita}')


if __name__ == '__main__':
    main()
