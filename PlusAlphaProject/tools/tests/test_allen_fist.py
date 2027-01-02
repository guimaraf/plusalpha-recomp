"""Brilho no punho e dano fixo do nivel 3 do Allen (extra_mods/character_patches/allen_fist.h). Precisa de gcc."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2] / ".tmp" / "claude"


@unittest.skipUnless(shutil.which("gcc"), "sem gcc")
class AllenFist(unittest.TestCase):
    def test_light_and_damage(self):
        with tempfile.TemporaryDirectory(dir=str(ROOT) if ROOT.is_dir() else None) as tmp:
            exe = Path(tmp) / "t.exe"
            subprocess.run(["gcc", "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror", str(HERE / "test_allen_fist.c"), "-o", str(exe)], check=True)
            out = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual((out.returncode, out.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main()
