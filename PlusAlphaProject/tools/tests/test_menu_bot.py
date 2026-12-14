#!/usr/bin/env python3
"""Testes da parte pura de menu_bot.py (sem jogo)."""
import sys
import unittest
from functools import reduce
from operator import xor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import auto_session as AS  # noqa: E402
import menu_bot as MB  # noqa: E402


class CardTest(unittest.TestCase):
    def test_directory_frames_have_valid_checksum(self):
        for used in (0, 3, 15):
            c = MB.formatted_card(used)
            self.assertEqual(len(c), MB.CARD_SIZE)
            self.assertEqual(c[:2], b"MC")
            self.assertEqual(c[MB.FRAME - 1], 0x0E)
            states = []
            for i in range(1, 16):
                f = c[i * MB.FRAME:(i + 1) * MB.FRAME]
                self.assertEqual(reduce(xor, f), 0)
                states.append(f[0])
            self.assertEqual(states, [0x51] * used + [0xA0] * (15 - used))
        with self.assertRaises(ValueError):
            MB.formatted_card(16)

    def test_scenarios(self):
        saved = b"S" * MB.CARD_SIZE
        for name in MB.SCENARIOS:
            cards = MB.scenario_cards(name, saved)
            self.assertEqual(len(cards), 2)
            for c in cards:
                self.assertIn(len(c), (0, MB.CARD_SIZE))
        self.assertEqual(MB.scenario_cards("slot2", saved)[1], saved)

    def test_walks_answer_no_before_yes_and_use_valid_buttons(self):
        names = [n for n, _ in MB.walks()]
        self.assertEqual(len(names), 8)                 # 2 linhas x 2 slots x Nao e Sim
        self.assertEqual([n.endswith("sim") for n in names], [False] * 4 + [True] * 4)
        for _, steps in MB.walks():
            for b, w in steps:
                AS.buttons_word([b])
                self.assertGreater(w, 0)


if __name__ == "__main__":
    unittest.main()
