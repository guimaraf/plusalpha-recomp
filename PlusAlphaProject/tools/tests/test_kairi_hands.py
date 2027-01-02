"""Compila e roda test_kairi_hands.c e test_kairi_eye.c (a logica das chamas das maos e das faiscas do olho do Kairi X2) com o gcc do PATH;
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
    def test_the_flames_and_the_sparks_follow_the_ex2(self):
        base = PROJECT.parent / ".tmp" / "claude"
        for name in ("test_kairi_hands", "test_kairi_eye"):
            with self.subTest(name), tempfile.TemporaryDirectory(dir=str(base) if base.is_dir() else None) as tmp:
                exe = Path(tmp) / "t.exe"
                subprocess.run(["gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", str(HERE / f"{name}.c"), "-o", str(exe), "-lm"], check=True)
                out = subprocess.run([str(exe)], capture_output=True, text=True)
                self.assertEqual((out.returncode, out.stdout.strip()), (0, "OK"), out.stdout)

    def test_the_packets_are_outside_every_region_of_the_recipe(self):
        import kairi_moves_recipe as K
        self.assertEqual(K.EYE_AREA + K.EYE_BYTES, K.HANDS_AREA)
        self.assertGreaterEqual(K.EYE_BYTES, 2 * 16 * 40)    # 2 buffers de 16 quadrados
        end = K.HANDS_AREA + K.HANDS_BYTES
        self.assertEqual(end, 0x80048190)                    # ate o fim dos efeitos antigos do alpha
        for a, b in K.REGIONS:
            self.assertTrue(b <= K.EYE_AREA or a >= end, (hex(a), hex(b)))

    def test_no_polygon_maps_the_pictures(self):
        try:
            import ex2_texture_recipe as R
            stock = R.load_stock(R.FIGHTERS["kairi"])
        except (OSError, FileNotFoundError) as exc:
            self.skipTest(f"sem os discos: {exc}")
        _first, every = R.raster(stock["polys"])
        self.assertFalse([p for p in every if p[0] < 128 and 224 <= p[1] < 252])
        self.assertFalse([p for p in every if 185 <= p[0] <= 194 and 227 <= p[1] <= 236])       # o canto da faisca do olho
        for tim in stock["tims"]:
            page = tim[R.TX.PAGE_AT:]
            self.assertFalse(any(any(page[128 * y:128 * y + 63]) for y in range(226, 250)))
            self.assertFalse(any(any(page[128 * y + 93:128 * y + 97]) for y in range(228, 236)))


if __name__ == "__main__":
    unittest.main()
