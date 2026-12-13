#!/usr/bin/env python3
"""Testes da parte pura de overlay_sweep.py (sem jogo)."""
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import auto_session as AS  # noqa: E402
import bloco_b_collector as BC  # noqa: E402
import overlay_sweep as SW  # noqa: E402


class OverlaySweepTest(unittest.TestCase):
    def test_every_character_id_has_one_cell(self):
        self.assertEqual(sorted(set(SW.CELLS) | set(SW.EXTRAS)), list(range(0x1A)))
        self.assertEqual(len(set(SW.CELLS.values())), len(SW.CELLS))
        self.assertTrue(set(SW.EXTRAS.values()) <= set(SW.CELLS.values()))

    def test_word_mirrors_only_horizontal(self):
        self.assertEqual(SW.word(6, [], 1), AS.buttons_word(["right"]))
        self.assertEqual(SW.word(6, [], -1), AS.buttons_word(["left"]))
        self.assertEqual(SW.word(2, ["LP"], -1), AS.buttons_word(["down", "square"]))
        self.assertEqual(SW.word(5, [], 1), AS.IDLE_WORD)

    def test_motion_presses_on_last_direction_and_releases(self):
        self.assertEqual(SW.motion((2, 3, 6), ["LP"], 3, 4),
                         [(2, [], 3), (3, [], 3), (6, [], 1), (6, ["LP"], 4), (5, [], 2)])

    def test_actions_are_valid_input_steps(self):
        rng = random.Random(3)
        acts = SW.structured(False) + SW.structured(True) + [SW.random_action(rng) for _ in range(200)]
        for steps, wait in acts:
            self.assertGreater(len(steps), 0)
            self.assertGreaterEqual(wait, 0)
            for d, buttons, frames in steps:
                self.assertGreater(frames, 0)
                self.assertTrue(0 <= SW.word(d, buttons, 1) <= 0xFFFF)

    def test_parse_chars(self):
        self.assertEqual(len(SW.parse_chars("all")), 26)
        self.assertEqual(SW.parse_chars("0C,11"), [0x0C, 0x11])
        with self.assertRaises(ValueError):
            SW.parse_chars("2F")

    def test_does_not_write_guest_memory(self):
        src = Path(SW.__file__).read_text(encoding="utf-8")
        self.assertNotIn("write_ram", src)
        self.assertEqual(SW.BC.CARD_SRC, BC.CARD_SRC)


if __name__ == "__main__":
    unittest.main()
