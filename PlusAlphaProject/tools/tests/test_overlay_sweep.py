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

    def test_command_steps_by_kind(self):
        P = ["LP", "MP", "HP"]
        st, _ = SW.command_steps({"tipo": "carga", "passos": [4, 6], "botoes": P, "quadros": [50]}, ["LP"])
        self.assertEqual(st[0], (4, [], 64))
        self.assertEqual(st[-2], (6, ["LP"], 4))
        st, _ = SW.command_steps({"tipo": "motion3", "passos": [6, 2, 3], "botoes": P}, None)
        self.assertIn((3, P, 4), st)
        st, _ = SW.command_steps({"tipo": "toque_duplo", "passos": [4, 5, 4], "botoes": []}, None)
        self.assertEqual([d for d, _, _ in st], [4, 5, 4, 4, 5])
        st, _ = SW.command_steps({"tipo": "segurar", "passos": [], "botoes": P, "hold": 70}, None)
        self.assertEqual(st, [(5, P, 70), (5, [], 2)])

    def test_calm_pass_never_attacks_from_the_other_side(self):
        cmds = [{"tipo": "motion", "passos": [2, 3, 6], "botoes": ["LP", "MP", "HP"]},
                {"tipo": "segurar", "passos": [], "botoes": ["LP"], "quadros": [60, 80, 120]},
                {"tipo": "repetir", "passos": [], "botoes": ["LK"]}, {"tipo": "giro", "passos": [6, 2, 4], "botoes": ["LP"]},
                {"tipo": "sequencia", "passos": [(5, ["LP"]), (6, [])], "botoes": []}]
        pairs = SW.calm_pairs(cmds)
        self.assertGreater(len(pairs), 100)
        for where, (s1, w1), (s2, w2) in pairs:
            self.assertIn(where, ("luta", "barra"))
            self.assertTrue(all(not b for _, b, _ in s2))
            for d, b, n in s1 + s2:
                self.assertGreater(n, 0)
                self.assertTrue(0 <= SW.word(d, b, -1) <= 0xFFFF)
            self.assertGreaterEqual(min(w1, w2), 0)

    def test_repeated_table_runs_once(self):
        c = {"tipo": "motion", "passos": [2, 1, 4], "botoes": ["LP", "MP", "HP"]}
        self.assertEqual(len(SW.character_actions([c, dict(c)])), 3)
        self.assertEqual(len(SW.character_actions([c], short=True)), 1)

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
