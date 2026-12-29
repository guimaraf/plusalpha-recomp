"""Compila e roda tools/tests/test_kairi_ball_shock.c (kairi_ball_shock.h contra uma memoria falsa) com o gcc do PATH; pula sem
compilador. Confere tambem que os ganchos sao os mesmos do choque do Sagat, que ja estao em game.toml."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
XC = PROJECT / "extra_mods" / "extra_characters"


class BallShock(unittest.TestCase):
    @unittest.skipUnless(shutil.which("gcc"), "sem gcc")
    def test_header_logic_against_a_fake_memory(self):
        base = PROJECT.parent / ".tmp" / "claude"
        with tempfile.TemporaryDirectory(dir=str(base) if base.is_dir() else None) as tmp:
            exe = Path(tmp) / "t.exe"
            subprocess.run(["gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", str(HERE / "test_kairi_ball_shock.c"), "-o", str(exe)],
                           check=True)
            out = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual((out.returncode, out.stdout.strip()), (0, "OK"), out.stdout)

    def test_the_sites_are_the_ones_of_sagat(self):
        def number(text, name):
            return int(re.search(rf"#define {name}\s+(0x[0-9A-Fa-f]+)u", text).group(1), 16)
        kairi = (XC / "kairi" / "kairi_moves.c").read_text(encoding="utf-8")
        sagat = (XC / "sagat" / "sagat_ball_shock.h").read_text(encoding="utf-8")
        for mine, his in (("KM_SITE_CLASH", "SBS_SITE_ENTER"), ("KM_WORD_CLASH", "SBS_WORD_ENTER"),
                          ("KM_SITE_CLASH_END", "SBS_SITE_LEAVE"), ("KM_WORD_CLASH_END", "SBS_WORD_LEAVE")):
            self.assertEqual(number(kairi, mine), number(sagat, his), mine)
        self.assertIn("kairi_moves_register(id);", (XC / "kairi" / "kairi_model.c").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
