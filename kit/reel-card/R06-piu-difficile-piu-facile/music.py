"""Musica originale del reel R06 «Più dura, più facile» (28 s, 120 BPM, loop perfetto).

Stile del riferimento misurato: house luminosa, cassa su ogni battito con coda lunga, mani sul 2 e sul 4,
hi-hat aperto in levare, sedicesimi leggeri, basso che pompa, arpeggi pizzicati in sedicesimi.
Variante del R06, in la minore: La m – Fa – Do – Sol (tre volte, con Re m7 prima della frase finale), Do sotto
«Cosa cambiare, lo decidi tu.» (22,25 s), Fa maj7 sul logo e Sol sulla chiusura, che torna al La m dell'inizio.
Note che salgono quando entrano il riepilogo e le serie, due note che salgono sulla serie più dura, due che
scendono sulle più facili, un bicordo sulla diversa; un clic a ogni clic del cursore.

Battiti a 0,25 + 0,5·k s (k = 0..55): la prima cassa cade quando la pillola si posa.
Si suonano due giri di fila e si tiene il secondo: code di riverbero e delay girano nel loop.
"""
import subprocess
import sys

import numpy as np
import pyloudnorm as pyln
from pedalboard import Compressor, Delay, HighpassFilter, Pedalboard, Reverb
from scipy.ndimage import minimum_filter1d
from scipy.signal import resample_poly
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

SR = 48000
LOOP = 28.0
N = int(LOOP * SR)
TOT = 2 * N  # due giri
BEAT = 0.5
rng = np.random.default_rng(31)


def midi(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def sos(kind, f, order=2):
    return butter(order, f, btype=kind, fs=SR, output='sos')


def add(buf, t, sig, gain=1.0):
    """Somma un suono nel buffer di due giri, a partire dal tempo t (in s, anche oltre il primo giro)."""
    i0 = int(round(t * SR))
    for rep in (0, N):  # lo stesso evento in tutti e due i giri
        a = i0 + rep
        if a >= TOT:
            continue
        b = min(TOT, a + len(sig))
        buf[a:b] += gain * sig[: b - a]
        if a + len(sig) > TOT and rep == N:  # la coda dell'ultimo giro torna all'inizio
            rest = sig[b - a:]
            buf[: len(rest)] += gain * rest


def env_adsr(n, a=0.004, d=0.1, s=0.7, r=0.03, hold=None):
    t = np.arange(n) / SR
    hold = hold if hold is not None else n / SR
    e = np.where(t < a, t / a, s + (1 - s) * np.exp(-(t - a) / d))
    rel = np.clip(1 - (t - hold) / r, 0, 1)
    return e * np.where(t > hold, rel, 1)


# ---------- strumenti ----------
def kick():
    n = int(0.48 * SR)
    t = np.arange(n) / SR
    f = 47 + 115 * np.exp(-t / 0.026)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.20) * (1 - np.exp(-t / 0.0012))
    body = np.tanh(1.6 * body) / np.tanh(1.6)
    click = sosfilt(sos('highpass', 2500), rng.standard_normal(n)) * np.exp(-t / 0.0035) * 0.35
    return body + click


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
    sig = 0.55 * np.tanh(1.8 * saw) + 0.75 * sub
    return sig * e * vel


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
    """Colpo sul culmine: un tonfo basso che scende e un soffio corto."""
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


# ---------- partitura ----------
T0 = 0.25
BARS = 14
CHORDS = ['Am', 'F', 'C', 'G', 'Am', 'F', 'C', 'G', 'Am', 'F', 'Dm7', 'C', 'Fmaj7', 'G']
PAD = {'Am': [57, 60, 64, 69], 'F': [57, 60, 65, 69], 'C': [55, 60, 64, 67], 'G': [55, 59, 62, 67],
       'Dm7': [57, 60, 62, 65], 'Fmaj7': [53, 57, 60, 64]}
def ladder(pcs, lo=64, n=8):
    out, m = [], lo
    while len(out) < n:
        if m % 12 in pcs:
            out.append(m)
        m += 1
    return out


LADDER = {'Am': ladder({9, 0, 4, 7}), 'F': ladder({5, 9, 0, 4}), 'C': ladder({0, 4, 7, 11}), 'G': ladder({7, 11, 2, 9}),
          'Dm7': ladder({2, 5, 9, 0}), 'Fmaj7': ladder({5, 9, 0, 4})}
ROOT = {'Am': 45, 'F': 41, 'C': 36, 'G': 43, 'Dm7': 38, 'Fmaj7': 41}
ARP = [0, 2, 1, 3, 2, 4, 3, 5, 0, 2, 4, 2, 5, 4, 6, 4]
CLICKS = [8.75, 15.25, 16.25]

