"""Test delle istruzioni dell'attività del sabato (kit/LEGGIMI.md): l'attività non ha nessuno che la guida,
quindi i passi che la tengono in piedi devono esserci, nel punto giusto."""
import pathlib
import re
import unittest

LEGGIMI = (pathlib.Path(__file__).resolve().parent / "LEGGIMI.md").read_text()


def passo(n: int) -> str:
    """Il testo del passo n della lista «I passi, in ordine», fino al passo dopo."""
    m = re.search(rf"^{n}\. \*\*.*?(?=^{n + 1}\. \*\*|^## )", LEGGIMI, re.S | re.M)
    return m.group(0) if m else ""


class TestLeggimi(unittest.TestCase):
    def test_post_salvati_prima_dei_caroselli(self):
        """L'elenco dei post di Metricool si salva al passo 2: serve ai caroselli e al reel, anche senza caroselli."""
        self.assertIn("getScheduledPosts", passo(2))
        self.assertIn("/tmp/post.json", passo(2))
        self.assertLess(LEGGIMI.index("/tmp/post.json"), LEGGIMI.index("5. **Caroselli.**"))

    def test_reel_usa_i_post_del_passo_2(self):
        self.assertRegex(passo(6), r"/tmp/post\.json[^\n]*passo 2|passo 2[^\n]*/tmp/post\.json")

    def test_limite_dei_giri_del_reel(self):
        """Il reel si corregge al massimo 3 volte, poi si applica «Se il reel non viene bene»: il giro non resta bloccato."""
        self.assertIn("al massimo 3 giri", passo(6))
        self.assertIn("«Se il reel non viene bene»", passo(6))

    def test_reel_nello_stile_card(self):
        """Dal 12 dicembre 2026 il reel si fa nello stile «card che si trasforma», col video e i controlli di video.py."""
        self.assertIn("kit/reel-card/LEGGIMI.md", passo(6))
        self.assertIn("python3 kit/reel-card/strumenti/video.py", passo(6))
        self.assertNotIn("non fare il reel", passo(6))
        self.assertTrue((pathlib.Path(__file__).resolve().parent / "reel-card" / "strumenti" / "video.py").exists())

    def test_serie_come_nell_app(self):
        """Nei caroselli «più dura» in rosso, «più facile» in blu e «diverso» in viola, come la revisione della sessione."""
        stile = (pathlib.Path(__file__).resolve().parent / "stile.css").read_text()
        for colore in ("#F6ABA3", "#7AB8FF", "#D0A9FF"):
            self.assertIn(colore, stile)
        self.assertIn(".pill.diverso", stile)
        self.assertNotIn("#B5D69A", stile)
        self.assertIn("«Più dura»", LEGGIMI)
        self.assertIn("mai «più difficile»", LEGGIMI)

    def test_fatti_del_reel_dall_app(self):
        """Testi, schermate e colori si prendono dal repository dell'app, in sola lettura e senza aprire i file .env."""
        self.assertIn("`nardy18/talyon` in sola lettura", passo(6))
        self.assertIn("src/locales/it.json", passo(6))
        self.assertIn("Non aprire mai i file `.env*`", passo(6))


if __name__ == "__main__":
    unittest.main()
