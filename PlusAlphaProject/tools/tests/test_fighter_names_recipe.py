"""Testes de tools/fighter_names_recipe.py: leitura do PNG indexado, empacotamento 4bpp, cabecalho gerado e (com o disco) a
paleta e o layout das celulas do atlas. As conferencias com o disco sao puladas sem disc-a."""
import re
import struct
import sys
import unittest
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
sys.path[:0] = [str(TOOLS)]

import fighter_names_recipe as F  # noqa: E402

DISC = TOOLS.parent / "disc-a" / "Street Fighter EX Plus Alpha (USA).bin"


def make_png(w, h, rows, depth=8, filt=0):
    """PNG indexado minimo (paleta de 16 cores); `rows` sao listas de indices."""
    raw = b""
    for r in rows:
        if depth == 8:
            line = bytes(r)
        else:
            line = bytes((r[i] << 4) | (r[i + 1] if i + 1 < len(r) else 0) for i in range(0, len(r), 2))
        raw += bytes([filt]) + line
    chunk = lambda k, b: struct.pack(">I", len(b)) + k + b + struct.pack(">I", zlib.crc32(k + b))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, depth, 3, 0, 0, 0)) +
            chunk(b"PLTE", bytes(range(48))) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


class Pure(unittest.TestCase):
    def test_read_png_depths_and_sub_filter(self):
        rows = [[(x + y) % 16 for x in range(48)] for y in range(8)]
        for depth in (8, 4):
            w, h, px, pal = F.read_png(make_png(48, 8, rows, depth))
            self.assertEqual((w, h), (48, 8))
            self.assertEqual(px, [v for r in rows for v in r])
            self.assertEqual(len(pal), 16)
        self.assertEqual(F.read_png(make_png(2, 1, [[1, 2]], 8, filt=1))[2], [1, 3])   # Sub: 1, 1+2

    def test_pack_even_pixel_in_low_nibble(self):
        self.assertEqual(F.pack_4bpp([0x1, 0x2, 0xF, 0x0]), bytes([0x21, 0x0F]))

    def test_images_have_format_the_plugin_needs(self):
        pals = []
        for _, name in F.IMAGES:
            px, pal = F.load_image(name)
            self.assertEqual(len(px), F.W * F.H)
            self.assertLessEqual(max(px), 15)
            pals.append(pal)
        self.assertTrue(all(p == pals[0] for p in pals))
        self.assertTrue(F.check(disc=False))

    def test_committed_header_is_current(self):
        self.assertEqual((TOOLS.parent / "extra_mods" / "extra_characters" / "fighter_names" / "fighter_names_recipe.h").read_text(encoding="utf-8"), F.emit_header())

    def test_plugin_counters_follow_the_header_order(self):
        src = (TOOLS.parent / "extra_mods" / "extra_characters" / "fighter_names" / "fighter_names.c").read_text(encoding="utf-8")
        table = re.search(r"fn_counter\[FN_COUNT\] = \{([^}]*)\}", src).group(1)
        self.assertEqual(re.findall(r'"names\.(\w+)"', table), [k for k, _ in F.IMAGES])
        for key, _ in F.IMAGES:
            self.assertIn(f"return FN_{key.upper()};", src)

    def test_hayate_and_blanka_use_the_atlas_bar_and_ink(self):
        for name in ("nome_hayate_48x8.png", "nome_blanka_48x8.png"):
            self.check_bar(name)

    def check_bar(self, name):
        px, _ = F.load_image(name)
        bg, ink = (13, 11, 10, 10, 11, 13), (7, 6, 0, 0, 6, 7)
        for y in range(8):
            row = px[y * F.W:(y + 1) * F.W]
            if y in (0, 7):
                self.assertEqual(set(row), {F.TRANSPARENT})
                continue
            self.assertEqual((row[0], row[-1]), (F.TRANSPARENT, F.TRANSPARENT))
            self.assertEqual(set(row[1:-1]), {bg[y - 1], ink[y - 1]})

    def test_header_size(self):
        text = F.emit_header()
        self.assertEqual(len(re.findall(r"0x[0-9A-F]{2}", text)), len(F.IMAGES) * F.IMG_BYTES)


@unittest.skipUnless(DISC.is_file(), "disc-a ausente")
class WithDisc(unittest.TestCase):
    def test_palette_and_cell_layout_match_the_atlas(self):
        self.assertTrue(F.check())
        efft = F.read_atlas()
        cell = F.cell_pixels(efft, *F.CELL_RYU)
        self.assertEqual(len(cell), F.W * F.H)
        self.assertEqual(F.pack_4bpp(cell)[:F.ROW_BYTES], efft[F.ATLAS_PIXELS + (F.CELL_RYU[1] - F.ATLAS_V0) * F.ATLAS_ROW + 48:][:F.ROW_BYTES])

    def test_new_name_cells_are_not_read_by_the_name_table(self):
        import bloco_b_collector as BC
        exe = BC.build_iso().read_file("SLUS_005.48")
        start = 0x801AFAF8 - struct.unpack_from("<I", exe, 0x18)[0] + 0x800
        cells = [(exe[start + 4 * i], exe[start + 4 * i + 2]) for i in range(0x20)]
        self.assertEqual(cells[0x01], (48, 152))  # HOKUTO, na celula original
        for cell in ((48, 192), (144, 200)):
            self.assertNotIn(cell, cells)


if __name__ == "__main__":
    unittest.main()