tracks = {k: np.zeros(TOT) for k in ('kick', 'clap', 'hats', 'crash', 'bass', 'pad', 'arp', 'fx', 'hit', 'ui')}
kick_times = []

for bar in range(BARS):
    b0 = T0 + bar * 2 * BEAT * 2  # 2 s per battuta
    ch = CHORDS[bar]
    last = bar == BARS - 1
    for beat in range(4):
        tb = b0 + beat * BEAT
        add(tracks['kick'], tb, kick(), 1.0)
        kick_times.append(tb % LOOP)
        fill = beat == 3 and (bar % 2 == 1 or bar == 10) and not last  # rullata in fondo alle coppie e prima della frase finale
        if beat in (1, 3) and not fill:
            add(tracks['clap'], tb, clap(), 1.0)
        if fill:
            for i, v in enumerate((0.45, 0.6, 0.78, 0.95)):
                add(tracks['clap'], tb + i * 0.125, snare(v), 0.9)
        add(tracks['hats'], tb + 0.25, hat(True, 0.9 if beat % 2 else 0.75))
        for s16, v in ((0, 0.35), (1, 0.22), (3, 0.30)):
            add(tracks['hats'], tb + s16 * 0.125, hat(False, v))
        # basso a ottave (disco): giù sul battito, su in levare
        add(tracks['bass'], tb + 0.004, bass_note(ROOT[ch], 0.15, 0.85))
        add(tracks['bass'], tb + 0.25, bass_note(ROOT[ch] + 12, 0.21, 1.0))
    if bar % 2 == 0 or bar in (11, 13):  # e sulla frase finale e sul riflesso di «Seguici»
        add(tracks['crash'], b0, crash(), 0.8 if bar else 1.0)
    for note in PAD[ch]:
        add(tracks['pad'], b0, pad_note(note, 2.0), 1.0)
    for step in range(16):
        ts = b0 + step * 0.125
        if last and step % 2:  # nell'ultima battuta, sulla chiusura, solo ottavi
            continue
        m = LADDER[ch][ARP[step]]
        vel = 1.0 if step % 4 == 0 else (0.78 if step % 2 == 0 else 0.62)
        add(tracks['arp'], ts, pluck(m, 0.32, 1.0 + 0.3 * (step % 4 == 0)), vel)

# «L» che arriva, il riepilogo, le serie, le celle che si accendono, i clic, la legenda, la frase finale
def up(tt, a, b, g=0.7):      # serie più dura: due note che salgono
    add(tracks['fx'], tt, pluck(a, 0.5, 0.9), g)
    add(tracks['fx'], tt + 0.07, pluck(b, 0.6, 0.9), g * 0.9)


def down(tt, a, b, g=0.6):    # serie più facile: due note che scendono
    add(tracks['fx'], tt, pluck(a, 0.5, 0.9), g)
    add(tracks['fx'], tt + 0.07, pluck(b, 0.6, 0.9), g * 0.9)


def dyad(tt, a, b, g=0.55):   # diversa dal prescritto: un bicordo
    add(tracks['fx'], tt, pluck(a, 0.5, 0.9), g)
    add(tracks['fx'], tt + 0.02, pluck(b, 0.5, 0.9), g * 0.85)


add(tracks['fx'], 1.62, pluck(76, 0.5, 1.4), 0.55)
for tt, m in zip((3.75, 4.25, 4.75), (69, 72, 76)):
    add(tracks['fx'], tt, pluck(m, 0.45, 1.6), 0.45)
for tt, m in zip((11.25, 11.50, 11.75), (69, 72, 77)):
    add(tracks['fx'], tt, pluck(m, 0.45, 1.6), 0.45)
for base in (5.25, 12.25):    # le quattro serie che entrano
    for i, m in enumerate((84, 86, 88, 91)):
        add(tracks['fx'], base + i * 0.25, pluck(m, 0.25, 1.8), 0.2)
up(6.75, 67, 74)
down(13.75, 76, 72)
down(13.87, 72, 67, 0.5)
dyad(14.25, 71, 74)
for tt in CLICKS:
    add(tracks['ui'], tt, click(), 1.0)
up(18.25, 65, 72, 0.6)
down(18.75, 72, 65, 0.55)
dyad(19.25, 69, 72, 0.5)
for i, m in enumerate((72, 76)):
    add(tracks['fx'], 20.80 + i * 0.05, chime(m, 1.2), 0.32 - i * 0.05)
add(tracks['fx'], 21.75, riser(0.50), 0.9)
add(tracks['hit'], 22.25, impact(), 0.7)
for i, m in enumerate((72, 76, 79)):
    add(tracks['fx'], 22.30 + i * 0.045, chime(m, 1.4), 0.38 - i * 0.06)
# campanelli sul simbolo (24,25), tocco leggero su «Seguici» (25,52), soffio che torna all'inizio
for i, m in enumerate((72, 76, 79, 83)):
    add(tracks['fx'], 24.25 + i * 0.045, chime(m), 0.55 - i * 0.06)
