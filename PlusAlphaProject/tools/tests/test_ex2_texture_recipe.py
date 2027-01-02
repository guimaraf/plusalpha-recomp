"""Testes de tools/ex2_texture_recipe.py e tools/model_view2/ex2_texture.py: a textura propria do Sagat, do Hayate, do Blanka e do Kairi.

As partes puras usam dados sinteticos. As conferencias com o disco do EX2 (e, para o reimport, com os PNGs do dono em
local/<lutador>_texture, fora do Git) sao puladas sem eles."""
import re
import struct
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
PROJECT = TOOLS.parent
sys.path[:0] = [str(TOOLS / "model_view2"), str(TOOLS)]

import ex2_texture as TX  # noqa: E402
import ex2_texture_recipe as R  # noqa: E402

HAVE_DISCS = R.T.DISC_A.is_file() and R.T.DISC_E.is_file()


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

    def test_margin_copies_the_nearest_edge_and_stays_in_the_models_rows(self):
        out = R.margin({(5, 0): 0, (6, 0): 0, (5, 1): 0})
        self.assertEqual((out[(4, 0)], out[(3, 0)], out[(8, 0)], out[(6, 1)]), ((5, 0), (5, 0), (6, 0), (5, 1)))
        self.assertNotIn((2, 0), out)
        self.assertNotIn((5, 2), out)                               # abaixo da ultima linha do modelo: sprites
        self.assertNotIn((5, 0), out)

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

    def test_single_palette_is_the_same_everywhere_and_keeps_the_transparent_texels(self):
        page = bytearray(TX.PAGE_BYTES)
        page[0] = 0x10                                              # (0, 0) indice 0, (1, 0) indice 1
        pals = [0] + [0x1000 + i for i in range(15)] + [0x2000 + i for i in range(16)]
        first = {(0, 0): 0, (1, 0): 0, (2, 0): 1, (3, 0): 1}
        every = {t: {q} for t, q in first.items()}
        png = {(0, 0): None, (1, 0): 0x7FFF, (2, 0): None, (3, 0): 0x0421}
        new, assign = R.plan_single(bytes(page), pals, first, every, png, "t")
        self.assertEqual((new[0][0], new[1][0]), (0, R.BLACK))      # preto pintado onde o EX2 era opaco nao vira furo
        self.assertEqual(new[0][1:], new[1][1:])
        self.assertEqual((assign[0], assign[1][0x7FFF]), (assign[1], 2))
        with self.assertRaises(R.RecipeError):                      # transparente no EX2 e pintado no PNG
            R.plan_single(bytes(page), pals, first, every, {**png, (0, 0): 0x7FFF}, "t")
        with self.assertRaises(R.RecipeError):                      # transparente e furo na mesma paleta
            R.plan_single(bytes(page), pals, first, every, {**png, (1, 0): None}, "t")
        shared = {**every, (0, 0): {0, 1}}                          # a emenda transparente da 0 era opaca na 1: cor vizinha
        new, _assign = R.plan_single(bytes(page), pals, first, shared, {**png, (2, 0): 0x0421}, "t")
        self.assertEqual((new[0][0], new[1][0]), (0, 0x0421))
        many = {(x, 0): 1 for x in range(17)}
        with self.assertRaises(R.RecipeError):
            R.plan_single(bytes(page), pals, many, {t: {1} for t in many}, {(x, 0): 0x100 + x for x in range(17)}, "t")


