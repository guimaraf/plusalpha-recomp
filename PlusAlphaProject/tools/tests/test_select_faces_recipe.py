"""Testes de tools/select_faces_recipe.py: nomes montados com a fonte do disco, base dos rostos, ida e volta dos PNGs, o
cabecalho em dia, a paridade com select_faces.c (compilado com o gcc do PATH) e a ligacao com o plugin."""
import json
import re
import shutil
import subprocess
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

# O plugin de verdade, com a RAM e o disco trocados por vetores: grava o que cada nome manda para a VRAM.
HARNESS = r"""
#include <stdio.h>
#include "select_faces.c"
static uint8_t ram[0x200000];
static const char* font_path;
static FILE* sent;
uint32_t xc_vblanks;
uint8_t xc_shown(uint32_t side) { (void)side; return 0; }
void xc_site(const char* id, uint32_t a, uint32_t w, void (*f)(struct CPUState*, uint32_t)) { (void)id; (void)a; (void)w; (void)f; }
int xc_ex2_disc(Ex2Disc* disc) { (void)disc; return 0; }
int ex2_find_file(const Ex2Disc* d, const char* n, const uint8_t** p, uint32_t* s) { (void)d; (void)n; (void)p; (void)s; return 0; }
void psx_mod_counter_add(const char* name, uint32_t n) { (void)name; (void)n; }
uint8_t psx_mod_read_byte(uint32_t a) { return ram[a & 0x1FFFFF]; }
uint16_t psx_mod_read_half(uint32_t a) { uint16_t v; memcpy(&v, ram + (a & 0x1FFFFF), 2); return v; }
uint32_t psx_mod_read_word(uint32_t a) { uint32_t v; memcpy(&v, ram + (a & 0x1FFFFF), 4); return v; }
void psx_mod_write_byte(uint32_t a, uint8_t v) { ram[a & 0x1FFFFF] = v; }
void psx_mod_write_half(uint32_t a, uint16_t v) { memcpy(ram + (a & 0x1FFFFF), &v, 2); }
int psx_mod_host_write_ram(uint32_t a, const void* d, uint32_t n) { memcpy(ram + (a & 0x1FFFFF), d, n); return 1; }
int psx_mod_read_disc_file(const char* path, void* out, uint32_t cap, uint32_t* got) {
    FILE* f = strcmp(path, SF_FONT_FILE) ? NULL : fopen(font_path, "rb");
    if (!f) return 0;
    *got = (uint32_t)fread(out, 1, cap, f);
    fclose(f);
    return 1;
}
int psx_mod_psyq_load_image(uint32_t x, uint32_t y, uint32_t w, uint32_t h, uint32_t from) {
    (void)x; (void)y;
    return fwrite(ram + (from & 0x1FFFFF), 1, w * h * 2u, sent) == w * h * 2u;
}
int main(int argc, char** argv) {
    if (argc != 3 || !(sent = fopen(argv[2], "wb"))) return 2;
    font_path = argv[1];
    for (uint32_t who = 0; who < SF_COUNT; ++who) if (!sf_name(0, who)) return 1;
    return fclose(sent);
}
"""


def letters(word):
    return [(c, 0) for c in word]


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
                          for x in range(a, b) if F.glyph_index(SRC.font, k, x, y - 1) >= F.INK)
            drawn = sum(p >= F.INK for row in F.compose(SRC.font, name)[0] for p in row)
            self.assertLessEqual(letters - drawn, 6, name)

    def test_every_letter_is_whole_and_alone(self):
        """Cada letra fecha numa peca so: um corte errado traz um resto da vizinha."""
        for key in [k for k in F.GLYPHS if k != "SAKURA"] + list(F.DRAWN):
            ink = {(x, r) for r, (a, b) in enumerate(F.glyph_spans(SRC.font, key)) for x in range(a, b)
                   if F.glyph_index(SRC.font, key, x, r) >= F.INK}
            todo = [min(ink)]
            seen = set(todo)
            while todo:
                x, y = todo.pop()
                near = {(x + i, y + j) for i in (-1, 0, 1) for j in (-1, 0, 1)} & ink - seen
                seen |= near
                todo += near
            self.assertEqual(len(ink - seen), 0, key)
            self.assertEqual(len({y for _, y in ink}), 3 if key == "." else F.ROWS, key)

    @unittest.skipUnless(shutil.which("gcc"), "precisa do gcc")
    def test_plugin_draws_the_same_names(self):
        names = {"esaku": letters("QVWX"), "sagat": letters("VULCANO"), "hayate": letters("SHARON"), "blanka": letters("GEIST."),
                 "kairi": letters("AREA")}
        root = F.PROJECT.parent / ".tmp" / "claude"
        for table in (F.NAMES, names):
            with tempfile.TemporaryDirectory(dir=root if root.is_dir() else None) as tmp, mock.patch.object(F, "NAMES", table):
                tmp = Path(tmp)
                shutil.copy(F.HEADER.parent / "select_faces.c", tmp)
                (tmp / "select_faces_recipe.h").write_text(F.emit_header(SRC), encoding="utf-8")
                (tmp / "main.c").write_text(HARNESS, encoding="utf-8")
                (tmp / "font.bin").write_bytes(SRC.font)
                build = subprocess.run(["gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-I", str(F.HEADER.parent), "-I",
                                        str(F.PROJECT.parent / "psxrecomp" / "runtime" / "include"), "main.c", "-o", "names.exe"],
                                       cwd=tmp, capture_output=True, text=True)
                self.assertEqual(build.returncode, 0, build.stderr)
                subprocess.run([str(tmp / "names.exe"), "font.bin", "out.bin"], cwd=tmp, check=True)
                got = (tmp / "out.bin").read_bytes()
                want = b""
                for name in F.FIGHTERS:
                    for row in F.compose(SRC.font, name)[0]:
                        row = row + [0] * (F.NAME_W - len(row))
                        want += bytes(a | b << 4 for a, b in zip(row[::2], row[1::2]))
                self.assertEqual(got, want)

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
    def test_drawn_letters_fit_the_table(self):
        self.assertFalse(set(F.DRAWN) & set(F.GLYPHS))
        for key, rows in F.DRAWN.items():
            self.assertEqual(len(rows), F.ROWS, key)
            self.assertTrue(all(0 < len(r) <= F.ART_W and set(r) <= set(F.TONES) and r.strip() for r in rows), key)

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
