"""Test delle parti di video.py che non hanno bisogno di Chrome né di ffmpeg."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import video  # noqa: E402

R = [0, 0, 10, 10]


class TestPersistenti(unittest.TestCase):
    def test_un_istante_non_conta(self):
        """Un testo tagliato per un solo campione (una card che cambia misura) non è un problema."""
        self.assertEqual(video.persistenti({('esce dalla card', 'Recupero'): [(110, R)]}), [])

    def test_tre_campioni_di_fila_contano(self):
        seri = video.persistenti({('esce dalla card', 'Dip'): [(50, R), (51, R), (52, R)]})
        self.assertEqual(seri, [(5.0, 0.3, 'esce dalla card', 'Dip', R)])

    def test_campioni_sparsi_non_contano(self):
        """Tre istanti lontani tra loro sono tre cambi di card, non un testo tagliato che resta."""
        self.assertEqual(video.persistenti({('fuori dalle zone sicure', 'Termina'): [(66, R), (110, R), (176, R)]}), [])

    def test_conta_la_corsa_piu_lunga(self):
        campioni = [(10, R), (40, R), (41, R), (42, R), (43, R), (90, R), (91, R)]
        seri = video.persistenti({('esce dalla card', 'Squat'): campioni})
        self.assertEqual(seri, [(4.0, 0.4, 'esce dalla card', 'Squat', R)])

    def test_ordinati_per_inizio(self):
        trovati = {('a', 'dopo'): [(80, R), (81, R), (82, R)], ('b', 'prima'): [(20, R), (21, R), (22, R)]}
        self.assertEqual([s[3] for s in video.persistenti(trovati)], ['prima', 'dopo'])


class TestZone(unittest.TestCase):
    def test_zone_sicure_di_instagram(self):
        """14% in alto, 35% in basso, 6% ai lati di 1080×1920; la griglia del profilo taglia a 3:4."""
        self.assertEqual(video.SAFE, {'l': 65, 'r': 1015, 't': 269, 'b': 1248})
        self.assertEqual(video.GRID, (240, 1680))


if __name__ == '__main__':
    unittest.main()
