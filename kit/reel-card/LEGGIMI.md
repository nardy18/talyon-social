# Reel nello stile «card che si trasforma»

Questa cartella è per Claude. Lo stile è quello scelto da Emanuele il 5 dicembre 2026 per tutti i reel: una sola card al centro che cambia misura e contenuto, tema chiaro dell'app, 60 fps, musica fatta in codice, chiusura con il logo, talyon.it e il pulsante «Seguici». Qui ci sono i sorgenti dei due reel fatti finora:

- `S02-card-che-si-trasforma/`: fuori serie S2 (30 s), pubblicato il 5 dicembre 2026.
- `R03-domenica-sera/`: R03 «Domenica sera, venti schede» (32 s), programmato per il 9 dicembre 2026.
- `R04-palestra-senza-campo/`: R04 «Palestra senza campo» (28 s), programmato per il 16 dicembre 2026: l'allenamento dell'atleta sul telefono, senza campo.
- `R05-lunedi-mattina-chi-seguire/`: R05 «Lunedì mattina, chi seguire» (28 s), programmato per il 23 dicembre 2026: «Atleti da seguire» nella Home del coach, la sessione di un'atleta, «Assegna un programma».
- `R06-piu-difficile-piu-facile/`: R06 «Più dura, più facile» (28 s), programmato per il 30 dicembre 2026: la revisione della sessione del coach, con le serie più dure in rosso, le più facili in blu, i carichi diversi in viola e il prescritto al clic.

Non è ancora un passo dell'attività del sabato (vedi il passo 6 di `kit/LEGGIMI.md`). Nella settimana del 7 dicembre Emanuele e Claude rifanno R04–R06 partendo da qui; poi si scrive come fare i reel del sabato.

## Come si fa un video

Ogni cartella è un progetto completo: i comandi sono nel suo `LEGGIMI.txt`.

- Servono Chrome (`/usr/bin/google-chrome`), ffmpeg e i pacchetti Python playwright, numpy, scipy, pedalboard e pyloudnorm (`pip install --break-system-packages …`).
- `composition.html` disegna il fotogramma al tempo t (`window.render(t)`), senza animazioni CSS; i tempi stanno nelle tabelle in cima allo script (`ST`, `TR`, `SC`, `CLICKS`…).
- Prima del render completo guarda a misura piena i momenti più pieni, con `preview.py` e `crop.py`.
- Render in due pezzi in parallelo con `render.py`, poi concat con `-c copy` e l'audio di `music.py` in AAC 256k con `-c:v copy`. Controlla durata, fotogrammi, volume (−14 LUFS), picco vero sotto −1 dB e che l'ultimo fotogramma sia uguale al primo.

## Regole dello stile

Le regole complete sono nel documento «claude/video-card-che-si-trasforma.md» del progetto Talyon (strumento Projects). In breve:

- Pagina #EEF0E9, card bianche col bordo #D3D9C9; pillole, pulsanti principali e «Seguici» nel verde #41502F con testo bianco; il rame solo per linee e dettagli.
- Barlow Condensed per titoli e numeri, Manrope per i testi; testi da 26 px in su.
- Card centrata a y 760; i testi fuori dalle zone coperte da Instagram (14% in alto, 35% in basso, 6% ai lati).
- 120 BPM: i cambi partono in levare e si posano sul battito, i clic cadono sul battito.
- Numeri che cambiano: scorrono solo le cifre che cambiano, mai un contatore che passa per i valori intermedi.
- Solo funzioni che esistono nell'app e dati demo (Luca, Anna, Teo, Marco R); niente video fatti con l'IA.

I font Manrope e Barlow Condensed hanno la licenza SIL Open Font License 1.1 (testo in `fonts/`).
