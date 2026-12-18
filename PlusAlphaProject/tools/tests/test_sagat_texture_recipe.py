"""Testes de tools/sagat_texture_recipe.py e tools/model_view2/ex2_texture.py: a textura propria do Sagat.

As partes puras usam dados sinteticos. As conferencias com o disco do EX2 (e, para o reimport, com os PNGs do dono em
local/sagat_texture, fora do Git) sao puladas sem eles."""
import re
import struct
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
PROJECT = TOOLS.parent
sys.path[:0] = [str(TOOLS / "model_view2"), str(TOOLS)]

import ex2_texture as TX  # noqa: E402
import sagat_texture_recipe as R  # noqa: E402

HAVE_DISCS = R.T.DISC_A.is_file() and R.T.DISC_E.is_file()
PNGS = [R.SRC_DIR / n for n in R.PNG_NAMES]
HAVE_PNGS = all(p.is_file() for p in PNGS)
HEADER = R.HEADER_PATH


def tmp():
    root = PROJECT.parent / ".tmp" / "claude"
    return tempfile.TemporaryDirectory(dir=str(root)) if root.is_dir() else tempfile.TemporaryDirectory()


class Pure(unittest.TestCase):
    def test_five_bit_rounding_is_the_model_views(self):
        self.assertEqual([R.c5(v) for v in (0, 7, 8, 127, 128, 247, 250, 251, 255)], [0, 1, 1, 15, 16, 30, 30, 31, 31])
        self.assertTrue(all(R.c5(v) == int(v * 31 / 255 + 0.5) for v in range(256)))      # Math.round do app.js
        self.assertEqual([R.to8(v) for v in (0, 1, 15, 16, 31)], [0, 8, 123, 132, 255])
        for v in range(32):
            self.assertEqual(R.c5(R.to8(v)), v)

    def test_raster_first_polygon_wins_and_borders_count(self):
        polys = [(((0, 0), (4, 0), (0, 4)), 1), (((0, 0), (4, 0), (0, 4), (4, 4)), 2)]
        first, every = R.raster(polys)
        self.assertEqual(first[(0, 0)], 1)
        self.assertEqual(first[(4, 4)], 2)                         # so o segundo triangulo do quadrilatero chega la
        self.assertEqual(every[(1, 1)], {1, 2})
        self.assertNotIn((5, 5), first)

    def test_palette_plan_keeps_what_overlaps_most_and_leaves_the_rest(self):
        orig = [0x1000 + i for i in range(16)]
        counts = {(3, 0x0AAA): 50, (4, 0x0BBB): 10, (3, 0x0CCC): 5}
        new, assign = R.plan_palette(orig, counts, {0x0AAA, 0x0BBB, 0x0CCC}, "t")
        self.assertEqual((assign[0x0AAA], assign[0x0BBB]), (3, 4))
        self.assertNotIn(assign[0x0CCC], (3, 4))
        self.assertEqual([i for i in range(16) if new[i] != orig[i]], sorted(assign.values()))   # o resto fica como estava
        self.assertEqual(R.plan_palette(orig, counts, {0x0AAA, 0x0BBB, 0x0CCC}, "t"), (new, assign))   # deterministico

    def test_palette_plan_never_writes_an_opaque_zero_and_keeps_stp(self):
        orig = [0x8000 | (i + 1) for i in range(16)]
        new, assign = R.plan_palette(orig, {(2, 0x0421): 3}, {0x0421}, "t")
        i = assign[0x0421]
        self.assertEqual(new[i], 0x8421)                            # o bit STP e o do indice original
        self.assertNotIn(0, new)

    def test_palette_plan_keeps_transparent_index_zero(self):
        orig = [0] + [0x2000 + i for i in range(1, 16)]
        new, assign = R.plan_palette(orig, {(0, None): 9, (1, 0x0123): 2}, {None, 0x0123}, "t")
        self.assertEqual((new[0], assign[None]), (0, 0))
        self.assertNotEqual(assign[0x0123], 0)
        new, assign = R.plan_palette(orig, {(1, 0x0123): 2}, {0x0123}, "t")                 # sem transparencia: indice 0 intocado
        self.assertEqual(new[0], 0)
        self.assertNotEqual(assign[0x0123], 0)

    def test_palette_over_sixteen_colors_stops_with_a_clear_error(self):
        orig = list(range(1, 17))
        with self.assertRaises(R.RecipeError) as ctx:
            R.plan_palette(orig, {}, set(range(0x100, 0x111)), "roupa 1, paleta 0")
        self.assertIn("17 cores", str(ctx.exception))
        self.assertIn("roupa 1, paleta 0", str(ctx.exception))
        with self.assertRaises(R.RecipeError):                                              # indice 0 transparente: so 15 opacas
            R.plan_palette([0] + list(range(1, 16)), {}, set(range(0x100, 0x110)), "t")

    def test_apply_edits_guard_and_nibble_order(self):
        clut = bytes(range(256)) * 2
        page = bytes((i * 7) & 255 for i in range(TX.PAGE_BYTES))
        tim = bytes(TX.CLUT_AT) + clut + bytes(12) + page
        self.assertEqual(len(tim), TX.PAGE_AT + TX.PAGE_BYTES)
        roupa = {"paletas": {"2": list(range(100, 116))}, "trechos": [[3, 5, "A1F"], [0, 0, "9"]]}
        out = TX.patch(tim, roupa)
        self.assertEqual([TX.get_texel(TX.page_of(out), x, 3) for x in (4, 5, 6, 7)],
                         [TX.get_texel(TX.page_of(tim), 4, 3), 10, 1, 15])             # x impar = nibble alto; vizinhos intactos
        self.assertEqual(TX.get_texel(TX.page_of(out), 0, 0), 9)
        self.assertEqual(struct.unpack_from("<16H", out, TX.CLUT_AT + 64), tuple(range(100, 116)))
        edits = {"formato": 1, "ex2_id": 22, "slot": 12, "pagina_crc32": TX.crc(page),
                 "roupas": [{"paletas_crc32": TX.crc(clut[:512]), **roupa,
                             "resultado": {"pagina_crc32": TX.crc(TX.page_of(out)), "paletas_crc32": TX.crc(TX.palettes_of(out))}}] * 3}
        done, state = TX.apply_edits(tim, edits, 1)
        self.assertEqual((state, done), ("aplicada", out))
        bad = bytearray(tim)
        bad[TX.PAGE_AT + 77] ^= 1                                                            # pagina que nao e a esperada
        kept, state = TX.apply_edits(bytes(bad), edits, 1)
        self.assertEqual((state, kept), ("guarda", bytes(bad)))
        bad = bytearray(tim)
        bad[TX.CLUT_AT + 3] ^= 1                                                             # paletas que nao sao as esperadas
        self.assertEqual(TX.apply_edits(bytes(bad), edits, 0)[1], "guarda")
        edits["roupas"][0]["resultado"]["pagina_crc32"] ^= 1                                 # CRC do resultado errado: erro
        with self.assertRaises(TX.TextureError):
            TX.apply_edits(tim, edits, 0)

    def test_apply_to_tim_only_for_its_fighter_and_slot(self):
        tim = bytes(TX.PAGE_AT + TX.PAGE_BYTES)
        edits = {"ex2_id": 22, "slot": 12}
        self.assertEqual(TX.apply_to_tim(tim, 22, 12, 0, None), (tim, None))
        self.assertEqual(TX.apply_to_tim(tim, 23, 12, 0, edits), (tim, None))
        self.assertEqual(TX.apply_to_tim(tim, 22, 5, 0, edits), (tim, None))


