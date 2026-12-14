#!/usr/bin/env python3
"""Testes de mode_bot.py: codigos secretos e licoes do Expert conferidos contra o disco, sem jogo."""
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bloco_b_collector as BC  # noqa: E402
import mode_bot as MB  # noqa: E402
import overlay_sweep as SW  # noqa: E402

try:
    ISO = BC.build_iso()
except Exception:  # noqa: BLE001
    ISO = None

BITS = {0x1000: "up", 0x2000: "right", 0x4000: "down", 0x8000: "left", 0x0100: "select"}
QUES_BASE, LESSON_TABLE = 0x800D6400, 0x800E5180
ROW_OF_CHAR, TYPES_WITHOUT_LESSON = 0x801B8254, {15, 23}


@unittest.skipUnless(ISO, "disco ausente")
class DiscTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        exe = ISO.read_file("SLUS_005.48")
        cls.base, cls.exe = struct.unpack_from("<I", exe, 0x18)[0], exe[0x800:]
        cls.ques = ISO.read_file("OVL3/QUES.PAC")

    def code_at(self, addr):
        """(posicao do cursor no Mode Select, botoes) como em 0x8018819C: abre sempre com Select."""
        o = addr - self.base
        cursor, out = struct.unpack_from("<H", self.exe, o)[0], ["select"]
        while (b := struct.unpack_from("<H", self.exe, o + 2 * len(out))[0]):
            out.append(BITS[b])
        return cursor, tuple(out)

    def test_secret_codes_match_exe_tables(self):
        self.assertEqual(self.code_at(0x801B68D8), (7, MB.CODE_PLUS))
        self.assertEqual(self.code_at(0x801B68EC), (7, MB.CODE_ALL_ROWS))

    def lesson_type(self, cid, number):
        row = self.exe[ROW_OF_CHAR - self.base + cid]
        return self.ques[LESSON_TABLE - QUES_BASE + row * 256 + (number - 1) * 16]

    def test_lessons_cover_every_type_on_disc(self):
        on_disc = {self.lesson_type(c, n) for c in range(0x1A) for n in range(1, 17)}
        self.assertEqual(on_disc, set(range(24)) - TYPES_WITHOUT_LESSON)
        self.assertEqual({self.lesson_type(c, n) for c, ns in MB.LESSONS for n in ns}, on_disc)


class PlanTest(unittest.TestCase):
    def test_lessons_use_selectable_characters(self):
        for cid, numbers in MB.LESSONS:
            self.assertIn(cid, SW.CELLS)
            self.assertTrue(all(1 <= n <= 16 for n in numbers))


if __name__ == "__main__":
    unittest.main()
