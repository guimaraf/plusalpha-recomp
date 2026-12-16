"""Testes de tools/model_view2/ex2_to_alpha.py: conversao de um lutador do EX2 para o PAC do alpha (Sagat no Ryu).

As partes puras usam dados sinteticos. A conversao real precisa dos dois discos (disc-a e disc-ex2) e e pulada sem
eles."""
import struct
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOOLS / "model_view2"), str(TOOLS)]

import ex2_to_alpha as T  # noqa: E402
import formats as F  # noqa: E402


def tri(verts, uvs=((0, 0), (1, 0), (0, 1)), norms=None, code=0x34, pal=1):
    norms = norms or [[0, 0, 4096]] * 3
    return (code, [tuple(u) for u in uvs], pal, [list(v) for v in verts], [list(n) for n in norms])


class Geometry(unittest.TestCase):
    def test_inverse_undoes_matrix(self):
        m = T.mul(T.bone_matrix(300, 1200, -700, [10, 20, 30]), T.bone_matrix(50, 0, 900, [1, 2, 3]))
        v = T.apply(T.mul(T.inverse(m), m), (7, -8, 9))
        for a, b in zip(v, (7, -8, 9)):
            self.assertAlmostEqual(a, b, places=9)

    def test_face_normal_follows_alpha_winding(self):
        verts = [(0, 0, 0), (10, 0, 0), (0, 10, 0)]
        n = T.face_normal(verts)
        self.assertLess(sum(a * b for a, b in zip(T.cross(*verts), n)), 0)


class MergePairs(unittest.TestCase):
    # A = (p, q, r) e B = (r, q, s): o quadrilatero (p, q, r, s) a GPU desenha como (p, q, r) e (q, s, r)
    P, Q, R, S = (0, 0, 0), (10, 0, 0), (0, 10, 0), (10, 10, 0)

    def test_pair_becomes_quad_with_same_triangles(self):
        a = tri([self.P, self.Q, self.R], uvs=[(0, 0), (8, 0), (0, 8)])
        b = tri([self.R, self.Q, self.S], uvs=[(0, 8), (8, 0), (8, 8)])
        (quad,) = T.merge_pairs([a, b])
        self.assertEqual(quad[0], 0x3C)
        v = quad[3]
        self.assertEqual([v[0], v[1], v[2]], a[3])                  # (p, q, r)
        self.assertEqual(sorted(map(tuple, [v[1], v[3], v[2]])), sorted(map(tuple, b[3])))
        self.assertEqual(quad[1], [(0, 0), (8, 0), (0, 8), (8, 8)])

    def test_uv_seam_is_kept_apart(self):
        a = tri([self.P, self.Q, self.R], uvs=[(0, 0), (8, 0), (0, 8)])
        b = tri([self.R, self.Q, self.S], uvs=[(0, 9), (8, 0), (8, 8)])
        self.assertEqual(len(T.merge_pairs([a, b])), 2)

    def test_other_palette_is_kept_apart(self):
        a = tri([self.P, self.Q, self.R])
        b = tri([self.R, self.Q, self.S], pal=2)
        self.assertEqual(len(T.merge_pairs([a, b])), 2)

    def test_same_direction_edge_is_not_merged(self):
        a = tri([self.P, self.Q, self.R])
        b = tri([self.Q, self.R, self.S])                            # aresta q -> r no mesmo sentido: face virada
        self.assertEqual(len(T.merge_pairs([a, b])), 2)

    def test_moving_skin_is_not_merged(self):
        a = tri([self.P, self.Q, self.R], uvs=[(0, 0), (8, 0), (0, 8)])
        b = tri([self.R, self.Q, self.S], uvs=[(0, 8), (8, 0), (8, 8)])
        self.assertEqual(len(T.merge_pairs([a, b], [False, True])), 2)   # metades se dobram com a junta
        self.assertEqual(len(T.merge_pairs([a, b], [False, False])), 1)

    def test_flat_pair_keeps_flat_code(self):
        a = tri([self.P, self.Q, self.R], uvs=[(0, 0), (8, 0), (0, 8)], code=0x24)
        b = tri([self.R, self.Q, self.S], uvs=[(0, 8), (8, 0), (8, 8)], code=0x24)
        self.assertEqual(T.merge_pairs([a, b])[0][0], 0x2C)


