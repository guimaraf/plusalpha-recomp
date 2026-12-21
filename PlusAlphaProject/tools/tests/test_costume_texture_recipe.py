"""Testes de tools/costume_texture_recipe.py e de extra_mods/costume_textures/costume_texture.c: a roupa 3 do C. Jack.

As partes puras usam PNGs sinteticos. As conferencias com o disco (JSON x PAC, cabecalho gerado) e a paridade C x Python (compila
costume_texture.c com o gcc do PATH e aplica sobre o PL/P08.PAC do disco) sao puladas sem disco ou sem gcc. O PNG de origem do
dono (fora do Git) so entra no teste de reimport."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
PROJECT = TOOLS.parent
sys.path[:0] = [str(TOOLS / "model_view2"), str(TOOLS / "model_view"), str(TOOLS)]

import costume_texture_recipe as R  # noqa: E402

ENTRY = R.ENTRIES["cjack3"]
MOD = PROJECT / "extra_mods" / "costume_textures"
HAVE_DISC = (PROJECT / "disc-a" / "Street Fighter EX Plus Alpha (USA).bin").is_file()
HAVE_PNG = ENTRY["png"].is_file()


def tmp():
    root = PROJECT.parent / ".tmp" / "claude"
    return tempfile.TemporaryDirectory(dir=str(root)) if root.is_dir() else tempfile.TemporaryDirectory()


def png(path, mode="P", size=(256, 256), palette=None, used=16, transparency=False):
    from PIL import Image
    im = Image.new(mode, size)
    if mode == "P":
        im.putpalette(palette or [v for i in range(256) for v in (10 + i % 200, 20, 30)])
        im.putdata([i % used for i in range(size[0] * size[1])])
        if transparency:
            im.info["transparency"] = 0
    im.save(path, transparency=0 if transparency else None) if transparency else im.save(path)
    return path


class Pure(unittest.TestCase):
    def test_five_bit_rounding(self):
        self.assertEqual([R.c5(v) for v in (0, 7, 8, 127, 128, 247, 250, 251, 255)], [0, 1, 1, 15, 16, 30, 30, 31, 31])
        for v in range(32):
            self.assertEqual(R.c5(R.to8(v)), v)

    def test_import_accepts_a_good_png_and_converts_the_palette(self):
        with tmp() as d:
            idx, colors = R.png_load(png(Path(d) / "ok.png"))
        self.assertEqual(len(idx), 65536)
        self.assertEqual(len(colors), 16)
        self.assertEqual(colors[0], R.pack15(R.c5(10), R.c5(20), R.c5(30)))

    def test_import_rejects_bad_pngs(self):
        with tmp() as d:
            d = Path(d)
            for name, kwargs, text in (("rgb", dict(mode="RGB"), "indexado"),
                                       ("size", dict(size=(128, 256)), "256x256"),
                                       ("many", dict(used=17), "maximo 16"),
                                       ("black", dict(palette=[0, 0, 0] * 256), "0x0000")):
                with self.assertRaises(R.RecipeError, msg=name) as ctx:
                    R.png_load(png(d / f"{name}.png", **kwargs))
                self.assertIn(text, str(ctx.exception))
            from PIL import Image
            im = Image.new("P", (256, 256))
            im.putpalette([200, 100, 50] * 256)
            im.save(d / "tr.png", transparency=0)
            with self.assertRaises(R.RecipeError):
                R.png_load(d / "tr.png")

    def test_page_rows_round_trip_and_nibble_order(self):
        rows = ["0123456789ABCDEF" * 16] * 256
        page = R.page_from_rows(rows)
        self.assertEqual(page[0], 0x10)                     # texel da esquerda no nibble baixo
        self.assertEqual(R.rows_from_page(page), rows)

    def test_tim_header_is_checked(self):
        with self.assertRaises(R.RecipeError):
            R.tim_offset(bytes(4 * 11 + 64), 10)


@unittest.skipUnless(HAVE_DISC, "precisa do disc-a")
class Real(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pac = R.read_pac(ENTRY)
        cls.data = R.load_json(ENTRY)

    def test_json_is_consistent_with_the_disc_and_the_mesh(self):
        self.assertIsNotNone(self.data)
        self.assertEqual(R.check_entry(ENTRY, self.data, self.pac), [])
        self.assertEqual(self.data["paletas"], R.mesh_palettes(self.pac))

    def test_json_and_header_texts_are_stable(self):
        self.assertEqual(R.dump_json(self.data), ENTRY["json"].read_text(encoding="utf-8"))
        self.assertEqual(R.HEADER_PATH.read_text(encoding="utf-8"), R.emit_header(R.loaded()))

    def test_apply_is_idempotent_and_touches_only_the_tim(self):
        out, state = R.apply_state(self.pac, self.data)
        self.assertEqual(state, "aplicada")
        self.assertEqual(R.apply_state(out, self.data), (out, "ja_aplicada"))
        clut_at, page_at = R.tim_parts(self.pac, 10)
        self.assertEqual(out[:clut_at], self.pac[:clut_at])
        self.assertEqual(out[page_at + R.PAGE_BYTES:], self.pac[page_at + R.PAGE_BYTES:])
        self.assertNotEqual(out, self.pac)

    def test_guard_other_fighter_and_other_costume(self):
        import model_view as M
        other = M.Library().read("PL/P0C.PAC")
        self.assertEqual(R.apply_state(other, self.data)[1], "guarda")
        self.assertEqual(R.apply_state(other, self.data)[0], other)
        other_costume = dict(self.data, secao=3)
        self.assertEqual(R.apply_state(self.pac, other_costume)[1], "guarda")

    @unittest.skipUnless(HAVE_PNG, "precisa do PNG do dono (fora do Git)")
    def test_reimport_reproduces_the_json(self):
        data = R.build_entry(ENTRY, self.pac, ENTRY["png"])
        self.assertEqual(R.dump_json(data), ENTRY["json"].read_text(encoding="utf-8"))

    @unittest.skipUnless(shutil.which("gcc"), "precisa de gcc")
    def test_c_apply_equals_the_python_one(self):
        import model_view as M
        with tmp() as d:
            d = Path(d)
            exe = d / "harness.exe"
            subprocess.run(["gcc", "-std=c11", "-O1", "-Wall", "-Wextra", f"-I{MOD}", str(MOD / "costume_texture.c"),
                            str(TOOLS / "tests" / "test_costume_texture.c"), "-o", str(exe)], check=True)

            def run(pac, section=10):
                (d / "in.pac").write_bytes(pac)
                out = subprocess.run([str(exe), str(d / "in.pac"), str(d / "out.pac"), str(section)], capture_output=True, text=True, check=True)
                return tuple(int(v) for v in out.stdout.split()), (d / "out.pac").read_bytes()

            codes, out = run(self.pac)
            self.assertEqual(codes, (1, 2))                                   # aplicada, depois ja_aplicada
            self.assertEqual(out, R.apply(self.pac, self.data))
            codes, again = run(out)
            self.assertEqual((codes, again), ((2, 2), out))                   # idempotente
            codes, same = run(M.Library().read("PL/P0C.PAC"))                  # PAC de outro lutador: intacto
            self.assertEqual(codes[0], 0)
            self.assertEqual(same, M.Library().read("PL/P0C.PAC"))
            codes, same = run(self.pac, section=3)                             # roupa 1 do C. Jack: intacta
            self.assertEqual((codes[0], same), (0, self.pac))
            bad = bytearray(self.pac)
            clut_at, page_at = R.tim_parts(self.pac, 10)
            bad[page_at + 1234] ^= 0x11                                        # pagina adulterada: guarda, nada muda
            codes, same = run(bytes(bad))
            self.assertEqual((codes[0], same), (0, bytes(bad)))
            bad = bytearray(self.pac)
            bad[0x439bc] ^= 1                                                  # cabecalho da TIM invalido
            codes, same = run(bytes(bad))
            self.assertEqual((codes[0], same), (-1, bytes(bad)))


if __name__ == "__main__":
    unittest.main()