class Real:
    """O que vale para todos; `name`, `area` (texels cobertos) e `palettes` (as do modelo) vem de cada classe."""
    @classmethod
    def setUpClass(cls):
        cls.f = R.FIGHTERS[cls.name]
        cls.stock = R.load_stock(cls.f)
        cls.first, cls.every = R.raster(cls.stock["polys"])
        cls.edits = TX.load(cls.f.edits_path)

    def pngs(self):
        paths = [self.f.src_dir / n for n in self.f.png_names]
        if not all(p.is_file() for p in paths):
            self.skipTest(f"precisa dos PNGs em {self.f.src_dir} (fora do Git)")
        return [R.repaint(self.f, self.stock, k, R.png_colors(p)) for k, p in enumerate(paths)]

    def test_coverage_is_the_models_area(self):
        self.assertEqual(len(self.first), self.area)                # a mesma rasterizacao do Model View
        self.assertEqual(sorted(set(self.first.values())), list(range(self.palettes)))
        self.assertTrue(all(t[1] < 128 or t in self.f.moved for t in self.first))      # metade de baixo: sprites, fora do modelo

    def test_json_is_consistent_with_the_disc_and_the_mesh(self):
        self.assertEqual(R.check_edits(self.f, self.stock, self.edits), [])

    def test_json_text_is_stable(self):
        self.assertEqual(R.dump_json(self.edits), self.f.edits_path.read_text(encoding="utf-8"))

    def test_applied_costume_only_changes_the_model_area_and_its_palettes(self):
        for k in range(3):
            tim = self.stock["tims"][k]
            out, state = TX.apply_edits(tim, self.edits, k)
            self.assertEqual(state, "aplicada")
            page0, page1 = TX.page_of(tim), TX.page_of(out)
            pal0, pal1 = struct.unpack_from("<256H", tim, TX.CLUT_AT), struct.unpack_from("<256H", out, TX.CLUT_AT)
            self.assertEqual(pal0[16 * self.palettes:], pal1[16 * self.palettes:])      # as outras como no EX2
            self.assertEqual(tim[:TX.CLUT_AT], out[:TX.CLUT_AT])
            changed = [(x, y) for y in range(256) for x in range(256) if TX.get_texel(page0, x, y) != TX.get_texel(page1, x, y)]
            self.assertTrue(changed)
            area = set(self.first) | set(R.padding(self.f, self.first))
            self.assertTrue(all(xy in area for xy in changed))                    # fora dos poligonos: identico ao original
            if self.f.single:                                                           # uma borda sai igual em qualquer paleta
                self.assertEqual(len({pal1[16 * p + 1:16 * p + 16] for p in range(self.palettes) if p not in self.f.original}), 1)
            else:
                for i in range(16 * self.palettes):
                    self.assertEqual(pal0[i] & 0x8000, pal1[i] & 0x8000)                # o bit STP e o original
            self.assertTrue(all(len(c) == 16 for c in self.edits["roupas"][k]["paletas"].values()))
            for (x, y), covers in self.every.items():
                for p in covers:
                    self.assertEqual(pal1[16 * p + TX.get_texel(page1, x, y)] == 0,     # so e transparente o que ja era
                                     pal0[16 * p + TX.get_texel(page0, *self.f.moved.get((x, y), (x, y)))] == 0)

    def test_header_matches_the_json(self):
        text = self.f.header_path.read_text(encoding="utf-8")
        self.assertEqual(text, R.emit_header(self.f, self.edits))
        runs = sum(len(r["trechos"]) for r in self.edits["roupas"])
        found = re.findall(r"\{([012]),(\d+),(\d+),(\d+)\}", text)
        want = [(str(k), str(y), str(x0), str(len(d))) for k, r in enumerate(self.edits["roupas"]) for y, x0, d in r["trechos"]]
        self.assertEqual(found, want)
        for k, r in enumerate(self.edits["roupas"]):
            digits = "".join(t[2] for t in r["trechos"])
            body = text.split(f"{self.name}_tex_hex_{k}[] =")[1].split(";")[0]
            self.assertEqual("".join(line.strip().strip('"') for line in body.strip().splitlines()), digits)
            self.assertIn(f"0x{r['paletas_crc32']:08X}u", text)
            self.assertIn(f"0x{r['resultado']['pagina_crc32']:08X}u", text)
        self.assertIn(f".page_crc = 0x{self.edits['pagina_crc32']:08X}u", text)
        self.assertEqual(text.count(f"static const Ex2TexPal {self.name}_tex_pals[]"), 1)

    def test_header_has_numbers_only(self):
        text = self.f.header_path.read_text(encoding="utf-8")
        self.assertNotIn("\x00", text)
        pal_lines = [ln for ln in text.splitlines() if ln.startswith("    {") and "{0x" in ln]
        self.assertEqual(len(pal_lines), sum(len(r["paletas"]) for r in self.edits["roupas"]))

    def test_import_of_the_owners_pngs_reproduces_their_colors_and_the_committed_json(self):
        pngs = self.pngs()
        edits = R.build_edits(self.f, self.stock, pngs)
        self.assertEqual(R.dump_json(edits), self.f.edits_path.read_text(encoding="utf-8"))   # import duas vezes = o mesmo arquivo
        self.assertEqual(R.dump_json(R.build_edits(self.f, self.stock, pngs)), R.dump_json(edits))
        for k in range(3):
            out, _ = TX.apply_edits(self.stock["tims"][k], edits, k)
            page, pals = TX.page_of(out), struct.unpack_from("<256H", out, TX.CLUT_AT)
            for (x, y), p in self.first.items():
                want = pngs[k][(x, y)]
                if want is None:                                                         # transparente, ou preto pintado
                    was = struct.unpack_from("<H", self.stock["tims"][k], TX.CLUT_AT + 32 * p + 2 * TX.get_texel(
                        TX.page_of(self.stock["tims"][k]), x, y))[0]
                    want = R.BLACK if was else 0
                self.assertEqual(pals[16 * p + TX.get_texel(page, x, y)] & 0x7FFF, want, (k, x, y))
            for p in edits["roupas"][k]["paletas"]:
                used = {TX.get_texel(page, x, y) for (x, y), q in self.first.items() if q == int(p)}
                self.assertLessEqual(len(used), 16)

    def test_preview_matches_the_input_on_the_model_area(self):
        self.pngs()
        with tmp() as d:
            import io
            import contextlib
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(R.cmd_preview(self.f, d), 0)
            self.assertEqual(buf.getvalue().count(f"diferentes da entrada (5 bits): 0 de {self.area}"), 3, buf.getvalue())
            for k in (1, 2, 3):
                self.assertTrue((Path(d) / f"roupa{k}_final.png").is_file())
                self.assertTrue((Path(d) / f"roupa{k}_comparacao.png").is_file())


