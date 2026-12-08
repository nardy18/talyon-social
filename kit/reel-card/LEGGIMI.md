# Reel nello stile «card che si trasforma»

Questa cartella è per Claude. Lo stile è quello scelto da Emanuele il 5 dicembre 2026 per tutti i reel: una sola card al centro che cambia misura e contenuto, tema chiaro dell'app, 60 fps, musica fatta in codice, chiusura con il logo, talyon.it e il pulsante «Seguici». Dal 12 dicembre 2026 l'attività del sabato fa i reel così: i passi sono al passo 6 di `kit/LEGGIMI.md`.

I reel fatti finora, ognuno un progetto completo con i comandi nel suo `LEGGIMI.txt`:

- `S02-card-che-si-trasforma/`: fuori serie S2 (30 s), pubblicato il 5 dicembre 2026.
- `R03-domenica-sera/`: R03 «Domenica sera, venti schede» (32 s), programmato per il 9 dicembre 2026.
- `R04-palestra-senza-campo/`: R04 «Palestra senza campo» (28 s), programmato per il 16 dicembre 2026: l'allenamento dell'atleta sul telefono, senza campo. Modello per le schermate dell'atleta (telefono, coi tocchi).
- `R05-lunedi-mattina-chi-seguire/`: R05 «Lunedì mattina, chi seguire» (28 s), programmato per il 23 dicembre 2026: «Atleti da seguire» nella Home del coach, la sessione di un'atleta, «Assegna un programma». Modello per le schermate del coach (computer, col cursore).
- `R06-piu-difficile-piu-facile/`: R06 «Più dura, più facile» (28 s), programmato per il 30 dicembre 2026: la revisione della sessione del coach, con le serie più dure in rosso, le più facili in blu, i carichi diversi in viola e il prescritto al clic. Modello per le card che si aprono verso il basso quando arriva una tabella.

## Come si fa un video

- Servono Chrome (`/usr/bin/google-chrome`; se manca, gli script usano il Chromium di Playwright: `python3 -m playwright install chromium`), ffmpeg e i pacchetti Python playwright, numpy, scipy, pillow, pedalboard e pyloudnorm (`pip install --break-system-packages …`).
- Si parte da una copia del reel più vicino, in una cartella di lavoro (es. `/tmp/reel-07`): i sorgenti nel repository non si toccano.
- `composition.html` disegna il fotogramma al tempo t (`window.render(t)`), senza animazioni CSS. I tempi stanno nelle tabelle in cima allo script: `ST` (le misure della card in ogni scena; con `cy` la card tiene ferma la cima mentre si apre verso il basso), `TR` (i cambi della card), `TH` e `THT` (il filo in rame), `SC` (entrata e uscita delle scene; gli elementi con la classe `in` entrano da soli, uno dopo l'altro), `CLICKS` o `TAPS` (clic e tocchi), `WP` (il percorso del cursore); i bersagli del cursore e del dito si misurano in `measure()`.
- `music.py`: 120 BPM, battiti a 0,25 + 0,5·k s, 14 battute da 2 s; gli accordi in `CHORDS`, i suoni dei momenti (entrate, clic, celle che si accendono) in fondo alla partitura. Si suonano due giri e si tiene il secondo, così le code girano nel loop.
- Prima del video si guardano a misura piena i momenti più pieni, con `preview.py` (un foglio di fotogrammi) e `crop.py` (ritagli a misura piena).
- Il video finito e i controlli con `strumenti/video.py`.

## strumenti/video.py

`python3 kit/reel-card/strumenti/video.py PROGETTO USCITA NN --copertina T [--durata 28] [--sorgenti kit/reel-card/RNN-slug] [--solo-controlli]`

Fa la musica, il render in due metà in parallelo, l'unione con `-c copy` e l'audio in AAC 256k con `-c:v copy`. Poi controlla: formato (1080×1920, 60 fps), fotogrammi e durata, volume (−14 LUFS ± 0,5) e picco vero (sotto −1 dB), il giro senza stacchi (l'ultimo fotogramma come il primo), la giunta tra le due metà, i testi dentro le zone sicure di Instagram e dentro la card (un testo tagliato per meno di 0,3 s, mentre entra o mentre la card cambia misura, è voluto), la copertina nel ritaglio 3:4 della griglia. Scrive `talyon-reelNN.mp4`, `copertina.jpg` e `controllo.jpg` (un fotogramma al secondo con le zone sicure in rosso) ed esce con 0 solo se va tutto bene. Con `--sorgenti` copia i sorgenti del progetto nel kit; con `--solo-controlli` controlla un video già fatto. Circa 3 minuti. I test sono in `strumenti/test_video.py`.

## Regole dello stile

Le regole complete sono nel documento «claude/video-card-che-si-trasforma.md» del progetto Talyon (strumento Projects). In breve:

- Pagina #EEF0E9, card bianche col bordo #D3D9C9; pillole, pulsanti principali e «Seguici» nel verde #41502F con testo bianco; il rame solo per linee e dettagli, mai per i testi.
- Le schermate sono quelle vere dell'app, nel tema chiaro: testi da `src/locales/it.json` del repository dell'app `nardy18/talyon`, colori e icone da `src/theme/tokens.css` e dai componenti (es. nella revisione della sessione: più dura #A8372D su #E0564A al 16%, più facile #1D64B0, diversa #6D3FB0, con le icone a doppia freccia). Solo i dati sono demo.
- Barlow Condensed per titoli e numeri, Manrope per i testi; testi da 26 px in su.
- Card centrata a y 760; i testi fuori dalle zone coperte da Instagram (14% in alto, 35% in basso, 6% ai lati).
- 120 BPM: i cambi partono in levare e si posano sul battito, i clic e i tocchi cadono sul battito.
- Qualcosa si muove almeno ogni secondo, niente scene ferme più di 2 s (Emanuele su R04: «rimane un po' troppo fermo dal secondo 3 al secondo 6»). Un testo da leggere resta fermo almeno 1,5 s («Pronto, anche senza rete» in R04 durava troppo poco).
- Una card che aspetta una tabella non resta mezza vuota: nasce bassa e si apre verso il basso quando la tabella arriva, con la cima ferma (R06).
- Il cursore o il dito non coprono un testo da leggere: dopo il clic si spostano.
- Numeri che cambiano: scorrono solo le cifre che cambiano, mai un contatore che passa per i valori intermedi.
- La chiusura (da 24 a 28 s: logo, talyon.it, «Seguici» e ritorno alla posa d'inizio) è uguale in tutti i reel e non si cambia.
- Solo funzioni che esistono nell'app e dati demo (Luca, Anna, Teo, Marco R); niente video fatti con l'IA.

I font Manrope e Barlow Condensed hanno la licenza SIL Open Font License 1.1 (testo in `fonts/`).
