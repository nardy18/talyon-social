"""Musica originale del reel «Talyon spiegato in breve» (113,5 s, 120 BPM).

Stessi strumenti del R05 (kit/reel-card/R05-lunedi-mattina-chi-seguire/music.py): cassa con coda lunga,
mani sul 2 e sul 4, hi-hat aperto in levare, basso a ottave che pompa, pad, arpeggi pizzicati.
Variante in la maggiore: La – Mi – Fa# m7 – Re maj7; dall'import (76 s) il giro parte da Fa# m7.
Battute da 2 s a partire da 0: i cambi di sezione cadono sul battito (37,0; 62,5; 76,0; 78,0; 100,0; 103,5; 109,5).

Le scene sono riprese vere, quindi i suoni dei gesti stanno al tempo preciso di tempi.json, non sulla griglia:
clic del mouse, tocchi del telefono, una nota che sale a ogni serie spuntata, due bip su «Sincronizzato»,
due campanelli su «Conferma» e su «Applica», cinque note sulle pillole, campanelli sul logo finale.

Forma:
  0–4      intro filtrata (pad e arpeggio), senza batteria, soffio che sale verso il builder;
  4–76     groove pieno; piatto e rullata ai cambi di sezione (telefono, revisione);
  76–78    import «in lavorazione»: via cassa e mani, resta l'attesa;
  78–102,5 groove, giro da Fa# m7;
  102,5–103,5 pausa prima del culmine, soffio che sale;
  103,5    colpo sul cambio di colori di StreetGym, poi il groove torna;
  109,5    logo: ultimo colpo, campanelli, accordo di La che si chiude e sfuma fino a 113,5.
"""
import json
import subprocess
import sys

import numpy as np
import pyloudnorm as pyln
from pedalboard import Compressor, Delay, HighpassFilter, Pedalboard, Reverb
from scipy.ndimage import minimum_filter1d
from scipy.io import wavfile
from scipy.signal import butter, resample_poly, sosfilt

SR = 48000
DUR = 113.5
TOT = int((DUR + 2.5) * SR)  # coda in più, poi si taglia
BEAT = 0.5
rng = np.random.default_rng(31)

tempi = json.load(open(sys.argv[2] if len(sys.argv) > 2 else 'tempi.json'))
GESTI = tempi['gesti']


def midi(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def sos(kind, f, order=2):
    return butter(order, f, btype=kind, fs=SR, output='sos')


def add(buf, t, sig, gain=1.0):
    a = int(round(t * SR))
    if a >= TOT or a + len(sig) <= 0:
        return
    s0 = max(0, -a)
    b = min(TOT, a + len(sig))
    buf[a + s0:b] += gain * sig[s0: b - a]


def env_adsr(n, a=0.004, d=0.1, s=0.7, r=0.03, hold=None):
    t = np.arange(n) / SR
    hold = hold if hold is not None else n / SR
    e = np.where(t < a, t / a, s + (1 - s) * np.exp(-(t - a) / d))
    rel = np.clip(1 - (t - hold) / r, 0, 1)
    return e * np.where(t > hold, rel, 1)


# ---------- strumenti (come nel R05) ----------
def kick():
    n = int(0.48 * SR)
    t = np.arange(n) / SR
    f = 47 + 115 * np.exp(-t / 0.026)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.20) * (1 - np.exp(-t / 0.0012))
    body = np.tanh(1.6 * body) / np.tanh(1.6)
    click_ = sosfilt(sos('highpass', 2500), rng.standard_normal(n)) * np.exp(-t / 0.0035) * 0.35
    return body + click_


def clap():
    n = int(0.32 * SR)
    t = np.arange(n) / SR
    noise = sosfilt(sos('bandpass', [900, 3800]), rng.standard_normal(n))
    e = np.zeros(n)
    for k, off in enumerate([0.0, 0.009, 0.018, 0.027]):
        tt = t - off
        e += np.where(tt >= 0, np.exp(-np.clip(tt, 0, None) / (0.0045 if k < 3 else 0.075)), 0)
    return noise * e * 0.9


def snare(vel=1.0):
    n = int(0.22 * SR)
    t = np.arange(n) / SR
    noise = sosfilt(sos('bandpass', [1400, 7000]), rng.standard_normal(n)) * np.exp(-t / 0.07)
    tone = np.sin(2 * np.pi * 196 * t) * np.exp(-t / 0.05) * 0.4
    return (noise + tone) * vel