@unittest.skipUnless(HAVE_DISCS, "precisa de disc-a e disc-ex2")
class Sagat(Real, unittest.TestCase):
    name, area, palettes = "sagat", 21304, 5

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
        edits = R.build_edits(self.f, self.stock, pngs)
        self.assertEqual(R.check_edits(self.f, self.stock, edits), [])
        self.assertEqual(R.dump_json(R.build_edits(self.f, self.stock, pngs)), R.dump_json(edits))           # estavel
        for k in range(3):
            out, state = TX.apply_edits(self.stock["tims"][k], edits, k)
            self.assertEqual(state, "aplicada")
            page, pals = TX.page_of(out), struct.unpack_from("<256H", out, TX.CLUT_AT)
            for (x, y), p in self.first.items():
                self.assertEqual(pals[16 * p + TX.get_texel(page, x, y)] & 0x7FFF, pngs[k][(x, y)], (k, x, y))


@unittest.skipUnless(HAVE_DISCS, "precisa de disc-a e disc-ex2")
class Hayate(Real, unittest.TestCase):
    name, area, palettes = "hayate", 27220, 15

    def test_skirt_is_the_ex2s(self):
        skirt = {t for t, p in self.first.items() if p == 11}
        self.assertEqual((len(skirt), min(skirt), max(skirt)), (1024, (224, 48), (255, 79)))
        for k in range(3):
            tim = self.stock["tims"][k]
            out = TX.apply_edits(tim, self.edits, k)[0]
            self.assertEqual(out[TX.CLUT_AT + 32 * 11:][:32], tim[TX.CLUT_AT + 32 * 11:][:32])
            self.assertTrue(all(TX.get_texel(TX.page_of(out), *t) == TX.get_texel(TX.page_of(tim), *t) for t in skirt))

    def test_ponytail_has_the_browns_of_the_painted_hair(self):
        for k, roupa in enumerate(self.edits["roupas"]):
            tim = self.stock["tims"][k]
            out = TX.apply_edits(tim, self.edits, k)[0]
            page, pal = TX.page_of(out), struct.unpack_from("<16H", out, TX.CLUT_AT + 32 * 2)
            texels = lambda x0, y0: [pal[TX.get_texel(page, x, y)] for y in range(y0, y0 + 32) for x in range(x0, x0 + 32)]  # noqa: E731
            tail, hair = Counter(texels(224, 80)), Counter(texels(32, 64))
            self.assertEqual(tail.pop(0), 124)                                          # as falhas entre as pontas
            self.assertEqual(set(tail), {c for c, _n in hair.most_common(2)})           # os dois marrons do cabelo
            self.assertGreater(min(tail.values()), 200)


