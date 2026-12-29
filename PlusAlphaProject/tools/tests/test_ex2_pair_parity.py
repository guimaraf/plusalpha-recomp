"""Paridade C x Python do conversor nos pares sem harness proprio: Hayate (EX2 1E) no slot da Hokuto (alpha 01), Blanka
(EX2 10) no slot do C. Jack (alpha 08) e Kairi (EX2 00) no proprio slot (alpha 00).

Compila ex2_fighter.c com test_ex2_pair_parity.c e compara, nas tres roupas, o PAC, a tabela de poses e os desvios de
animacao byte a byte com os do ex2_to_alpha.py; depois, o PAC com a textura propria de cada um. Pula sem gcc ou sem os discos."""
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
EX2 = PROJECT / "extra_mods" / "extra_characters" / "ex2"
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "model_view2")]

try:
    import ex2_formats as X
    import ex2_to_alpha as T
    HAVE_DISCS = T.DISC_A.is_file() and T.DISC_E.is_file()
except Exception:                                           # pragma: no cover
    HAVE_DISCS = False


def tmp():
    root = PROJECT.parent / ".tmp" / "claude"
    return tempfile.TemporaryDirectory(dir=str(root)) if root.is_dir() else tempfile.TemporaryDirectory()


@unittest.skipUnless(shutil.which("gcc") and HAVE_DISCS, "precisa de gcc e dos discos")
class PairParity(unittest.TestCase):
    def check(self, ex2_id, slot, painted=True):
        exe_a, exe_e = T.read_disc(T.DISC_A, T.EXE_A), T.read_disc(T.DISC_E, T.EXE_E)
        slot_pac = T.read_disc(T.DISC_A, f"PL/P{slot:02X}.PAC")
        ex2_pac = T.read_disc(T.DISC_E, X.pac_path(ex2_id))
        kao = T.read_disc(T.DISC_E, X.kao_name(exe_e, ex2_id).replace("\\", "/").lstrip("/").split(";")[0])
        overlay = T.read_disc(T.DISC_E, f"OVL/PL{ex2_id:02X}_1.OVL")
        common = T.read_disc(T.DISC_E, T.COMMON_BANK)
        with tmp() as d:
            d = Path(d)
            (d / "slot.pac").write_bytes(slot_pac)
            (d / "exe").write_bytes(exe_a)
            for c in range(3):
                pac, info = T.build(slot_pac, exe_a, slot, ex2_pac, kao, exe_e, ex2_id, c, texture=None, common=common,
                                    overlay=overlay)
                (d / f"{c}.pac").write_bytes(pac)
                tex, tinfo = T.build(slot_pac, exe_a, slot, ex2_pac, kao, exe_e, ex2_id, c, common=common, overlay=overlay)
                self.assertEqual(tinfo["textura"], "aplicada" if painted else None)
                (d / f"{c}.tex").write_bytes(tex)
                (d / f"{c}.poses").write_bytes(b"".join(info["poses"]))
                (d / f"{c}.redir").write_bytes(b"".join(struct.pack("<HH", a, b) for a, b in info["redirects"].items()))
            exe = d / "t.exe"
            subprocess.run(["gcc", "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror", f"-I{EX2}", str(EX2 / "ex2_fighter.c"), str(EX2 / "ex2_texture.c"),
                            str(HERE / "test_ex2_pair_parity.c"), "-o", str(exe), "-lm"], check=True)
            out = subprocess.run([str(exe), str(T.DISC_E), str(d / "slot.pac"), str(d / "exe"), str(d), f"{ex2_id:X}",
                                  f"{slot:X}"], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertEqual(out.stdout.count(" pac 0 poses 0 desvios 0 "), 3, out.stdout)
        for c in range(3 if painted else 0):
            self.assertIn(f"textura {c} aplicada 1 diferencas 0 adulterada_recusada 1", out.stdout)
        return out.stdout, info

    def test_hayate_on_the_hokuto_slot(self):
        out, info = self.check(0x1E, 0x01)
        self.assertTrue(info["arvore_propria"])
        self.assertIn("pacotes_extra 0x2000", out)
        self.assertEqual(sorted(info["golpes"]["registros_arremesso"]), [0, 1, 2, 3])
        # a guarda dos golpes (hayate_apply_moves) compara estes numeros com os do PAC montado pelo C
        import hayate_moves_recipe as R
        shown = dict((int(a, 16), int(b, 16)) for a, b in re.findall(r"^id (\w+)=(\w+)$", out, re.M))
        header = (EX2.parent / "hayate" / "hayate_moves_recipe.h").read_text(encoding="utf-8")
        table = header.split("hm_anims[", 1)[1].split("};", 1)[0]
        cited = [(int(e, 16), int(i, 16)) for e, i in re.findall(r"\{0x(\w+)u, 0x(\w+)u\}", table)]
        self.assertGreater(len(cited), 40)
        self.assertEqual([(i, shown.get(i)) for _, i in cited], [(i, e) for e, i in cited])
        self.assertEqual(R.served_sources(R.load_files()), {i: e for i, e in shown.items() if i in
                                                            R.served_sources(R.load_files())})

    def test_blanka_on_the_cjack_slot(self):
        out, info = self.check(0x10, 0x08)
        self.assertTrue(info["arvore_propria"])
        self.assertIn("pacotes_extra 0x400", out)
        self.assertEqual(sorted(info["golpes"]["registros_arremesso"]), list(range(0x14)))
        shown = dict((int(a, 16), int(b, 16)) for a, b in re.findall(r"^id (\w+)=(\w+)$", out, re.M))
        self.assertEqual(shown[0x33F], 0x35D)
        # a guarda dos golpes compara estes numeros com os do PAC montado pelo C
        header = EX2.parent / "blanka" / "blanka_moves_recipe.h"
        if header.is_file():
            table = header.read_text(encoding="utf-8").split("bm_anims[", 1)[1].split("};", 1)[0]
            cited = [(int(e, 16), int(i, 16)) for e, i in re.findall(r"\{0x(\w+)u, 0x(\w+)u\}", table)]
            self.assertTrue(cited)
            self.assertEqual([(i, shown.get(i)) for _, i in cited], [(i, e) for e, i in cited])

    def test_kairi_on_his_own_slot(self):
        out, info = self.check(0x00, 0x00, painted=False)
        self.assertFalse(info["arvore_propria"])
        self.assertEqual((info["redirects"], sorted(info["golpes"]["registros_arremesso"])), ({}, list(range(0x14))))
        shown = dict((int(a, 16), int(b, 16)) for a, b in re.findall(r"^id (\w+)=(\w+)$", out, re.M))
        self.assertEqual({i: shown.get(i) for i in range(0x301, 0x333)}, {i: i for i in range(0x301, 0x333)})
        table = (EX2.parent / "kairi" / "kairi_moves_recipe.h").read_text(encoding="utf-8").split("km_anims[", 1)[1].split("};", 1)[0]
        cited = [(int(e, 16), int(i, 16)) for e, i in re.findall(r"\{0x(\w+)u, 0x(\w+)u\}", table)]
        self.assertGreater(len(cited), 30)
        self.assertEqual([(i, shown.get(i)) for _, i in cited], [(i, e) for e, i in cited])


if __name__ == "__main__":
    unittest.main()
