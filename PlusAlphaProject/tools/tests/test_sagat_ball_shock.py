"""Compila e roda tools/tests/test_sagat_ball_shock.c (sagat_ball_shock.h contra uma memoria falsa) com o gcc do PATH; pula sem
compilador. Confere tambem que os sitios e palavras do gancho sao os registrados no plugin e em game.toml."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]


class BallShock(unittest.TestCase):
    @unittest.skipUnless(shutil.which("gcc"), "sem gcc")
    def test_header_logic_against_a_fake_memory(self):
        with tempfile.TemporaryDirectory(dir=str(PROJECT.parent / ".tmp" / "claude")) if (PROJECT.parent / ".tmp" / "claude").is_dir() \
                else tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "t.exe"
            subprocess.run(["gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", str(HERE / "test_sagat_ball_shock.c"), "-o", str(exe)],
                           check=True)
            out = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual((out.returncode, out.stdout.strip()), (0, "OK"), out.stdout)

    def test_sites_words_and_registration(self):
        h = (PROJECT / "extra_mods" / "extra_characters" / "sagat" / "sagat_ball_shock.h").read_text(encoding="utf-8")
        site_enter = int(re.search(r"SBS_SITE_ENTER (0x[0-9A-Fa-f]+)u", h).group(1), 16)
        word_enter = int(re.search(r"SBS_WORD_ENTER (0x[0-9A-Fa-f]+)u", h).group(1), 16)
        site_leave = int(re.search(r"SBS_SITE_LEAVE (0x[0-9A-Fa-f]+)u", h).group(1), 16)
        word_leave = int(re.search(r"SBS_WORD_LEAVE (0x[0-9A-Fa-f]+)u", h).group(1), 16)
        self.assertEqual((site_enter, site_leave), (0x80122900, 0x80122908))
        self.assertEqual(word_enter, 0x0C000000 | (0x80122404 >> 2 & 0x03FFFFFF))        # jal 0x80122404
        self.assertEqual(word_leave, 0x3C000000 | (4 << 16) | 0x1F80)                    # lui a0,0x1F80
        toml = (PROJECT / "game.toml").read_text(encoding="utf-8")
        sites = re.search(r"mod_instruction_sites = \[(.*?)\]", toml).group(1)
        for s in ("0x80122900", "0x80122908"):
            self.assertEqual(sites.count(f'"{s}"'), 1, s)
        c = (PROJECT / "extra_mods" / "extra_characters" / "sagat" / "sagat_moves.c").read_text(encoding="utf-8")
        self.assertIn("psx_mod_register_instruction_plugin(id, SBS_SITE_ENTER, SBS_WORD_ENTER, sagat_shock_enter)", c)
        self.assertIn("psx_mod_register_instruction_plugin(id, SBS_SITE_LEAVE, SBS_WORD_LEAVE, sagat_shock_leave)", c)

    def test_words_match_the_alpha_executable(self):
        try:
            import sagat_throw_recipe as TR
        except ImportError:
            import sys
            sys.path[:0] = [str(HERE.parent), str(HERE.parent / "model_view2")]
            import sagat_throw_recipe as TR
        try:
            exe_a = TR.load_files()["exe_a"]
        except SystemExit:
            self.skipTest("sem os discos")
        def word(addr):
            o = addr - 0x80101000 + 0x800
            return int.from_bytes(exe_a[o:o + 4], "little")
        self.assertEqual(word(0x80122900), 0x0C048901)
        self.assertEqual(word(0x80122904), 0)                       # atraso do jal
        self.assertEqual(word(0x80122908), 0x3C041F80)


if __name__ == "__main__":
    unittest.main()
