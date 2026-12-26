"""Testes de tools/select_faces_recipe.py: nomes montados com a fonte do disco, base dos rostos, ida e volta dos PNGs, o
cabecalho em dia e a ligacao com o plugin."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import select_faces_recipe as F  # noqa: E402

try:
    SRC = F.Sources()
except Exception:                                          # sem os discos do jogador
    SRC = None


@unittest.skipIf(SRC is None, "precisa dos dois discos")
class SelectFaces(unittest.TestCase):
    def test_names_fit_and_keep_the_font(self):
        for name in F.FIGHTERS:
            px, width = F.compose(SRC.font, name)
            self.assertLessEqual(width, F.NAME_W)
            self.assertEqual(width % 2, 0)
            self.assertTrue(set(sum(px, [])) <= {0, 1, 13, 14, 15})
            self.assertTrue(all(row[-1] < F.INK for row in px))      # a tinta nao encosta na borda direita

    def test_letters_do_not_overlap_or_lose_ink(self):
        for name in F.FIGHTERS:
            items, _ = F.layout(SRC.font, name)
            letters = sum(1 for k, _ in items for (a, b), y in zip(F.glyph_spans(SRC.font, k), range(1, 17))
                          for x in range(a, b) if F.font_index(SRC.font, F.GLYPHS[k][0] + x, F.GLYPHS[k][1] + y) >= F.INK)
            drawn = sum(p >= F.INK for row in F.compose(SRC.font, name)[0] for p in row)
            self.assertLessEqual(letters - drawn, 6, name)

    def test_faces_are_opaque(self):
        for name in F.FIGHTERS:
            px = F.base_face(SRC, name)
            self.assertEqual(len(px), F.FACE_W * F.FACE_H)
            self.assertTrue(all(p & 0x8000 for p in px))
            self.assertGreater(len(set(px)), 10)

    def test_export_import_keeps_only_what_changed(self):
        from PIL import Image
        with tempfile.TemporaryDirectory(dir=TOOLS.parent / "local" if (TOOLS.parent / "local").is_dir() else None) as tmp:
            with mock.patch.object(F, "EDITS_FILE", Path(tmp) / "edits.json"), \
                    mock.patch.object(F.load_edits, "__defaults__", (Path(tmp) / "edits.json",)), mock.patch("builtins.print"):
                F.export(SRC, tmp)
                F.import_faces(SRC, tmp)
                self.assertTrue(all(not e for e in F.load_edits().values()))
                path = Path(tmp) / F.png_name("sagat")
                with Image.open(path) as im:
                    im = im.convert("RGB")
                im.putpixel((3, 2), (255, 0, 255))
                im.save(path)
                F.import_faces(SRC, tmp)
                self.assertEqual(json.loads(F.EDITS_FILE.read_text(encoding="utf-8"))["sagat"], {str(2 * 48 + 3): "7C1F"})
                Image.new("RGB", (40, 40)).save(path)
                with self.assertRaises(ValueError):
                    F.import_faces(SRC, tmp)

    def test_committed_header_is_current(self):
        self.assertEqual(F.HEADER.read_text(encoding="utf-8"), F.emit_header(SRC))


class Wiring(unittest.TestCase):
    def test_order_follows_the_plugin_enum(self):
        text = (F.HEADER.parents[1] / "extra_characters.h").read_text(encoding="utf-8")
        order = re.search(r"enum \{ XC_NONE, ([^}]*) \}", text).group(1).replace("XC_EVIL_SAKURA", "XC_ESAKU")
        self.assertEqual([x.strip()[3:].lower() for x in order.split(",")], list(F.FIGHTERS))

    def test_hook_is_listed(self):
        sites = re.search(r"mod_instruction_sites = \[(.*?)\]", (F.PROJECT / "game.toml").read_text(encoding="utf-8")).group(1)
        code = (F.HEADER.parent / "select_faces.c").read_text(encoding="utf-8")
        site = re.search(r"SF_SITE_NAME\s+0x(\w+)u", code).group(1)
        self.assertIn(site.lower(), sites.lower())


if __name__ == "__main__":
    unittest.main()
