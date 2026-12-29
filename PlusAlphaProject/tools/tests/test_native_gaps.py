"""Testes de tools/native_gaps.py com um overlay sintetico."""
import struct
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1])]
import native_gaps as G  # noqa: E402

B = G.BASES[0]


def j(t, op=2):
    return op << 26 | (t >> 2 & 0x3FFFFFF)


class Gaps(unittest.TestCase):
    def run_words(self, words, functions):
        return G.gaps({e: set(range(e, end, 4)) for e, end in functions.items()}, struct.pack(f"<{len(words)}I", *words), B)

    def test_a_jump_to_an_entry_or_inside_the_routine_is_native(self):
        words = [j(B + 0x10, 3), 0, 0x10000001, 0, 0, 0]                # jal da segunda rotina; desvio dentro da primeira
        self.assertEqual(self.run_words(words, {B: B + 0x10, B + 0x10: B + 0x18}), {"sem entrada": [], "sem codigo": []})

    def test_a_jump_to_the_middle_of_another_routine_is_a_gap(self):
        words = [j(B + 0x14), 0, 0x10000002, 0, 0, 0]                   # j e desvio para o meio da segunda rotina
        got = self.run_words(words, {B: B + 0x10, B + 0x10: B + 0x18})
        self.assertEqual(got["sem entrada"], [(B, B + 0x14, "j"), (B + 8, B + 0x14, "desvio")])

    def test_a_branch_shared_by_two_entries_needs_both_to_hold_the_target(self):
        words = [0x10000002, 0, 0, 0]
        self.assertEqual(self.run_words(words, {B: B + 0x10})["sem entrada"], [])
        got = G.gaps({B: {B, B + 4}, B + 8: {B, B + 8, B + 12}}, struct.pack("<4I", *words), B)
        self.assertEqual(got["sem entrada"], [(B, B + 12, "desvio")])

    def test_a_call_to_missing_code_is_reported(self):
        self.assertEqual(self.run_words([j(B + 8, 3), 0, 5, 0], {B: B + 8})["sem codigo"], [(B, B + 8, "jal")])

    def test_the_replaced_routines_are_listed_for_both_sides(self):
        lo = G.DEAD["KAIRI"][0][0]
        self.assertTrue(G.is_dead("KAIRI", 0, lo) and G.is_dead("KAIRI", 1, lo + G.SIDE_DELTA))
        self.assertFalse(G.is_dead("KAIRI", 0, lo - 4) or G.is_dead("SAGAT", 0, lo))

    def test_an_incomplete_build_never_passes(self):
        root = Path(__file__).resolve().parents[3] / ".tmp" / "claude"
        with tempfile.TemporaryDirectory(dir=str(root) if root.is_dir() else None) as d, mock.patch("builtins.print"):
            build = Path(d)
            (build / "static-overlays").mkdir()
            (build / "static-overlays" / "overlays_static.c").write_text("", encoding="utf-8")
            with mock.patch.object(G.CM, "parse_overlays_static", return_value=[]), \
                    mock.patch.object(G, "images", return_value=[("X", 0, bytes(16))]):
                self.assertEqual(G.main(["--build-dir", d]), 1)             # sem as imagens dos mods
                (build / "aot-generated").mkdir()
                (build / "aot-generated" / "X_1.json").write_text("{}", encoding="utf-8")
                self.assertEqual(G.main(["--build-dir", d]), 1)             # nenhuma rotina com os bytes da imagem


if __name__ == "__main__":
    unittest.main()
