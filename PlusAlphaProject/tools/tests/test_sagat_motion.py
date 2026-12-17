"""Teste do bloco de movimentacao do overlay do Ryu que sagat_apply_motion (sagat_moves.c) troca: as 11 palavras originais
nos dois overlays do disco do alpha e os valores do codigo C. Pulado sem disc-a."""
import re
import struct
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
sys.path[:0] = [str(TOOLS / "model_view2"), str(TOOLS)]

import ex2_to_alpha as T  # noqa: E402

ORIG = [256, -168, 0x280000, -0x20000, 0, 0x270000, -0x20000, 256, 0x290000, -0x20000, -272]
NEW = [192, -152, 0x200000, -0x20000, 0, 0x1F0000, -0x20000, 256, 0x210000, -0x20000, -272]
SRC = TOOLS.parent / "extra_mods" / "extra_characters" / "sagat" / "sagat_moves.c"


class Motion(unittest.TestCase):
    @unittest.skipUnless(T.DISC_A.is_file(), "sem disc-a")
    def test_stock_words_in_both_overlays(self):
        for name, load in (("OVL/PL0C_1.OVL", 0x80043000), ("OVL2/PL0C_2.OVL", 0x8008CA00)):
            data = T.read_disc(T.DISC_A, name)
            off = 0x15F0   # 0x800445F0 - 0x80043000 = 0x8008DFF0 - 0x8008CA00
            self.assertEqual(list(struct.unpack_from("<11i", data, off)), ORIG, name)

    def test_only_five_words_change(self):
        self.assertEqual([k for k in range(11) if ORIG[k] != NEW[k]], [0, 1, 2, 5, 8])

    def test_c_source_matches(self):
        text = SRC.read_text(encoding="utf-8")
        for var, vals in (("sg_motion_old", ORIG), ("sg_motion_new", NEW)):
            m = re.search(var + r"\[SG_MOTION_WORDS\] = \{([^}]*)\}", text)
            self.assertIsNotNone(m, var)
            got = [int(x.strip(), 0) for x in m.group(1).split(",")]
            self.assertEqual(got, vals, var)
        self.assertIn("0x800445F0u", text)
        self.assertIn("0x8008DFF0u", text)


if __name__ == "__main__":
    unittest.main()