class EncodeParts(unittest.TestCase):
    def test_groups_follow_the_builder_order(self):
        quad = (0x3C, [(0, 0)] * 4, 0, [[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0]], [[0, 0, 4096]] * 4)
        flat = (0x24, [(0, 0)] * 3, 0, [[0, 0, 0], [1, 0, 0], [0, 1, 0]], [[0, 0, 4096]] * 3)
        smooth = tri([(0, 0, 0), (1, 0, 0), (0, 1, 0)])
        data, packets = T.encode_parts([[quad, flat, smooth, quad]] + [[] for _ in range(19)])
        part = F.decode_part(data, F.u32(data, 0), len(data) // 4)[0]
        self.assertEqual([p[0] for p in part], [0x24, 0x34, 0x3C, 0x3C])
        self.assertEqual(packets, 4 * 20 + 64 + 80 + 2 * 104)


A_DISC, E_DISC = T.DISC_A, T.DISC_E


@unittest.skipUnless(A_DISC.is_file() and E_DISC.is_file(), "precisa de disc-a e disc-ex2")
class RealSagat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.exe_a, cls.exe_e = T.read_disc(A_DISC, T.EXE_A), T.read_disc(E_DISC, T.EXE_E)
        cls.ryu = T.read_disc(A_DISC, "PL/P0C.PAC")
        cls.sag = T.read_disc(E_DISC, "PL/P16X.PAC")
        cls.kao = T.read_disc(E_DISC, "PLTEX/KAO_16.DP")
        cls.built = [T.build(cls.ryu, cls.exe_a, 0x0C, cls.sag, cls.kao, cls.exe_e, 0x16, c) for c in range(3)]

    def test_fits_the_fighter_window(self):
        offs = F.sections(self.ryu)
        for pac, info in self.built:
            table = struct.unpack_from("<11I", pac)
            self.assertLessEqual(len(pac), T.PAC_MAX)
            self.assertLessEqual(info["residente"], T.RESIDENT_MAX)
            self.assertLessEqual(table[3] + offs[6] - offs[3], T.RESIDENT_MAX)    # area de desenho
            self.assertLessEqual(info["pacotes"], T.PACKET_ROOM)

    def test_slot_sections_are_kept(self):
        offs = F.sections(self.ryu)
        pac, _ = self.built[0]
        table = struct.unpack_from("<11I", pac)
        for s in (0, 2, 4, 5, 6, 7, 8):
            self.assertEqual(pac[table[s]:table[s] + offs[s + 1] - offs[s]], self.ryu[offs[s]:offs[s + 1]], s)
        self.assertEqual(table[0], offs[0])                       # animacoes no mesmo lugar do slot
        self.assertEqual(table[9], table[3])
        self.assertEqual(table[10], table[3])

    def test_mesh_reads_in_alpha_decoder(self):
        pac, info = self.built[0]
        self.assertEqual(T.check_mesh(pac), 20)
        self.assertGreater(info["poligonos"], 500)

    def test_skeleton_is_sagats(self):
        pac, info = self.built[0]
        raw = T.skeleton_raw(self.exe_e, 0x16, 19)
        self.assertEqual(pac[info["esqueleto"]:info["esqueleto"] + len(raw)], raw)

    def test_costumes_differ_only_in_palettes(self):
        a, b = self.built[0][0], self.built[1][0]
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        t3 = struct.unpack_from("<11I", a)[3]
        self.assertTrue(diff)
        self.assertTrue(all(t3 + 20 <= i < t3 + 20 + 512 for i in diff))


if __name__ == "__main__":
    unittest.main()
