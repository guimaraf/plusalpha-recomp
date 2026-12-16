"""Testes de tools/model_view2/alpha_map.py: comparacao de animacoes EX2 x alpha e heranca das acoes gravadas."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOOLS / "model_view2"), str(TOOLS)]

import alpha_map as A  # noqa: E402


def anim(aid, rots, same=None):
    if same is not None:
        return {"id": aid, "same": same}
    return {"id": aid, "same": None, "frames": [{"rot": list(r)} for r in rots]}


POSE_A = [0] * 57
POSE_B = [100] * 57
POSE_C = [2048] * 57


class Distance(unittest.TestCase):
    def test_identical_is_zero(self):
        self.assertEqual(A.distance([POSE_A, POSE_B], [POSE_A, POSE_B]), 0)

    def test_wraps_around_full_turn(self):
        self.assertEqual(A.distance([[4095] * 57], [[1] * 57]), 2)

    def test_resamples_to_longer(self):
        self.assertEqual(A.distance([POSE_A], [POSE_A, POSE_A, POSE_A]), 0)

    def test_empty_is_infinite(self):
        self.assertEqual(A.distance([], [POSE_A]), float("inf"))


class Classify(unittest.TestCase):
    def setUp(self):
        self.alpha = [anim(0x300, [POSE_A, POSE_B]), anim(0x301, [POSE_C]), anim(0x302, None, same=0x300)]

    def test_classes(self):
        ex2 = [anim(0x300, [POSE_A, POSE_B]),                 # igual
               anim(0x301, [[2048 + 30] * 57]),               # parecida
               anim(0x302, [[1024] * 57]),                    # exclusiva
               anim(0x303, [POSE_A, POSE_B, POSE_B]),         # mesmos angulos, outra duracao: nao e igual
               anim(0x304, None, same=0x300)]                 # repeticao segue a original
        t = A.classify(ex2, self.alpha)
        self.assertEqual((t[0x300]["classe"], t[0x300]["alpha"]), ("igual", 0x300))
        self.assertEqual((t[0x301]["classe"], t[0x301]["alpha"]), ("parecida", 0x301))
        self.assertEqual(t[0x302]["classe"], "exclusiva")
        self.assertNotEqual(t[0x303]["classe"], "igual")
        self.assertEqual((t[0x304]["classe"], t[0x304]["repete"]), ("igual", 0x300))


class CarryClips(unittest.TestCase):
    def test_remaps_and_drops(self):
        table = {0x310: {"alpha": 0x300, "classe": "igual"}, 0x311: {"alpha": 0x301, "classe": "exclusiva"}}
        clips = [{"nome": "ok", "anim": [0x10, 0x300, 0x300]},
                 {"nome": "fora", "anim": [0x300, 0x301]},
                 {"nome": "so comuns", "anim": [0x05, 0x120]}]
        kept, dropped = A.carry_clips(table, clips)
        self.assertEqual([c["nome"] for c in kept], ["ok", "so comuns"])
        self.assertEqual(kept[0]["anim"], [0x10, 0x310, 0x310])
        self.assertEqual(kept[0]["origem"], "alpha")
        self.assertEqual(dropped, ["fora"])

    def test_first_ex2_id_wins_for_duplicates(self):
        table = {0x312: {"alpha": 0x300, "classe": "igual"}, 0x310: {"alpha": 0x300, "classe": "igual"}}
        kept, _ = A.carry_clips(table, [{"nome": "x", "anim": [0x300]}])
        self.assertEqual(kept[0]["anim"], [0x310])


class Run(unittest.TestCase):
    def test_writes_per_fighter_and_summary(self):
        alpha = [anim(0x300, [POSE_A]), anim(0x301, [POSE_B])]
        ex2 = [anim(0x300, [POSE_A]), anim(0x301, [POSE_C])]
        common = [anim(0x000, [POSE_A])]
        disc = mock.Mock()
        disc.read.return_value = b""
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(A.X, "decode_anims", return_value=ex2), \
                mock.patch.object(A.F, "decode_anims", return_value=alpha), \
                mock.patch.object(A.F, "decode_common", return_value=common), \
                mock.patch.object(A.X, "decode_common", return_value=common), \
                mock.patch.object(A, "CLIPS_A", Path(tmp) / "nada"):
            s = A.run({0x0C: 0x0C}, disc, disc, out=Path(tmp))
            self.assertTrue((Path(tmp) / "PL0C.json").exists())
            self.assertTrue((Path(tmp) / "resumo.json").exists())
        self.assertEqual(s["lutadores"]["0C"]["igual"], 1)
        self.assertEqual(s["lutadores"]["0C"]["exclusiva"], 1)
        self.assertEqual(s["comuns"]["iguais_mesmo_id"], 1)


if __name__ == "__main__":
    unittest.main()