def hat(open_=False, vel=1.0):
    n = int((0.26 if open_ else 0.06) * SR)
    t = np.arange(n) / SR
    noise = sosfilt(sos('highpass', 7200 if open_ else 9000, 4), rng.standard_normal(n))
    ring = sosfilt(sos('bandpass', [8500, 11000]), rng.standard_normal(n)) * 0.6
    dec = 0.085 if open_ else 0.018
    return (noise + ring) * np.exp(-t / dec) * vel


def crash():
    n = int(1.6 * SR)
    t = np.arange(n) / SR
    noise = sosfilt(sos('highpass', 4800, 4), rng.standard_normal(n))
    metal = sum(np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28)) for f in (3120, 4470, 5893, 7311, 8840)) * 0.08
    return (noise + metal) * np.exp(-t / 0.55) * (1 - np.exp(-t / 0.002))


def pluck(m, dur=0.30, bright=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f0 = midi(m)
    out = np.zeros(n)
    h = 1
    while h * f0 < 9000 and h <= 40:
        out += (1.0 / h) * np.sin(2 * np.pi * h * f0 * t) * np.exp(-t * (7 + 16 * h / bright))
        h += 1
    return out * (1 - np.exp(-t / 0.0015)) * 0.6


def pad_note(m, dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for cents in (-7, 0, 7):
        f = midi(m) * 2 ** (cents / 1200)
        ph = (f * t + rng.uniform()) % 1.0
        out += 2 * ph - 1
    out = sosfilt(sos('lowpass', 2100, 2), out / 3)
    return out * env_adsr(n, a=0.06, d=0.5, s=0.75, r=0.12, hold=dur - 0.12)


def bass_note(m, dur, vel=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = midi(m)
    ph = (f * t) % 1.0
    saw = sosfilt(sos('lowpass', 1100, 2), 2 * ph - 1)
    sub = np.sin(2 * np.pi * (f / 2) * t)
    e = env_adsr(n, a=0.003, d=0.09, s=0.55, r=0.025, hold=dur - 0.025)
    return (0.55 * np.tanh(1.8 * saw) + 0.75 * sub) * e * vel


def chime(m, dur=1.8):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = midi(m)
    out = np.zeros(n)
    for ratio, amp, dec in ((1, 1.0, 0.9), (2.0, 0.35, 0.5), (3.01, 0.18, 0.3), (4.2, 0.09, 0.2)):
        out += amp * np.sin(2 * np.pi * f * ratio * t) * np.exp(-t / dec)
    return out * (1 - np.exp(-t / 0.002)) * 0.5


def riser(dur=0.7):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = t / dur
    noise = rng.standard_normal(n)
    out = np.zeros(n)
    for k, (lo, hi) in enumerate([(1500, 3500), (3000, 7000), (6000, 12000)]):
        band = sosfilt(sos('bandpass', [lo, hi]), noise)
        out += band * np.clip((x - k * 0.25) / 0.6, 0, 1)
    rev = crash()[: n][::-1] * 0.6
    return (out * x ** 2.2 + rev) * 0.5


def impact(dur=1.2):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 38 + 70 * np.exp(-t / 0.08)
    boom = np.tanh(1.4 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.45))
    noise = sosfilt(sos('lowpass', 1800), rng.standard_normal(n)) * np.exp(-t / 0.12) * 0.5
    return (0.9 * boom + noise) * (1 - np.exp(-t / 0.002))


def click():
    """Clic del mouse: un colpo secco e corto, poco acuto."""
    n = int(0.07 * SR)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * 620 * t) * np.exp(-t / 0.010)
    snap = sosfilt(sos('bandpass', [1800, 6000]), rng.standard_normal(n)) * np.exp(-t / 0.004) * 0.7
    return (body * 0.7 + snap) * (1 - np.exp(-t / 0.0006))


def tap():
    """Tocco sul telefono: più morbido e più basso del clic."""
    n = int(0.09 * SR)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * 330 * t) * np.exp(-t / 0.018)
    air = sosfilt(sos('bandpass', [900, 3000]), rng.standard_normal(n)) * np.exp(-t / 0.006) * 0.4
    return (body * 0.8 + air) * (1 - np.exp(-t / 0.001))


def beep(m, dur=0.09):
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = np.sin(2 * np.pi * midi(m) * t) + 0.25 * np.sin(2 * np.pi * 2 * midi(m) * t)
    return s * env_adsr(n, a=0.003, d=0.05, s=0.6, r=0.03, hold=dur - 0.03) * 0.5


# ---------- partitura ----------
PAD = {'A': [57, 61, 64, 68], 'E': [59, 64, 68, 71], 'F#m7': [57, 61, 64, 66], 'Dmaj7': [57, 61, 62, 66], 'Bm7': [59, 62, 66, 69]}


