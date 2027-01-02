"""Compila e roda test_kairi_hands.c e test_kairi_hair.c (a logica das chamas e do cabelo do Kairi X2) com o gcc do PATH;
pula sem compilador. Confere tambem que as areas dos pacotes nao cruzam nada da receita dos golpes e que os cantos da textura continuam
sem dono."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
PROJECT = HERE.parents[1]
sys.path[:0] = [str(TOOLS), str(TOOLS / "model_view2")]


class Hands(unittest.TestCase):
    @unittest.skipUnless(shutil.which("gcc"), "sem gcc")
    def test_the_flames_follow_the_ex2(self):
        base = PROJECT.parent / ".tmp" / "claude"
        with tempfile.TemporaryDirectory(dir=str(base) if base.is_dir() else None) as tmp:
            exe = Path(tmp) / "t.exe"
            subprocess.run(["gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", str(HERE / "test_kairi_hands.c"), "-o", str(exe), "-lm"], check=True)
            out = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual((out.returncode, out.stdout.strip()), (0, "OK"), out.stdout)

    @unittest.skipUnless(shutil.which("gcc"), "sem gcc")
    def test_the_hair_moves_as_in_the_ex2(self):
        """kairi_hair_ex2.txt: os pontos do cabelo e os ossos dele andando para a frente e para tras, gravados no EX2 (test_kairi_hair.c diz a ordem)."""
        base = PROJECT.parent / ".tmp" / "claude"
        with tempfile.TemporaryDirectory(dir=str(base) if base.is_dir() else None) as tmp:
            exe = Path(tmp) / "t.exe"
            subprocess.run(["gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", str(HERE / "test_kairi_hair.c"), "-o", str(exe), "-lm"], check=True)
            out = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual((out.returncode, out.stdout.strip()), (0, "OK"), out.stdout)
            with open(HERE / "kairi_hair_ex2.txt", encoding="ascii") as f:
                out = subprocess.run([str(exe), "replay"], stdin=f, capture_output=True, text=True)
        frames, step, run = out.stdout.split()
        self.assertEqual(int(frames), 110)
        self.assertLess(float(step), 5)                      # um quadro a partir do gravado; o cabelo tem 256 de comprimento
        self.assertLess(float(run), 20)                       # os 110 quadros sem corrigir

    def test_the_packets_are_outside_every_region_of_the_recipe(self):
        import kairi_moves_recipe as K
        end = K.HANDS_AREA + K.HANDS_BYTES
        self.assertEqual(end, 0x80048190)                    # ate o fim dos efeitos antigos do alpha
        for a, b in K.REGIONS:
            self.assertTrue(b <= K.HANDS_AREA or a >= end, (hex(a), hex(b)))

    def test_no_polygon_maps_the_pictures(self):
        try:
            import ex2_texture_recipe as R
            stock = R.load_stock(R.FIGHTERS["kairi"])
        except (OSError, FileNotFoundError) as exc:
            self.skipTest(f"sem os discos: {exc}")
        _first, every = R.raster(stock["polys"])
        self.assertFalse([p for p in every if p[0] < 128 and 224 <= p[1] < 252])
        for tim in stock["tims"]:
            page = tim[R.TX.PAGE_AT:]
            self.assertFalse(any(any(page[128 * y:128 * y + 63]) for y in range(226, 250)))


if __name__ == "__main__":
    unittest.main()
