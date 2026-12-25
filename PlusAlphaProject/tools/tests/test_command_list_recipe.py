"""Testes de tools/command_list_recipe.py: comandos em palavras, limites da tela, cabecalho gerado, ligacao com o plugin e
(com o executavel) icones e pontos de gancho."""
import re
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

import command_list_recipe as C  # noqa: E402

PLUGIN = TOOLS.parent / "extra_mods" / "extra_characters" / "command_list" / "command_list.c"
ROWS = [(C.SPECIAL, "Teste", "236 + P")] * C.MIN_ROWS


class Commands(unittest.TestCase):
    def test_words_become_the_icons_of_the_stock_lists(self):
        for command, want in (("236 + P", "070500"), ("4 charge 6 + P", "0c270d0500"), ("press K rapidly", "26012a"),
                              ("air 236 236 + P", "1307070500"), ("623 + P P P or K K K", "090500000012010101"),
                              ("L P L P 6 L K H P lv3", "020002000d0201040028")):
            self.assertEqual(C.icons(command).hex(), want)

    def test_commands_that_do_not_fit_are_refused(self):
        for bad in ("", "236 + X", " ".join(["P"] * 12), "air air air air"):
            with self.assertRaises(ValueError):
                C.icons(bad)

    def test_limits_of_the_screen(self):
        C.validate({"x": ("TESTE", ROWS)})
        for title, rows in (("TITULO GRANDE", ROWS), ("", ROWS), ("TESTE", ROWS[:3]), ("TESTE", ROWS + [("outro", "A", "P")]),
                            ("TESTE", ROWS + [(C.SUPER, "N" * 28, "P")]), ("TESTE", ROWS + [(C.SUPER, "Não", "P")]),
                            ("TESTE", ROWS * 8)):
            with self.assertRaises(ValueError):
                C.validate({"x": (title, rows)})


class Plugin(unittest.TestCase):
    def test_committed_header_is_current(self):
        self.assertEqual(C.HEADER.read_text(encoding="utf-8"), C.emit_header())

    def test_every_fighter_is_wired_and_counted_in_order(self):
        src = PLUGIN.read_text(encoding="utf-8")
        table = re.search(r"cl_counter\[CL_COUNT\] = \{([^}]*)\}", src).group(1)
        self.assertEqual(re.findall(r'"cl\.(\w+)"', table), list(C.FIGHTERS))
        for key in C.FIGHTERS:
            self.assertIn(f"return CL_{key.upper()};", src)

    def sites(self):
        src = PLUGIN.read_text(encoding="utf-8")
        return {n: int(v, 16) for n, v in re.findall(r"#define CL_(SITE_\w+|WORD_\w+)\s+(0x[0-9A-F]{8})u", src)}

    def test_sites_are_in_game_toml(self):
        toml = (TOOLS.parent / "game.toml").read_text(encoding="utf-8")
        listed = re.search(r"^mod_instruction_sites = \[(.*)\]", toml, re.M).group(1)
        for name, value in self.sites().items():
            if name.startswith("SITE_"):
                self.assertIn(f'"0x{value:08X}"', listed)

    @unittest.skipUnless(C.EXE.is_file(), "executavel ausente")
    def test_sites_and_icons_match_the_executable(self):
        exe, s = C.EXE.read_bytes(), self.sites()
        for site, word in (("LIST", "LIST"), ("TITLE_W", "TITLE"), ("TITLE", "TITLE")):
            self.assertEqual(C.exe_at(exe, s[f"SITE_{site}"], "I")[0], s[f"WORD_{word}"])
        C.check_exe(exe)


if __name__ == "__main__":
    unittest.main()