def ladder(pcs, lo=66, n=8):
    out, m = [], lo
    while len(out) < n:
        if m % 12 in pcs:
            out.append(m)
        m += 1
    return out


LADDER = {'A': ladder({9, 1, 4, 8}), 'E': ladder({4, 8, 11, 6}), 'F#m7': ladder({6, 9, 1, 4}),
          'Dmaj7': ladder({2, 6, 9, 1}), 'Bm7': ladder({11, 2, 6, 9})}
ROOT = {'A': 45, 'E': 40, 'F#m7': 42, 'Dmaj7': 38, 'Bm7': 47}
ARP = [0, 2, 1, 3, 2, 4, 3, 5, 0, 2, 4, 2, 5, 4, 6, 4]

# accordi: (inizio, fine, accordo)
SEG = [(0, 2, 'A'), (2, 4, 'E')]
GIRO1 = ['A', 'E', 'F#m7', 'Dmaj7']
GIRO2 = ['F#m7', 'Dmaj7', 'A', 'E']
for k, b in enumerate(range(2, 38)):  # 4–76 s
    SEG.append((2 * b, 2 * b + 2, GIRO1[k % 4]))
for k, b in enumerate(range(38, 50)):  # 76–100 s
    SEG.append((2 * b, 2 * b + 2, GIRO2[k % 4]))
SEG += [(100, 102, 'Dmaj7'), (102, 103.5, 'E'), (103.5, 106, 'A'), (106, 108, 'Dmaj7'), (108, 109.5, 'E'), (109.5, 116, 'A')]


def chord_at(t):
    for a, b, c in SEG:
        if a <= t < b:
            return c
    return 'A'


def in_any(t, spans):
    return any(a <= t < b for a, b in spans)


DRUMS_OFF = [(0, 4.0), (102.5, 103.5), (110.0, 200)]      # niente batteria
KICK_OFF = [(76.0, 78.0)]                                   # attesa dell'import
FILL_AT = [36.5, 62.0, 75.5, 99.5]                          # rullata in levare prima del cambio
CRASH_AT = [4.0, 20.0, 37.0, 62.5, 78.0, 90.0, 100.0, 103.5]
READ = [(62.4, 67.5), (78.1, 86.6), (90.8, 95.8)]           # schermate fitte: arpeggio più basso

tracks = {k: np.zeros(TOT) for k in ('kick', 'clap', 'hats', 'crash', 'bass', 'pad', 'arp', 'fx', 'hit', 'ui')}
kick_times = []

nbeats = int(110.0 / BEAT)
for i in range(nbeats):
    tb = i * BEAT
    beat = i % 4
    if in_any(tb, DRUMS_OFF):
        continue
    if not in_any(tb, KICK_OFF):
        add(tracks['kick'], tb, kick(), 1.0)
        kick_times.append(tb)
    fill = any(abs(tb - f) < 1e-6 for f in FILL_AT)
    if fill:
        for j, v in enumerate((0.45, 0.6, 0.78, 0.95)):
            add(tracks['clap'], tb + j * 0.125, snare(v), 0.9)
    elif beat in (1, 3) and tb >= 8.0 and not in_any(tb, KICK_OFF):
        add(tracks['clap'], tb, clap(), 1.0)
    add(tracks['hats'], tb + 0.25, hat(True, 0.9 if beat % 2 else 0.75))
    if tb >= 12.0:
        for s16, v in ((0, 0.35), (1, 0.22), (3, 0.30)):
            add(tracks['hats'], tb + s16 * 0.125, hat(False, v))
    ch = chord_at(tb + 0.01)
    bv = 0.55 if in_any(tb, KICK_OFF) else 1.0
    add(tracks['bass'], tb + 0.004, bass_note(ROOT[ch], 0.15, 0.85 * bv))
    add(tracks['bass'], tb + 0.25, bass_note(ROOT[ch] + 12, 0.21, bv))
# l'ultimo colpo sul logo
add(tracks['kick'], 109.5, kick(), 1.0)
kick_times.append(109.5)
add(tracks['bass'], 109.504, bass_note(ROOT['A'], 1.6, 0.9))
for t in CRASH_AT + [109.5]:
    add(tracks['crash'], t, crash(), 1.0 if t in (4.0, 103.5, 109.5) else 0.8)

# pad: un accordo per segmento (l'ultimo lungo, che sfuma)
for a, b, c in SEG:
    if a >= DUR + 2:
        continue
    for note in PAD[c]:
        add(tracks['pad'], a, pad_note(note, min(b, DUR + 2) - a), 1.0)