@unittest.skipUnless(HAVE_DISCS, "precisa de disc-a e disc-ex2")
class Blanka(Real, unittest.TestCase):
    name, area, palettes = "blanka", 24526, 5

    def test_shock_face_is_the_painted_one_with_other_eyes(self):
        for k, roupa in enumerate(self.edits["roupas"]):
            page = TX.page_of(self.stock["tims"][k])
            out = TX.page_of(TX.apply_edits(self.stock["tims"][k], self.edits, k)[0])
            face = R.shock_face(self.stock["kao"], page, out, roupa["rosto"])
            diff = [(x, y) for y in range(64) for x in range(64) if face[y][x] != TX.get_texel(out, x, y)]
            self.assertTrue(diff)
            self.assertTrue(all(16 <= y < 32 for _x, y in diff), (k, diff[:3], diff[-3:]))      # so a faixa dos olhos


@unittest.skipUnless(HAVE_DISCS, "precisa de disc-a e disc-ex2")
class Kairi(Real, unittest.TestCase):
    name, area, palettes = "kairi", 26417 + 256 + 1, 6           # o corpo, o cabelo comprido e o texel das pontas da faixa

    def test_the_long_hair_has_the_colors_of_the_head_and_leaves_the_skin_alone(self):
        """O desenho dele no EX2 tambem e pele: vai para um canto vazio, e os texels originais ficam com a cor da pele."""
        self.assertEqual(len(self.f.moved), 256)
        self.assertEqual({self.first[t] for t in self.f.moved}, {1})
        self.assertTrue(all(self.every[t] == {2} for t in self.f.moved.values() if t in self.every))
        for k in range(3):
            page, pals = TX.page_of(self.stock["tims"][k]), TX.page_of(TX.apply_edits(self.stock["tims"][k], self.edits, k)[0])
            clut = struct.unpack_from("<256H", TX.apply_edits(self.stock["tims"][k], self.edits, k)[0], TX.CLUT_AT)
            head = Counter(clut[16 + TX.get_texel(pals, *t)] for t, p in self.first.items() if p == 1 and t[1] < 128)
            hair = Counter(clut[16 + TX.get_texel(pals, *t)] for t in self.f.moved)
            self.assertTrue(set(hair) <= {c for c, n in head.items() if n > 100}, (k, hair))
            self.assertNotIn(0, hair)
            self.assertEqual((self.first[64, 111], clut[16 * 5 + TX.get_texel(pals, 64, 111)]), (5, 0x0421))       # a faixa e preta
            self.assertFalse(any(TX.get_texel(page, *t) for t in self.f.moved))

    def test_fringe_and_trouser_hem_keep_the_ex2_cutouts(self):
        for k in range(3):
            out = TX.apply_edits(self.stock["tims"][k], self.edits, k)[0]
            page, pals = TX.page_of(out), struct.unpack_from("<256H", out, TX.CLUT_AT)
            clear = Counter(p for t, p in self.first.items() if pals[16 * p + TX.get_texel(page, *t)] == 0)
            self.assertEqual(clear, {1: 327, 4: 53})


if __name__ == "__main__":
    unittest.main()