for i, m in enumerate((79, 84)):
    add(tracks['fx'], 25.52 + i * 0.05, chime(m, 1.2), 0.32 - i * 0.05)
add(tracks['fx'], LOOP + T0 - 0.70, riser(0.70), 1.0)

# ---------- pompa (sidechain) ----------
duck = np.ones(TOT)
win = np.arange(int(-0.002 * SR), int(0.45 * SR)) / SR
g_win = 1 - (1 - (1 - np.exp(-np.clip(win, 0, None) / 0.11))) * np.clip((win + 0.002) / 0.004, 0, 1)
for tk in kick_times:
    for rep in (0, LOOP):
        i0 = int(round((tk + rep) * SR)) + int(-0.002 * SR)
        a, b = max(0, i0), min(TOT, i0 + len(win))
        if a < b:
            duck[a:b] = np.minimum(duck[a:b], g_win[a - i0:b - i0])


def pump(x, depth):
    return x * (1 - depth * (1 - duck))


mixL = np.zeros(TOT)
mixR = np.zeros(TOT)


def place(x, gain, pan=0.0):
    global mixL, mixR
    mixL += x * gain * np.sqrt(0.5 * (1 - pan))
    mixR += x * gain * np.sqrt(0.5 * (1 + pan))


def fx(board, x):
    return board(x.astype(np.float32)[None, :], SR)[0].astype(np.float64)


place(tracks['kick'], 0.95)
place(tracks['hit'], 0.55)
place(pump(tracks['bass'], 0.55), 0.42)
clap_w = tracks['clap'] + 0.35 * fx(Pedalboard([Reverb(room_size=0.28, damping=0.5, wet_level=1.0, dry_level=0.0, width=1.0)]), tracks['clap'])
place(clap_w, 0.34)
hats = tracks['hats']
place(hats, 0.16, -0.18)
place(sosfilt(sos('highpass', 6000), np.roll(hats, int(0.011 * SR))), 0.10, 0.25)
place(tracks['crash'], 0.10, 0.1)
pad = pump(tracks['pad'], 0.6)
pad_rev = fx(Pedalboard([Reverb(room_size=0.6, damping=0.4, wet_level=1.0, dry_level=0.0, width=1.0)]), pad)
place(pad, 0.05, -0.25)
place(pad, 0.05, 0.25)
place(pad_rev, 0.035)
arp = pump(tracks['arp'], 0.35)
arp_dl = fx(Pedalboard([Delay(delay_seconds=0.375, feedback=0.28, mix=1.0)]), arp)
arp_rev = fx(Pedalboard([Reverb(room_size=0.45, damping=0.45, wet_level=1.0, dry_level=0.0, width=1.0)]), arp)
place(arp, 0.2)
place(arp_dl, 0.055, -0.6)
place(np.roll(arp_dl, int(0.1875 * SR)), 0.045, 0.6)
place(arp_rev, 0.045)
fxr = tracks['fx'] + 0.4 * fx(Pedalboard([Reverb(room_size=0.7, wet_level=1.0, dry_level=0.0, width=1.0)]), tracks['fx'])
place(fxr, 0.22)
ui = tracks['ui'] + 0.25 * fx(Pedalboard([Reverb(room_size=0.25, wet_level=1.0, dry_level=0.0, width=0.8)]), tracks['ui'])
place(ui, 0.12, 0.08)

stereo = np.stack([mixL, mixR]).astype(np.float32)
master = Pedalboard([
    HighpassFilter(cutoff_frequency_hz=28),
    Compressor(threshold_db=-18, ratio=2.2, attack_ms=12, release_ms=140),
])
out = master(stereo, SR)[:, N:].astype(np.float64)  # il secondo giro: con le code del primo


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
        cur = g[i] if g[i] < cur else a * cur + (1 - a) * g[i]
        sm[i] = cur
    return x * sm


meter = pyln.Meter(SR)
lufs = meter.integrated_loudness(out.T)
for _ in range(3):
    out = out * (10 ** ((-14.0 - meter.integrated_loudness(out.T)) / 20))
    out = tp_limit(out)
lufs2 = meter.integrated_loudness(out.T)
path = sys.argv[1] if len(sys.argv) > 1 else 'out/musica.wav'
wavfile.write(path, SR, (np.clip(out.T, -1, 1) * 32767).astype(np.int16))
print(f'LUFS prima {lufs:.2f}, dopo {lufs2:.2f}, campioni {out.shape[1]}, picco {20*np.log10(np.abs(out).max()):.2f} dBFS')
r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                   capture_output=True, text=True)
print('\n'.join(l for l in r.stderr.splitlines()[-12:] if any(k in l for k in ('I:', 'Peak', 'LRA:'))))