# arpeggio in sedicesimi, più leggero nelle schermate fitte, solo ottavi nell'intro e sul finale
for i in range(int(111.5 / 0.125)):
    ts = i * 0.125
    step = i % 16
    if (ts < 4.0 or ts >= 109.5) and step % 2:
        continue
    if 102.5 <= ts < 103.5:
        continue
    ch = chord_at(ts + 0.001)
    m = LADDER[ch][ARP[step]]
    vel = 1.0 if step % 4 == 0 else (0.78 if step % 2 == 0 else 0.62)
    if in_any(ts, READ):
        vel *= 0.6
    if ts >= 109.5:
        vel *= max(0.0, 1 - (ts - 109.5) / 2.0)
    add(tracks['arp'], ts, pluck(m, 0.32, 1.0 + 0.3 * (step % 4 == 0)), vel)

# ---------- i gesti (da tempi.json) ----------
spunte = [g['a'] for g in GESTI if g['tipo'] == 'spunta']
for g in GESTI:
    if g['tipo'] == 'clic':
        add(tracks['ui'], g['a'], click(), 1.0)
    elif g['tipo'] == 'tocco':
        add(tracks['ui'], g['a'], tap(), 1.0)
for t, m in zip(spunte, (81, 85, 88)):  # una nota che sale a ogni serie spuntata
    add(tracks['fx'], t, pluck(m, 0.6, 1.5), 0.6)
    add(tracks['fx'], t + 0.06, pluck(m + 12, 0.5, 1.5), 0.25)
# «Sincronizzato» (60,23 s): due bip brevi
add(tracks['ui'], 60.23, beep(88), 0.9)
add(tracks['ui'], 60.36, beep(93), 0.9)
# «Conferma» (73,27) e «Applica» (84,0): due campanelli
for t0, notes in ((73.30, (81, 85)), (84.03, (85, 88))):
    for i, m in enumerate(notes):
        add(tracks['fx'], t0 + i * 0.09, chime(m, 1.3), 0.34 - i * 0.05)
# il colpo sul cambio di colori (103,5), dopo il soffio che sale
add(tracks['fx'], 102.75, riser(0.75), 1.0)
add(tracks['hit'], 103.5, impact(), 0.75)
for i, m in enumerate((81, 85, 88)):
    add(tracks['fx'], 103.55 + i * 0.045, chime(m, 1.4), 0.38 - i * 0.06)
# le cinque pillole di «E molto altro»
for t, m in zip((105.65, 105.90, 106.13, 106.43, 106.73), (76, 80, 83, 85, 88)):
    add(tracks['fx'], t, pluck(m, 0.45, 1.6), 0.5)
# soffio prima del builder e campanelli sul logo finale
add(tracks['fx'], 3.3, riser(0.70), 0.8)
for i, m in enumerate((81, 85, 88, 92)):
    add(tracks['fx'], 109.55 + i * 0.045, chime(m, 2.4), 0.55 - i * 0.06)

# ---------- pompa (sidechain) ----------
duck = np.ones(TOT)
win = np.arange(int(-0.002 * SR), int(0.45 * SR)) / SR
g_win = 1 - (1 - (1 - np.exp(-np.clip(win, 0, None) / 0.11))) * np.clip((win + 0.002) / 0.004, 0, 1)
for tk in kick_times:
    i0 = int(round(tk * SR)) + int(-0.002 * SR)
    a, b = max(0, i0), min(TOT, i0 + len(win))
    if a < b:
        duck[a:b] = np.minimum(duck[a:b], g_win[a - i0:b - i0])


def pump(x, depth):
    return x * (1 - depth * (1 - duck))


def fx(board, x):
    return board(x.astype(np.float32)[None, :], SR)[0].astype(np.float64)


def sweep_lowpass(x, t_end, f0=500.0, f1=9000.0, block=0.05):
    """Intro filtrata: il passa-basso si apre da f0 a f1 fino a t_end (a blocchi, con stato)."""
    from scipy.signal import sosfilt_zi
    out = x.copy()
    n_end = int(t_end * SR)
    bs = int(block * SR)
    zi = None
    for a in range(0, n_end, bs):
        b = min(n_end, a + bs)
        f = f0 * (f1 / f0) ** (a / n_end)
        s = sos('lowpass', f, 2)
        if zi is None:
            zi = sosfilt_zi(s) * x[a]
        out[a:b], zi = sosfilt(s, x[a:b], zi=zi)
    return out


mixL = np.zeros(TOT)
mixR = np.zeros(TOT)


def place(x, gain, pan=0.0):
    global mixL, mixR
    mixL += x * gain * np.sqrt(0.5 * (1 - pan))
    mixR += x * gain * np.sqrt(0.5 * (1 + pan))


