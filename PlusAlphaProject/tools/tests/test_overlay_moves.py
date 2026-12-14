#!/usr/bin/env python3
"""Testes de overlay_moves.py: tabelas sinteticas com os valores vistos no disco, sem jogo."""
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import overlay_moves as OM  # noqa: E402

P, K = ["LP", "MP", "HP"], ["LK", "MK", "HK"]


def h(text):
    return [int(x, 16) for x in text.split()]


class DecodeTest(unittest.TestCase):
    def check(self, raw, tipo, passos, botoes, quadros=None):
        c = OM.decode(h(raw))
        self.assertEqual((c["tipo"], c["passos"], c["botoes"], c.get("quadros")), (tipo, passos, botoes, quadros))
        self.assertTrue(OM.describe(c))

    def test_known_formats(self):
        self.check("0000 0003 4000 6000 2000 0980", "motion", [2, 3, 6], P)
        self.check("0001 0003 2000 4000 6000 0640", "motion3", [6, 2, 3], K)
        self.check("0001 0000 0980 0000", "motion3", [], P)
        self.check("0003 0004 8000 2000 8000 2000 0980 0032", "carga", [4, 6, 4, 6], P, [50])
        self.check("000A 0002 8000 2000 0640 0028", "carga", [4, 6], K, [40])
        self.check("0005 0000 0640 0000", "repetir", [], K)
        self.check("0007 0002 8000 0000 8000", "toque_duplo", [4, 5, 4], [])
        self.check("0008 0003 8000 0000 2000 0980", "toque", [4, 5, 6], P)
        self.check("0009 0003 0980 003C 0050 0078", "segurar", [], P, [60, 80, 120])

    def test_spin_turns_come_from_the_count(self):
        turn = [6, 3, 2, 1, 4, 7, 8, 9]
        self.check("0004 0004 0000 0000 0000 0000 0980 0000", "giro", turn, P)
        self.check("0004 0008" + " 0000" * 8 + " 0980 0000", "giro", turn * 2, P)
        self.assertEqual(OM.describe(OM.decode(h("0004 0008" + " 0000" * 8 + " 0980"))), "720 + LP/MP/HP")

    def test_exact_sequence(self):
        c = OM.decode(h("0002 0004 0800 0800 2000 0400 0080 0000"))
        self.assertEqual(c["passos"], [(5, ["LP"]), (5, ["LP"]), (6, []), (5, ["LK"]), (5, ["HP"])])
        self.assertEqual(OM.describe(c), "LP LP 6 LK HP")

    def test_unknown_is_not_guessed(self):
        for raw in ("0008 0000 4C40 8004 4B00", "0000 0001 F000 0980 0000", "0063 0002 4000 2000 0980",
                    "0000 0003 4000 6000 2000 0000", "0000 0003 4000"):
            self.assertIsNone(OM.decode(h(raw)), raw)
        self.assertEqual(OM.describe(None), "nao decodificado")


class TablesTest(unittest.TestCase):
    def test_finds_table_loaded_in_a2_with_low_half_in_delay_slot(self):
        tab = OM.BASE + 0x40
        w = [0] * 24
        w[2] = 0x3C060000 | (tab + 0x8000 >> 16)        # lui $a2
        w[3] = OM.JAL_MOTION
        w[4] = 0x24C60000 | (tab & 0xFFFF)              # addiu $a2 no delay slot
        data = bytearray(struct.pack("<24I", *w))
        struct.pack_into("<6H", data, 0x40, *h("0000 0003 4000 C000 8000 0640"))
        self.assertEqual(OM.motion_tables(bytes(data)), [tab])
        self.assertEqual(OM.moves(bytes(data))[0]["comando"]["passos"], [2, 1, 4])

    def test_call_without_constant_table_is_ignored(self):
        self.assertEqual(OM.motion_tables(struct.pack("<8I", 0, 0, 0, OM.JAL_MOTION, 0, 0, 0, 0)), [])


if __name__ == "__main__":
    unittest.main()
