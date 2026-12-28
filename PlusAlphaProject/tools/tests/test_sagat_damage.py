"""Dano do Sagat pela regra do EX2 (sagat_damage.h): compila e roda test_sagat_damage.c, confere as tabelas do cabecalho com o
executavel do EX2 e a ligacao com o plugin. Pula o que depender de compilador ou de discos ausentes."""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
SAGAT = PROJECT / "extra_mods" / "extra_characters" / "sagat"
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "model_view2")]


class Damage(unittest.TestCase):
    @unittest.skipUnless(shutil.which("gcc"), "sem gcc")
    def test_the_recorded_ex2_combos_hit_by_hit(self):
        root = PROJECT.parent / ".tmp" / "claude"
        with tempfile.TemporaryDirectory(dir=str(root) if root.is_dir() else None) as tmp:
            exe = Path(tmp) / "t.exe"
            subprocess.run(["gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", str(HERE / "test_sagat_damage.c"), "-o", str(exe)], check=True)
            out = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual((out.returncode, out.stdout.strip()), (0, "OK"), out.stdout)

    def test_tables_are_the_ones_of_the_executables(self):
        try:
            import ex2_to_alpha as T
            exe_a, exe_e = T.read_disc(T.DISC_A, T.EXE_A), T.read_disc(T.DISC_E, T.EXE_E)
        except Exception:
            self.skipTest("sem os discos")
        h = (SAGAT / "sagat_damage.h").read_text(encoding="utf-8")

        def table(name):
            return [int(v) for v in re.findall(r"\d+", re.search(name + r"\[\d+\]\[\d+\] = (\{.*?\});", h).group(1))]

        def ex2(addr, n):
            return list(exe_e[addr - 0x80130000 + 0x800:][:n])

        def alpha(addr, n):
            return list(exe_a[addr - 0x80101000 + 0x800:][:n])

        self.assertEqual(table("sd_combo"), ex2(0x801D8D5C, 22))
        self.assertEqual(table("sd_air"), ex2(0x801D8D74, 22))
        self.assertEqual(table("sd_life"), ex2(0x801D8D8C, 16))
        self.assertEqual(alpha(0x801B5810, 8), ex2(0x801D8D14, 8))                       # opcao DAMAGE
        self.assertEqual(bytes(alpha(0x8015C5EC, 4)), (0x964214F2).to_bytes(4, "little"))  # palavra do gancho

    def test_hook_registration(self):
        c = (SAGAT / "sagat_moves.c").read_text(encoding="utf-8")
        self.assertIn("xc_site(id, SD_SITE_DAMAGE, SD_WORD_DAMAGE, sagat_damage)", c)
        self.assertRegex(c, r"SD_SITE_DAMAGE\s+0x8015C5ECu")
        toml = (PROJECT / "game.toml").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"mod_instruction_sites = \[(.*?)\]", toml).group(1).count('"0x8015C5EC"'), 1)


if __name__ == "__main__":
    unittest.main()