@unittest.skipUnless(HAVE_DISCS, "precisa de disc-a e disc-ex2")
class Real(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stock = R.load_stock()
        cls.first, cls.every = R.raster(cls.stock["polys"])
        cls.edits = TX.load()

    def test_coverage_is_the_models_area(self):
        self.assertEqual(len(self.first), 21304)                    # a conta do coordenador (mesma rasterizacao do Model View)
        self.assertEqual(sorted(set(self.first.values())), [0, 1, 2, 3, 4])
        self.assertTrue(all(y < 128 for _x, y in self.first))      # metade de baixo: sprites, fora do modelo

    def test_json_is_consistent_with_the_disc_and_the_mesh(self):
        self.assertEqual(R.check_edits(self.stock, self.edits), [])

    def test_json_text_is_stable(self):
        self.assertEqual(R.dump_json(self.edits), TX.EDITS_PATH.read_text(encoding="utf-8"))

    def test_applied_costume_only_changes_the_model_area_and_the_five_palettes(self):
        for k in range(3):
            tim = self.stock["tims"][k]
            out, state = TX.apply_edits(tim, self.edits, k)
            self.assertEqual(state, "aplicada")
            page0, page1 = TX.page_of(tim), TX.page_of(out)
            pal0, pal1 = struct.unpack_from("<256H", tim, TX.CLUT_AT), struct.unpack_from("<256H", out, TX.CLUT_AT)
            self.assertEqual(pal0[80:], pal1[80:])                                      # paletas 5..15 como no EX2
            self.assertEqual(tim[:TX.CLUT_AT], out[:TX.CLUT_AT])
            changed = [(x, y) for y in range(256) for x in range(256) if TX.get_texel(page0, x, y) != TX.get_texel(page1, x, y)]
            self.assertTrue(changed)
            self.assertTrue(all(xy in self.first for xy in changed))                    # fora dos poligonos: identico ao original
            for i in range(80):
                self.assertEqual(pal0[i] & 0x8000, pal1[i] & 0x8000)                    # o bit STP e o original
            self.assertTrue(all(len(c) == 16 for c in self.edits["roupas"][k]["paletas"].values()))
            for (x, y), p in self.first.items():
                self.assertNotEqual(pal1[16 * p + TX.get_texel(page1, x, y)], 0)       # nunca 0x0000 opaco no modelo

    def test_build_uses_the_edits_by_default_and_the_pure_conversion_without_them(self):
        T = R.T
        exe_a, exe_e = T.read_disc(T.DISC_A, T.EXE_A), T.read_disc(T.DISC_E, T.EXE_E)
        slot = T.read_disc(T.DISC_A, "PL/P0C.PAC")
        ex2 = T.read_disc(T.DISC_E, R.X.pac_path(0x16))
        kao = T.read_disc(T.DISC_E, R.X.kao_name(exe_e, 0x16).replace("\\", "/").lstrip("/").split(";")[0])
        pure, info0 = T.build(slot, exe_a, 0x0C, ex2, kao, exe_e, 0x16, 0, texture=None)
        auto, info1 = T.build(slot, exe_a, 0x0C, ex2, kao, exe_e, 0x16, 0)
        self.assertEqual((info0["textura"], info1["textura"]), (None, "aplicada"))
        self.assertEqual(len(pure), len(auto))
        self.assertEqual(pure[:self._tim(pure)], auto[:self._tim(auto)])                # tudo antes da TIM da roupa igual
        self.assertNotEqual(pure, auto)
        other, info2 = T.build(slot, exe_a, 0x0C, ex2, kao, exe_e, 0x16, 0, texture=dict(self.edits, slot=1))   # outro slot: nada
        self.assertEqual((other, info2["textura"]), (pure, None))
        bad = dict(self.edits, pagina_crc32=self.edits["pagina_crc32"] ^ 1)              # pagina que nao bate: guarda
        guarded, info3 = T.build(slot, exe_a, 0x0C, ex2, kao, exe_e, 0x16, 0, texture=bad)
        self.assertEqual((guarded, info3["textura"]), (pure, "guarda"))

    @staticmethod
    def _tim(pac):
        return struct.unpack_from("<I", pac, 12)[0]

    def test_header_matches_the_json(self):
        text = HEADER.read_text(encoding="utf-8")
        self.assertEqual(text, R.emit_header(self.edits))
        runs = sum(len(r["trechos"]) for r in self.edits["roupas"])
        found = re.findall(r"\{([012]),(\d+),(\d+),(\d+)\}", text)
        want = [(str(k), str(y), str(x0), str(len(d))) for k, r in enumerate(self.edits["roupas"]) for y, x0, d in r["trechos"]]
        self.assertEqual(found, want)
        for k, r in enumerate(self.edits["roupas"]):
            digits = "".join(t[2] for t in r["trechos"])
            body = text.split(f"sg_tex_hex_{k}[] =")[1].split(";")[0]
            self.assertEqual("".join(line.strip().strip('"') for line in body.strip().splitlines()), digits)
            self.assertIn(f"0x{r['paletas_crc32']:08X}u", text)
            self.assertIn(f"0x{r['resultado']['pagina_crc32']:08X}u", text)
        self.assertIn(f"sg_tex_page_crc = 0x{self.edits['pagina_crc32']:08X}u", text)
        self.assertEqual(text.count("static const SgTexPal sg_tex_pals[]"), 1)

    def test_header_has_numbers_only(self):
        text = HEADER.read_text(encoding="utf-8")
        self.assertNotIn("\x00", text)
        pal_lines = [ln for ln in text.splitlines() if ln.startswith("    {") and "{0x" in ln]
        self.assertEqual(len(pal_lines), sum(len(r["paletas"]) for r in self.edits["roupas"]))

    def test_synthetic_import_reproduces_every_color_and_leaves_the_rest(self):
        """Um PNG sintetico (a textura do EX2 com as cores clareadas) passa por todo o caminho do import."""
        pngs = []
        for k in range(3):
            tim = self.stock["tims"][k]
            page, pals = TX.page_of(tim), struct.unpack_from("<256H", tim, TX.CLUT_AT)
            png = {}
            for y in range(256):
                for x in range(256):
                    v = pals[16 * self.first.get((x, y), 0) + TX.get_texel(page, x, y)]
                    r, g, b = R.rgb5(v)
                    png[(x, y)] = R.pack15(min(31, r + 3), min(31, g + 2), b) or 0x0421
            pngs.append(png)
        edits = R.build_edits(self.stock, pngs)
        self.assertEqual(R.check_edits(self.stock, edits), [])
        self.assertEqual(R.dump_json(R.build_edits(self.stock, pngs)), R.dump_json(edits))           # estavel
        for k in range(3):
            out, state = TX.apply_edits(self.stock["tims"][k], edits, k)
            self.assertEqual(state, "aplicada")
            page, pals = TX.page_of(out), struct.unpack_from("<256H", out, TX.CLUT_AT)
            for (x, y), p in self.first.items():
                self.assertEqual(pals[16 * p + TX.get_texel(page, x, y)] & 0x7FFF, pngs[k][(x, y)], (k, x, y))

    @unittest.skipUnless(HAVE_PNGS, "precisa dos PNGs em local/sagat_texture (fora do Git)")
    def test_import_of_the_owners_pngs_reproduces_their_colors_and_the_committed_json(self):
        pngs = [R.png_colors(p) for p in PNGS]
        edits = R.build_edits(self.stock, pngs)
        self.assertEqual(R.dump_json(edits), TX.EDITS_PATH.read_text(encoding="utf-8"))   # import duas vezes = o mesmo arquivo
        self.assertEqual(R.dump_json(R.build_edits(self.stock, pngs)), R.dump_json(edits))
        for k in range(3):
            out, _ = TX.apply_edits(self.stock["tims"][k], edits, k)
            page, pals = TX.page_of(out), struct.unpack_from("<256H", out, TX.CLUT_AT)
            for (x, y), p in self.first.items():
                self.assertEqual(pals[16 * p + TX.get_texel(page, x, y)] & 0x7FFF, pngs[k][(x, y)], (k, x, y))
            for p in edits["roupas"][k]["paletas"]:
                used = {TX.get_texel(page, x, y) for (x, y), q in self.first.items() if q == int(p)}
                self.assertLessEqual(len(used), 16)

    @unittest.skipUnless(HAVE_PNGS, "precisa dos PNGs em local/sagat_texture (fora do Git)")
    def test_preview_matches_the_input_on_the_model_area(self):
        with tmp() as d:
            import io
            import contextlib
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(R.cmd_preview(d), 0)
            self.assertEqual(buf.getvalue().count("diferentes da entrada (5 bits): 0 de 21304"), 3, buf.getvalue())
            for k in (1, 2, 3):
                self.assertTrue((Path(d) / f"roupa{k}_final.png").is_file())
                self.assertTrue((Path(d) / f"roupa{k}_comparacao.png").is_file())


if __name__ == "__main__":
    unittest.main()