place(tracks['kick'], 0.95)
place(tracks['hit'], 0.55)
place(pump(tracks['bass'], 0.55), 0.42)
clap_w = tracks['clap'] + 0.35 * fx(Pedalboard([Reverb(room_size=0.28, damping=0.5, wet_level=1.0, dry_level=0.0, width=1.0)]), tracks['clap'])
place(clap_w, 0.34)
hats = tracks['hats']
place(hats, 0.16, -0.18)
place(sosfilt(sos('highpass', 6000), np.roll(hats, int(0.011 * SR))), 0.10, 0.25)
place(tracks['crash'], 0.10, 0.1)
pad = sweep_lowpass(pump(tracks['pad'], 0.6), 4.0)
pad_rev = fx(Pedalboard([Reverb(room_size=0.6, damping=0.4, wet_level=1.0, dry_level=0.0, width=1.0)]), pad)
place(pad, 0.05, -0.25)
place(pad, 0.05, 0.25)
place(pad_rev, 0.035)
arp = sweep_lowpass(pump(tracks['arp'], 0.35), 4.0, 700.0)
arp_dl = fx(Pedalboard([Delay(delay_seconds=0.375, feedback=0.28, mix=1.0)]), arp)
arp_rev = fx(Pedalboard([Reverb(room_size=0.45, damping=0.45, wet_level=1.0, dry_level=0.0, width=1.0)]), arp)
place(arp, 0.2)
place(arp_dl, 0.055, -0.6)
place(np.roll(arp_dl, int(0.1875 * SR)), 0.045, 0.6)
place(arp_rev, 0.045)
fxr = tracks['fx'] + 0.4 * fx(Pedalboard([Reverb(room_size=0.7, wet_level=1.0, dry_level=0.0, width=1.0)]), tracks['fx'])
place(fxr, 0.22)
ui = tracks['ui'] + 0.25 * fx(Pedalboard([Reverb(room_size=0.25, wet_level=1.0, dry_level=0.0, width=0.8)]), tracks['ui'])
place(ui, 0.14, 0.08)

stereo = np.stack([mixL, mixR]).astype(np.float32)
master = Pedalboard([
    HighpassFilter(cutoff_frequency_hz=28),
    Compressor(threshold_db=-18, ratio=2.2, attack_ms=12, release_ms=140),
])
out = master(stereo, SR).astype(np.float64)[:, : int(DUR * SR)]
# niente sopra i 15,5 kHz: l'AAC taglia lì, e i transitori tagliati dal codec superano il picco
out = sosfilt(sos('lowpass', 15500, 4), out, axis=1)

# sfumato finale: da 112,0 a 113,5
n0, n1 = int(112.0 * SR), int(DUR * SR)
fade = np.ones(out.shape[1])
fade[n0:n1] = np.cos(np.linspace(0, np.pi / 2, n1 - n0)) ** 2
out *= fade


def tp_limit(x, ceiling_db=-3.5, look=0.0025, rel=0.06):
    """Limitatore sul picco vero (sovracampionato 4 volte), con anticipo e rilascio morbido."""
    ceil = 10 ** (ceiling_db / 20)
    os4 = resample_poly(x, 4, 1, axis=1)
    pk = np.abs(os4).max(axis=0)[: 4 * x.shape[1]].reshape(-1, 4).max(axis=1)
    g = np.minimum(1.0, ceil / np.maximum(pk, 1e-9))
    g = minimum_filter1d(g, size=2 * int(look * SR) + 1)
    a = np.exp(-1 / (rel * SR))
    sm = np.empty_like(g)
    cur = 1.0
    for i in range(len(g)):
        gi = g[i]
        cur = gi if gi < cur else a * cur + (1 - a) * gi
        sm[i] = cur
    return x * sm


meter = pyln.Meter(SR)
lufs = meter.integrated_loudness(out.T)
for _ in range(3):
    out = out * (10 ** ((-14.0 - meter.integrated_loudness(out.T)) / 20))
    out = tp_limit(out)
lufs2 = meter.integrated_loudness(out.T)
path = sys.argv[1] if len(sys.argv) > 1 else 'musica.wav'
wavfile.write(path, SR, (np.clip(out.T, -1, 1) * 32767).astype(np.int16))
print(f'LUFS prima {lufs:.2f}, dopo {lufs2:.2f}, durata {out.shape[1] / SR:.3f} s, picco {20 * np.log10(np.abs(out).max()):.2f} dBFS')
r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                   capture_output=True, text=True)
print('\n'.join(l for l in r.stderr.splitlines()[-12:] if any(k in l for k in ('I:', 'Peak', 'LRA:'))))
