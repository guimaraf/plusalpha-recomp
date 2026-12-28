"""Testes de tools/model_view2/ex2_to_alpha.py: conversao de um lutador do EX2 para o PAC do alpha (Sagat no Ryu).

As partes puras usam dados sinteticos. A conversao real precisa dos dois discos (disc-a e disc-ex2) e e pulada sem
eles."""
import struct
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOOLS / "model_view2"), str(TOOLS)]

import ex2_anims as A  # noqa: E402
import ex2_formats as X  # noqa: E402
import ex2_hits as H  # noqa: E402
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


class Poses(unittest.TestCase):
    def test_angles_round_trip(self):
        rot = [v for i in range(19) for v in ((2 * i * 37) % 4096, (4094 - 6 * i) % 4096, (4 * i * 51) % 4096)]
        self.assertEqual(F.decode_angles(A.encode_angles(rot), 0), rot)

    def test_first_frame_is_wider(self):
        f = {"root": [1, -2, 3], "pos": [300, -1, 0], "rot": [0] * 57}
        self.assertEqual(len(A.encode_pose(f, True, True)), 12 + 76)
        self.assertEqual(len(A.encode_pose(f, True, False)), 6 + 76)
        with self.assertRaises(A.AnimError):
            A.encode_pose(f, False, False)                     # 300 nao cabe na diferenca de 1 byte

    def test_pose_token_is_never_a_terminator(self):
        bank = A.Bank()
        for i in range(100):
            t = bank.pose(bytes([i]) * 79)
            self.assertFalse(t & 0x08000000)
            self.assertEqual(t & 0xFC000000, A.POSE_TOKEN)
        self.assertEqual(bank.pose(bytes([5]) * 79), A.POSE_TOKEN | 5)


def entry(header, a=(), b=(), c=()):
    """Entrada sintetica da secao 7: cabecalho de 13 bytes e tres listas de triplas terminadas por 0xFF."""
    out = bytearray(header)
    for lst in (a, b, c):
        for t in lst:
            out += bytes(t)
        out.append(0xFF)
    return bytes(out)


class HitUnits(unittest.TestCase):
    def rec(self, b0, b1):
        return bytes([b0, b1]) + bytes(range(2, 32))

    def test_reaction_translation(self):
        for b0 in (0x1C, 0x1D, 0x53, 0x58, 0x61):
            self.assertEqual(H.translate_record(self.rec(b0, 4))[0], H.HOOK_REACTION, hex(b0))
        for b0 in (0x00, 0x0E, 0x1B, 0x1E, 0x40, 0x52):
            self.assertEqual(H.translate_record(self.rec(b0, 4))[0], b0, hex(b0))

    def test_damage_level_translation(self):
        for b1 in range(0x20):
            self.assertEqual(H.translate_record(self.rec(0, b1))[1], b1)
        for b1 in range(0x20, 0x40):
            self.assertEqual(H.translate_record(self.rec(0, b1))[1], H.B1_MAP[b1])
            self.assertLess(H.B1_MAP[b1], 0x18)
        with self.assertRaises(H.HitError):
            H.translate_record(self.rec(0, 0x40))

    def test_throw_reaction_override(self):
        r = self.rec(0x56, 8)
        self.assertEqual(H.translate_record(r)[0], H.HOOK_REACTION)                     # sem troca: a regra geral
        self.assertEqual(H.translate_record(r, H.THROW_REACTIONS)[0], 0x45)             # arremesso: reacao do alpha
        self.assertEqual(H.translate_record(self.rec(0, 3), H.THROW_REACTIONS)[0], 0)   # as outras ficam
        self.assertEqual(H.translate_record(r, H.THROW_REACTIONS)[1:], r[1:])
        self.assertEqual(H.THROW_RECORDS, (0, 1, 2, 0x11))

    def test_launch_speed_rule_11(self):
        """Regra 11: hi == 1 sem o bit 0x800 vira hi = 0xA e liga o bit; o nibble baixo e o resto ficam."""
        for lo, flags in ((9, 0x6015), (9, 0x6005), (0, 0x0001)):
            r = bytearray(self.rec(0, 4))
            r[3] = 0x10 | lo
            r[0xC:0xE] = struct.pack("<H", flags)
            t = H.translate_record(bytes(r))
            self.assertEqual(t[3], 0xA0 | lo)
            self.assertEqual(struct.unpack_from("<H", t, 0xC)[0], flags | 0x800)
            self.assertEqual(t[4:0xC] + t[0xE:], bytes(r)[4:0xC] + bytes(r)[0xE:])
        r = bytearray(self.rec(0, 4))                            # ja com o bit 0x800, ou hi diferente de 1: nada muda
        r[3] = 0x19
        r[0xC:0xE] = struct.pack("<H", 0x6815)
        self.assertEqual(H.translate_record(bytes(r)), bytes(r))
        for hi in (0, 2, 0xA, 0xF):
            r[3] = hi << 4 | 9
            r[0xC:0xE] = struct.pack("<H", 0x6015)
            self.assertEqual(H.translate_record(bytes(r)), bytes(r), hi)

    def test_other_record_bytes_are_kept(self):
        r = self.rec(0x1C, 0x24)
        t = H.translate_record(r)
        self.assertEqual(t[2:], r[2:])

    def test_filler_is_the_most_repeated_record(self):
        fill = bytes([0xFF]) + bytes(31)
        sec6 = bytearray(H.SEC6_SIZE)
        for i in range(H.N_SLOTS):
            sec6[H.REC_OFF + 32 * i:H.REC_OFF + 32 * i + 32] = fill if i not in (3, 7) else bytes([i]) * 32
        self.assertEqual(H.filler_record(bytes(sec6)), fill)

    def test_free_slots_skip_used_and_non_filler(self):
        fill = bytes(8)
        table = bytearray(8 * H.N_SLOTS)
        table[8 * 2:8 * 3] = bytes([1]) * 8                       # ocupado
        free = H.free_slots(bytes(table), 8, {5}, fill)
        self.assertNotIn(2, free)
        self.assertNotIn(5, free)                                 # referenciado
        self.assertEqual(free[:4], [0, 1, 3, 4])

    def test_allocation_is_ascending_and_checks_room(self):
        self.assertEqual(H.allocate({0x30, 0x10, 0x20}, [4, 6, 9, 10], "x"), {0x10: 4, 0x20: 6, 0x30: 9})
        with self.assertRaises(H.HitError):
            H.allocate({1, 2, 3}, [7, 8], "x")

    def test_entry_length_and_used_indices(self):
        e = entry([5, 0xFF, 0xFF, 9, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 4, 0xFF, 0xFF],
                  a=[(2, 4, 3), (7, 1, 0x41)], b=[], c=[(0, 8, 8)])
        self.assertEqual(H.entry_length(e + b"\x00\x00", 0), len(e))
        self.assertEqual(H.used_indices(e), ({5}, {9}, {4}))

    def test_header_rewrite_keeps_lists_and_none(self):
        e = entry([5, 6, 0xFF, 9, 0xFF, 11, 0xFF, 0xFF, 0xFF, 4, 0xFF, 0xFF, 0xFF],
                  a=[(2, 4, 3), (7, 1, 0x41)], b=[(0, 20, 1)], c=[(0, 8, 8)])
        new = H.rewrite_header(e, {5: 50, 6: 60}, {9: 90, 11: 110}, {4: 40})
        self.assertEqual(new[:13], bytes([50, 60, 0xFF, 90, 0xFF, 110, 0xFF, 0xFF, 0xFF, 40, 0xFF, 0xFF, 0xFF]))
        self.assertEqual(new[13:], e[13:])

    def test_b1_map_rows_are_alpha_rows(self):
        self.assertEqual(sorted(H.B1_MAP), list(range(0x20, 0x40)))
        self.assertTrue(all(0 <= v < 0x18 for v in H.B1_MAP.values()))


A_DISC, E_DISC = T.DISC_A, T.DISC_E


@unittest.skipUnless(A_DISC.is_file() and E_DISC.is_file(), "precisa de disc-a e disc-ex2")
class RealSagat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.exe_a, cls.exe_e = T.read_disc(A_DISC, T.EXE_A), T.read_disc(E_DISC, T.EXE_E)
        cls.ryu = T.read_disc(A_DISC, "PL/P0C.PAC")
        cls.sag = T.read_disc(E_DISC, "PL/P16X.PAC")
        cls.kao = T.read_disc(E_DISC, "PLTEX/KAO_16.DP")
        cls.built = [T.build(cls.ryu, cls.exe_a, 0x0C, cls.sag, cls.kao, cls.exe_e, 0x16, c, texture=None) for c in range(3)]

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
        for s in (2, 5, 8):
            self.assertEqual(pac[table[s]:table[s] + offs[s + 1] - offs[s]], self.ryu[offs[s]:offs[s + 1]], s)
        # section 4: only the ball sprite (first 32 rows, palette 0) differs from the slot's
        a, b = pac[table[4]:table[4] + offs[5] - offs[4]], self.ryu[offs[4]:offs[5]]
        self.assertEqual(len(a), len(b))
        self.assertEqual(a[:20], b[:20])
        self.assertEqual(a[20:52], self.kao[0xA600:0xA620])
        self.assertEqual(a[52:544], b[52:544])
        img = 8 + 12 + 512 + 12
        for r in range(32):
            for f in range(8):
                self.assertEqual(a[img + 128 * r + 16 * f:img + 128 * r + 16 * f + 16], self.kao[(128 + r) * 128:(128 + r) * 128 + 16])
        self.assertEqual(a[img + 128 * 32:], b[img + 128 * 32:])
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

    def _anims(self):
        pac, info = self.built[0]
        table = struct.unpack_from("<11I", pac)
        return {a["id"]: a for a in A.decode_tokens(pac[table[0]:table[1]], info["poses"])}, info

    def test_sagat_animations_are_lossless(self):
        anims, info = self._anims()
        sag = {a["id"]: a for a in X.decode_anims(self.sag)}
        for ex2_id, served in info["animacoes"]["servido"].items():
            a, s = anims[int(served, 16)], sag[int(ex2_id, 16)]
            cut = info["animacoes"]["divididos"].get(ex2_id)            # dividida: as duas partes, uma depois da outra
            frames = a["frames"] + anims[int(cut, 16)]["frames"] if cut else a["frames"]
            self.assertEqual(len(frames), len(s["frames"]), served)
            for k, ((dur, hands, data), f) in enumerate(zip(frames, s["frames"])):
                if cut and k == len(a["frames"]):
                    continue                                              # o primeiro da parte 2 e absoluto (test_victory_split)
                self.assertEqual(data, A.encode_pose(f, k == 0, s["move"]))
                self.assertEqual(hands, f["h"][0] << 4 | f["h"][1])
                move = 6 if s["move"] else 0
                skip = (move + 6) if k == 0 else (move // 2 + 3)
                self.assertEqual(F.decode_angles(data, skip), f["rot"])

    def test_ryu_actions_get_sagats_animation(self):
        anims, info = self._anims()
        sag = {a["id"]: a for a in X.decode_anims(self.sag)}
        for want, src in A.MAPPINGS[(0x16, 0x0C)].items():
            served = want if want >= 0x300 else info["redirects"][want]
            if served < 0x300:
                continue                                      # outra animacao comum
            n = len(sag[src]["frames"]) if sag[src]["same"] is None else len(sag[sag[src]["same"]]["frames"])
            if src == 0x307:
                n = A.SPLITS[(0x16, 0x0C)][0x307]                  # so a parte 1 (a 2 tem o id novo)
            self.assertEqual(len(anims[served]["frames"]), n, hex(want))

    def test_two_slot_ids_for_one_ex2_animation_share_one_record(self):
        pac, info = self.built[0]
        sec0 = pac[struct.unpack_from("<11I", pac)[0]:struct.unpack_from("<11I", pac)[1]]
        entry = lambda i: F.u32(sec0, 4 * (i - 0x300))
        self.assertEqual(info["animacoes"]["apelidos"], {"0x328": "0x327"})
        self.assertEqual(info["animacoes"]["servido"]["0x307"], "0x327")           # o primeiro e o dono do registro
        self.assertEqual(entry(0x328), entry(0x327))                                # apelido: o mesmo registro
        self.assertEqual(entry(0x32A), entry(0x328))                                # repetida do slot segue o apelido
        anims, _ = self._anims()
        self.assertEqual(anims[0x328]["frames"], anims[0x327]["frames"])
        self.assertEqual(anims[0x327]["end"], 0x08000002)                           # parte 1 da 0x307: salta para a parte 2
        self.assertEqual(anims[0x327]["target"], int(info["animacoes"]["divididos"]["0x307"], 16))
        hole = [i for i in range(info["animacoes"]["primeiro_extra"], 0x300 + info["animacoes"]["ids"])
                if entry(i) == entry(0x327) and i not in (0x327, 0x328, 0x32A)]
        self.assertEqual(len(hole), 1)                                              # id extra mantido: nao desloca os outros
        sources = H.sagat_sources(self.sag, A.MAPPINGS[(0x16, 0x0C)], {int(k, 16): int(v, 16) for k, v in
                                  info["animacoes"]["servido"].items()}, info["redirects"], info["animacoes"]["primeiro_extra"])
        self.assertEqual((sources[0x327], sources[0x328]), (0x307, 0x307))         # secao 7: apelido tambem recebe

    def test_victory_split_loops_only_the_final_part(self):
        pac, info = self.built[0]
        anims, _ = self._anims()
        sag = {a["id"]: a for a in X.decode_anims(self.sag)}
        s, k = sag[0x307], A.SPLITS[(0x16, 0x0C)][0x307]
        new = int(info["animacoes"]["divididos"]["0x307"], 16)
        p1, p2 = anims[0x327], anims[new]
        self.assertEqual((s["end"], k, len(s["frames"])), ("loop", 0x73, 167))
        self.assertEqual(p1["end"], 0x08000002)                                    # parte 1 termina em salto para o id novo
        self.assertEqual(p1["target"], new)
        self.assertEqual(p2["end"], 0x08000001)                                    # parte 2 mantem o laco original
        self.assertEqual((len(p1["frames"]), len(p2["frames"])), (k, 167 - k))
        self.assertEqual((p1["hdr"], p2["hdr"]), (k - 1, 167 - k - 1))             # cabecalho = ultimo indice de quadro
        self.assertGreater(new, max(int(v, 16) for v in info["animacoes"]["servido"].values()))
        self.assertEqual(new, 0x300 + info["animacoes"]["ids"] - 1 - len(A.EXTRA_ALIASES[(0x16, 0x0C)]))   # depois de TODOS os extras
        self.assertTrue(all(int(i, 16) > new for i in info["animacoes"]["extras"]))     # (so os ids dos apelidos novos vem depois)
        whole = A.decode_tokens(*A.build_bank(self.ryu, self.sag, A.MAPPINGS[(0x16, 0x0C)])[:2])
        whole = {a["id"]: a for a in whole}[0x327]
        self.assertEqual([f[:2] for f in p1["frames"] + p2["frames"]], [f[:2] for f in whole["frames"]])   # duracoes e maos
        self.assertEqual(p1["frames"], whole["frames"][:k])
        self.assertEqual(p2["frames"][1:], whole["frames"][k + 1:])                # a partir do 2o quadro, bytes iguais
        first = p2["frames"][0][2]                                                # quadro k absoluto: posicao em s16
        pos = [sum(s["frames"][j]["pos"][n] for j in range(k + 1)) for n in range(3)]
        self.assertEqual(first, A.encode_pose(dict(s["frames"][k], pos=pos), True, s["move"]))
        self.assertEqual(F.decode_angles(first, 6 + 6 if s["move"] else 6), s["frames"][k]["rot"])
        self.assertEqual(whole["frames"][k][2], A.encode_pose(s["frames"][k], False, s["move"]))
        _, n7 = self._hit_sections(pac)
        self.assertNotIn(new, H.entry_table(n7))                                   # sem entrada de golpe, como a 0x307

    def test_kept_ryu_animations_are_byte_identical(self):
        anims, info = self._anims()
        bank = F.sections(self.ryu)[0]
        mapped = set(A.MAPPINGS[(0x16, 0x0C)])
        for a in F.decode_anims(self.ryu):
            if a["id"] in mapped or a["same"] is not None:
                continue
            off = F.u32(self.ryu, bank + 4 * (a["id"] - 0x300))
            mine = anims[a["id"]]
            for k, (_d, _h, data) in enumerate(mine["frames"]):
                self.assertEqual(data, A.slot_pose_bytes(self.ryu, bank, off, k, a["move"]))

    def test_stage_is_resident_and_jumps_ask_ryu_ids(self):
        anims, info = self._anims()
        self.assertLess(info["animacoes"]["stage"] + A.STAGE_BYTES, info["residente"])
        jumps = {a["id"]: a["target"] for a in anims.values() if a["target"] is not None}
        self.assertEqual(jumps[0x32C], 0x32D)                 # volta a postura -> postura (do Sagat)
        self.assertEqual(jumps[info["redirects"][0x104]], 0x105)   # inicio do andar -> id que o Ryu pede

    def _late_indices(self, sag_pac, info, rule=8):
        """({registros}, {esferas de ataque}, {esferas de corpo}) que so as entradas dos ids extras novos da regra 8 (ou, com
        rule=10, da regra 10: EXTRA_ALIASES_LAST) pedem; a regra 10 descarta tambem o que a regra 8 ja pede."""
        sag = X.split_sections(sag_pac)
        entries = H.entry_table(sag_pac[sag[1][0]:sag[1][1]])
        extras = {int(k, 16): int(v, 16) for k, v in info["animacoes"]["extras"].items()}
        last = {int(k, 16) for k in info["animacoes"]["extras_ultimos"]}
        group = {i for i in extras if (i in last) == (rule == 10)}
        earlier = {i for i in extras if i not in group and (rule == 10 or i in last)}
        mine, rest = [set(), set(), set()], [set(), set(), set()]
        sources = H.sagat_sources(sag_pac, A.MAPPINGS[(0x16, 0x0C)], {int(k, 16): int(v, 16) for k, v in
                                  info["animacoes"]["servido"].items()}, info["redirects"],
                                  info["animacoes"]["primeiro_extra"], extras)
        for i, src in sources.items():
            if src not in entries or (rule == 8 and i in last):
                continue
            used = H.used_indices(entries[src])
            for k in range(3):
                (mine if i in group else rest)[k].update(used[k])
        return tuple(mine[k] - rest[k] for k in range(3))

    def _hit_sections(self, pac):
        table = struct.unpack_from("<11I", pac)
        return pac[table[6]:table[7]], pac[table[7]:table[8]]

    def test_b1_map_matches_the_exes(self):
        self.assertEqual(H.compute_b1_map(self.exe_a, self.exe_e), H.B1_MAP)

    def test_hit_sections_keep_the_slots_indices(self):
        offs = F.sections(self.ryu)
        r6, r7 = self.ryu[offs[6]:offs[7]], self.ryu[offs[7]:offs[8]]
        sag = X.split_sections(self.sag)
        s6 = self.sag[sag[0][0]:sag[0][1]]
        for pac, _ in self.built:
            n6, n7 = self._hit_sections(pac)
            self.assertEqual(len(n6), H.SEC6_SIZE)
            self.assertEqual(n6[:H.REC_OFF], s6[:H.REC_OFF])                       # esferas do corpo: as do Sagat
            self.assertEqual(n6[0xA0 + 32 * 0x1A:0xA0 + 32 * 0x1D], r6[0xA0 + 32 * 0x1A:0xA0 + 32 * 0x1D])
            ur, ua, ub = set(), set(), set()
            for e in H.entry_table(r7).values():
                a, b, c = H.used_indices(e)
                ur |= a
                ua |= b
                ub |= c
            for i in ur - set(H.FLIGHT_SLOTS):                                    # os do voo do Tiger Storm: regra 15
                self.assertEqual(n6[0xA0 + 32 * i:0xA0 + 32 * i + 32], r6[0xA0 + 32 * i:0xA0 + 32 * i + 32], i)
            for i in ua:
                self.assertEqual(n6[0x20A0 + 8 * i:0x20A0 + 8 * i + 8], r6[0x20A0 + 8 * i:0x20A0 + 8 * i + 8], i)
            for i in ub:
                self.assertEqual(n6[0x28A0 + 8 * i:0x28A0 + 8 * i + 8], r6[0x28A0 + 8 * i:0x28A0 + 8 * i + 8], i)

    def test_hit_entries_are_sagats(self):
        offs = F.sections(self.ryu)
        r6, r7 = self.ryu[offs[6]:offs[7]], self.ryu[offs[7]:offs[8]]
        sag = X.split_sections(self.sag)
        s6, s7 = self.sag[sag[0][0]:sag[0][1]], self.sag[sag[1][0]:sag[1][1]]
        pac, info = self.built[0]
        n6, n7 = self._hit_sections(pac)
        new, old, sagat = H.entry_table(n7), H.entry_table(r7), H.entry_table(s7)
        sources = H.sagat_sources(self.sag, A.MAPPINGS[(0x16, 0x0C)], {int(k, 16): int(v, 16) for k, v in
                                  info["animacoes"]["servido"].items()}, info["redirects"], info["animacoes"]["primeiro_extra"],
                                  {int(k, 16): int(v, 16) for k, v in info["animacoes"]["extras"].items()})
        self.assertIn(0x200, sources)                                         # soco fraco comum -> 0x30B
        self.assertEqual(sources[0x200], 0x30B)
        self.assertEqual(sources[0x207], 0x206)                               # 0x207 -> 0x206 comum: entrada do EX2
        self.assertNotEqual(new[0x207], old[0x207])
        self.assertTrue(any(i >= info["animacoes"]["primeiro_extra"] for i in sources))
        for i in range(0x400):
            if i not in sources:
                self.assertEqual(new.get(i), old.get(i), hex(i))              # o resto e do Ryu
            elif sources[i] not in sagat:
                self.assertNotIn(i, new, hex(i))                              # sem entrada no Sagat
            else:
                e, g = new[i], sagat[sources[i]]
                self.assertEqual(e[13:], g[13:], hex(i))                      # listas iguais
                for k in range(13):
                    if g[k] == 0xFF:
                        self.assertEqual(e[k], 0xFF)
                    elif k < 3:
                        self.assertEqual(n6[0xA0 + 32 * e[k]:0xA0 + 32 * e[k] + 32],
                                         H.translate_record(s6[0xA0 + 32 * g[k]:0xA0 + 32 * g[k] + 32], None,
                                                           g[k] in H.STORM_K2_RECORDS, g[k] in H.STORM_K1_RECORDS))
                    else:
                        base = 0x20A0 if k < 9 else 0x28A0
                        self.assertEqual(n6[base + 8 * e[k]:base + 8 * e[k] + 8], s6[base + 8 * g[k]:base + 8 * g[k] + 8])
        self.assertEqual(sorted(info["golpes"]["ids_do_ex2"]), sorted(i for i in sources if sources[i] in sagat))

    def test_crouching_strong_punch_uses_sagats_reach(self):
        sag = X.split_sections(self.sag)
        s7 = self.sag[sag[1][0]:sag[1][1]]
        pac, info = self.built[0]
        n6, n7 = self._hit_sections(pac)
        g = info["golpes"]
        want = H.rewrite_header(H.entry_table(s7)[0x206], g["mapa_registros"], g["mapa_esferas_ataque"],
                                g["mapa_esferas_corpo"])
        self.assertEqual(H.entry_table(n7)[0x207], want)
        self.assertEqual(len(H.used_indices(want)[1]), 3)                          # tres esferas, ate o punho
        # os indices que so essa entrada pede vem depois de todos os outros: nada ja distribuido muda de lugar
        mine = H.used_indices(H.entry_table(s7)[0x206])
        atk_only = {i for i in mine[1] if i in (6, 7, 8)}
        late = self._late_indices(self.sag, info)[1]
        late10 = self._late_indices(self.sag, info, rule=10)[1]                    # regra 10: depois de tudo
        others = {v for k, v in g["mapa_esferas_ataque"].items() if k not in atk_only and k not in late and k not in late10}
        self.assertGreater(min(g["mapa_esferas_ataque"][i] for i in atk_only), max(others))
        self.assertGreater(min(g["mapa_esferas_ataque"][i] for i in late), max(g["mapa_esferas_ataque"][i] for i in atk_only))

    def test_common_0x206_has_the_same_frames_in_both_games(self):
        ca = {a["id"]: a for a in F.decode_common(T.read_disc(A_DISC, "STG2/S00D.PAC"))}
        cx = {a["id"]: a for a in X.decode_common(T.read_disc(E_DISC, "PL2/BAS.PAC"))}
        a, x = ca[0x206], cx[0x206]
        self.assertEqual((len(a["frames"]), a["end"], a["move"]), (len(x["frames"]), x["end"], x["move"]))
        self.assertEqual([f["h"] for f in a["frames"]], [f["h"] for f in x["frames"]])

    def test_hit_entries_share_equal_bytes_in_id_order(self):
        pac, _ = self.built[0]
        _, n7 = self._hit_sections(pac)
        table = struct.unpack_from("<1024I", n7)
        seen = {}
        last = H.TABLE_BYTES
        for i, o in enumerate(table):
            if not o:
                continue
            data = n7[o:o + H.entry_length(n7, o)]
            if data in seen:
                self.assertEqual(seen[data], o)
            else:
                self.assertEqual(o, last)                                    # entradas novas em ordem crescente
                seen[data] = o
                last = o + len(data)
        self.assertEqual(-(-last // 4) * 4, len(n7))                       # so o alinhamento da secao

    def test_throw_records_take_free_slots_after_the_others(self):
        offs = F.sections(self.ryu)
        r6, r7 = self.ryu[offs[6]:offs[7]], self.ryu[offs[7]:offs[8]]
        sag = X.split_sections(self.sag)
        s6 = self.sag[sag[0][0]:sag[0][1]]
        ur = set()
        for e in H.entry_table(r7).values():
            ur |= H.used_indices(e)[0]
        fill = H.filler_record(r6)
        for pac, info in self.built:
            n6, _ = self._hit_sections(pac)
            golpes = info["golpes"]
            thr = golpes["registros_arremesso"]
            self.assertEqual(sorted(thr), sorted(H.THROW_RECORDS))
            slots = [thr[t] for t in H.THROW_RECORDS]
            self.assertEqual(len(set(slots)), 4)
            self.assertEqual(slots, sorted(slots))                                 # ordem crescente
            late = H.used_indices(H.entry_table(self.sag[X.split_sections(self.sag)[1][0]:
                                                         X.split_sections(self.sag)[1][1]])[0x206])[0]    # da 0x207
            late_x = self._late_indices(self.sag, info)[0]                         # registros so das entradas dos ids extras
            late_10 = self._late_indices(self.sag, info, rule=10)[0]               # e os da regra 10 (depois do Cannon)
            others = {v for k, v in golpes["mapa_registros"].items()
                      if k not in thr and k not in late and k not in late_x and k not in late_10}
            self.assertGreater(min(golpes["mapa_registros"][i] for i in late), max(slots))   # depois dos de arremesso
            self.assertGreater(min(golpes["mapa_registros"][i] for i in late_x),
                               max(golpes["mapa_registros"][i] for i in late))             # os dos ids extras, por ultimo
            self.assertTrue(set(slots).isdisjoint(others))
            for t, slot in thr.items():
                self.assertNotIn(slot, ur)                                         # nenhum registro do Ryu em uso
                if t not in golpes["mapa_registros"]:
                    self.assertEqual(r6[0xA0 + 32 * slot:0xA0 + 32 * slot + 32], fill)    # era um slot livre
                    self.assertGreater(slot, max(others))                         # depois dos ja alocados
                rec = s6[0xA0 + 32 * t:0xA0 + 32 * t + 32]
                self.assertEqual(n6[0xA0 + 32 * slot:0xA0 + 32 * slot + 32],
                                 H.translate_record(rec, H.THROW_REACTIONS))
            self.assertEqual(n6[0xA0 + 32 * thr[0]], 0x45)                         # soco: 0x56 do EX2 -> 0x45 do alpha
            self.assertEqual([n6[0xA0 + 32 * thr[t]] for t in (1, 2, 0x11)], [0, 0, 0])

    def test_cannon_ball_records_come_after_everything_and_are_the_ex2_ones(self):
        """Marco 1 dos supers: o registro 9 do EX2 (a bola do Tiger Cannon, citado por
        indice por sagat_super_recipe.py) recebem os proximos slots livres, depois de tudo; nenhum indice ja dado muda."""
        self.assertEqual(H.CANNON_RECORDS, (9,))
        sag = X.split_sections(self.sag)
        s6 = self.sag[sag[0][0]:sag[0][1]]
        for pac, info in self.built:
            golpes = info["golpes"]
            can = golpes["registros_cannon"]
            self.assertEqual(can, {9: 101})
            given = set(golpes["mapa_registros"].values()) | set(golpes["registros_arremesso"].values())
            late10 = self._late_indices(self.sag, info, rule=10)[0]            # regra 10: depois do Cannon, nao antes
            given = given - {golpes["mapa_registros"][i] for i in late10}
            self.assertEqual(max(given), 100)
            self.assertGreater(min(can.values()), max(given))
            self.assertEqual(golpes["registros_arremesso"], {0: 87, 1: 88, 2: 89, 0x11: 90})
            n6, _ = self._hit_sections(pac)
            for t, slot in can.items():
                rec = s6[0xA0 + 32 * t:0xA0 + 32 * t + 32]
                self.assertEqual(n6[0xA0 + 32 * slot:0xA0 + 32 * slot + 32], H.translate_record(rec))
            self.assertEqual([n6[0xA0 + 32 * can[t]] for t in (9,)], [0x13])     # reacao 0x13 do alpha

    def test_tiger_blow_ids_come_after_everything_and_keep_the_other_ids(self):
        """Etapa dos especiais: 0x359, 0x35A, 0x35B (EX2 0x31E, 0x31F, 0x339) repetem o registro de animacao do 0x347;
        nenhum id nem registro que os arremessos citam se desloca."""
        pac, info = self.built[0]
        an = info["animacoes"]
        self.assertEqual({k: v for k, v in an["extras"].items() if k not in an["extras_ultimos"]},
                         {"0x359": "0x31E", "0x35A": "0x31F", "0x35B": "0x339"})
        self.assertEqual(an["divididos"], {"0x307": "0x358"})
        self.assertEqual(an["ids"], 0x360 - 0x300)                                  # + os 4 ids da regra 10 (0x35C..0x35F)
        served = {int(k, 16): int(v, 16) for k, v in an["servido"].items()}
        self.assertEqual([served[c] for c in (0x317, 0x31A, 0x31D, 0x320, 0x338)], [0x345, 0x346, 0x347, 0x348, 0x354])
        self.assertEqual([served[c] for c in (0x326, 0x327, 0x329, 0x32A)], [0x349, 0x34A, 0x34B, 0x34C])
        self.assertEqual(info["golpes"]["registros_arremesso"], {0: 87, 1: 88, 2: 89, 0x11: 90})
        sec0 = pac[struct.unpack_from("<11I", pac)[0]:struct.unpack_from("<11I", pac)[1]]
        entry = lambda i: F.u32(sec0, 4 * (i - 0x300))
        for i in (0x359, 0x35A, 0x35B):
            self.assertEqual(entry(i), entry(0x347), hex(i))                      # o mesmo registro de animacao
        self.assertNotEqual(entry(0x358), entry(0x347))

    def test_tiger_blow_entries_are_the_ex2_ones_with_new_records_after_all_others(self):
        pac, info = self.built[0]
        n6, n7 = self._hit_sections(pac)
        sag = X.split_sections(self.sag)
        s6, s7 = self.sag[sag[0][0]:sag[0][1]], self.sag[sag[1][0]:sag[1][1]]
        new, ex2 = H.entry_table(n7), H.entry_table(s7)
        g = info["golpes"]
        for mine, src in ((0x359, 0x31E), (0x35A, 0x31F), (0x35B, 0x339), (0x35C, 0x32E), (0x35D, 0x330), (0x35E, 0x331),
                          (0x35F, 0x33A)):
            want = H.rewrite_header(ex2[src], g["mapa_registros"], g["mapa_esferas_ataque"], g["mapa_esferas_corpo"])
            self.assertEqual(new[mine], want, hex(mine))
        late_r, late_a, late_b = self._late_indices(self.sag, info)
        self.assertEqual((len(late_r), len(late_a), len(late_b)), (9, 15, 0))        # os 9 registros e as 15 esferas novos
        self.assertEqual(sorted(late_r), [0x30, 0x31, 0x32, 0x33, 0x34, 0x35, 0x52, 0x53, 0x54])
        slots = [g["mapa_registros"][i] for i in sorted(late_r)]
        self.assertEqual(slots, sorted(slots))
        fin_r, fin_a, _fin_b = self._late_indices(self.sag, info, rule=10)           # os da regra 10 vem depois (e do Cannon)
        others = {v for k, v in g["mapa_registros"].items() if k not in late_r and k not in fin_r}
        self.assertGreater(min(slots), max(others))
        others_a = {v for k, v in g["mapa_esferas_ataque"].items() if k not in late_a and k not in fin_a}
        self.assertGreater(min(g["mapa_esferas_ataque"][i] for i in late_a), max(others_a))
        for src in late_r:                                                     # os registros copiados sao os traduzidos
            self.assertEqual(n6[0xA0 + 32 * g["mapa_registros"][src]:0xA0 + 32 * g["mapa_registros"][src] + 32],
                             H.translate_record(s6[0xA0 + 32 * src:0xA0 + 32 * src + 32]))

    def test_rule_10_ids_and_records_come_after_the_cannon_record_and_nothing_given_moves(self):
        """Marco 2 dos supers: 0x35C, 0x35D, 0x35E, 0x35F (EX2 0x32E, 0x330, 0x331, 0x33A) repetem o registro de animacao do
        dono (0x34D do Raid; 0x347 do Tiger Blow) com a entrada de colisao PROPRIA do EX2; os registros e as esferas novos
        recebem os proximos slots livres depois do registro do Cannon (101). Nada ja distribuido muda."""
        self.assertEqual(A.EXTRA_ALIASES_LAST[(0x16, 0x0C)], (0x32E, 0x330, 0x331, 0x33A))
        self.assertEqual(A.EXTRA_ALIASES[(0x16, 0x0C)], (0x31E, 0x31F, 0x339, 0x32E, 0x330, 0x331, 0x33A))
        for pac, info in self.built:
            an, g = info["animacoes"], info["golpes"]
            self.assertEqual(an["extras_ultimos"], {"0x35C": "0x32E", "0x35D": "0x330", "0x35E": "0x331", "0x35F": "0x33A"})
            served = {int(k, 16): int(v, 16) for k, v in an["servido"].items()}
            # ids que ja eram servidos: os mesmos de antes da regra 10
            self.assertEqual([served[c] for c in (0x30A, 0x32D, 0x32F)], [0x340, 0x34D, 0x34E])
            self.assertEqual([served[c] for c in (0x317, 0x31A, 0x31D, 0x320, 0x338)], [0x345, 0x346, 0x347, 0x348, 0x354])
            self.assertEqual(an["divididos"], {"0x307": "0x358"})
            sec0 = pac[struct.unpack_from("<11I", pac)[0]:struct.unpack_from("<11I", pac)[1]]
            entry = lambda i: F.u32(sec0, 4 * (i - 0x300))
            self.assertEqual(entry(0x35C), entry(0x34D))                           # o registro de animacao do Raid
            for i in (0x35D, 0x35E, 0x35F):
                self.assertEqual(entry(i), entry(0x347), hex(i))                   # o do Tiger Blow (as tres sao apelidos dele)
            self.assertNotEqual(entry(0x34D), entry(0x347))
            # registros: os 11 novos de 102 a 112, depois do Cannon (101), e os de antes inalterados
            fin_r, fin_a, fin_b = self._late_indices(self.sag, info, rule=10)
            self.assertEqual(sorted(fin_r), [0x41, 0x42, 0x43, 0x46, 0x47, 0x48, 0x49, 0x4A, 0x55, 0x56, 0x57])
            self.assertEqual([g["mapa_registros"][i] for i in sorted(fin_r)], list(range(102, 113)))
            self.assertEqual(g["registros_cannon"], {9: 101})
            self.assertEqual(g["registros_arremesso"], {0: 87, 1: 88, 2: 89, 0x11: 90})
            self.assertEqual([g["mapa_registros"][i] for i in range(0x30, 0x36)], list(range(92, 98)))
            self.assertEqual([g["mapa_registros"][i] for i in (0x3E, 0x3F, 0x40, 0x44, 0x45)], [78, 79, 80, 81, 82])
            self.assertEqual(len(fin_a), 18)
            self.assertEqual(sorted(g["mapa_esferas_ataque"][i] for i in fin_a), list(range(168, 186)))   # depois de tudo
            others_a = {v for k, v in g["mapa_esferas_ataque"].items() if k not in fin_a}
            self.assertGreater(min(g["mapa_esferas_ataque"][i] for i in fin_a), max(others_a))
            self.assertEqual(fin_b, set())
            # as entradas sao as do EX2 (cabecalho reescrito) e os registros traduzidos (reacao e nivel de dano do alpha)
            n6, n7 = self._hit_sections(pac)
            sag = X.split_sections(self.sag)
            ex2 = H.entry_table(self.sag[sag[1][0]:sag[1][1]])
            new = H.entry_table(n7)
            for mine, src in ((0x35C, 0x32E), (0x35D, 0x330), (0x35E, 0x331), (0x35F, 0x33A)):
                self.assertEqual(new[mine], H.rewrite_header(ex2[src], g["mapa_registros"], g["mapa_esferas_ataque"],
                                                             g["mapa_esferas_corpo"]), hex(mine))
            s6 = self.sag[sag[0][0]:sag[0][1]]
            for r in fin_r:
                dst = g["mapa_registros"][r]
                self.assertEqual(n6[0xA0 + 32 * dst:0xA0 + 32 * dst + 32], H.translate_record(s6[0xA0 + 32 * r:0xA0 + 32 * r + 32]))
                self.assertLessEqual(n6[0xA0 + 32 * dst], 0x52)
                self.assertLess(n6[0xA0 + 32 * dst + 1], 0x20)
            # regra 11: so os registros 0x46 e 0x47 do Sagat (hi = 1, sem o bit 0x800) mudam de velocidade de lancamento
            for r, flags in ((0x46, 0x6815), (0x47, 0x6805)):
                row = n6[0xA0 + 32 * g["mapa_registros"][r]:0xA0 + 32 * g["mapa_registros"][r] + 32]
                self.assertEqual((row[3], struct.unpack_from("<H", row, 0xC)[0]), (0xA9, flags), hex(r))
            changed = [r for r in range(256)
                       if (s6[0xA0 + 32 * r + 3] >> 4) == 1 and not s6[0xA0 + 32 * r + 0xD] & 8]
            self.assertEqual(changed, [0x46, 0x47])
            # b1 do EX2 de 0x20 em diante com traducao: 0x24 (rec 0x45 e 0x48) e 0x29 (rec 0x44)
            self.assertIn(0x24, g["b1_usado"])
            self.assertIn(0x29, g["b1_usado"])
            self.assertTrue(set(g["b1_usado"]) <= set(H.B1_MAP))

    def test_rule_10_allocation_is_after_the_cannon_even_when_an_entry_shares_nothing(self):
        """A regra 10 e uma regra a parte: sem os ids da regra 10 (EXTRA_ALIASES so com os da regra 8) o conversor da os
        mesmos indices que dava antes (92..100, 101); os da regra 10 so acrescentam."""
        key = (0x16, 0x0C)
        base_extras = A.EXTRA_ALIASES[key][:3]
        _s0, _p, red, info = A.build_bank(self.ryu, self.sag, A.MAPPINGS[key], A.SPLITS.get(key), base_extras)
        _s6, _s7, g0 = H.build_hits(self.ryu, self.sag, A.MAPPINGS[key], info, red)
        _s0, _p, red, info1 = A.build_bank(self.ryu, self.sag, A.MAPPINGS[key], A.SPLITS.get(key), A.EXTRA_ALIASES[key])
        _s6, _s7, g1 = H.build_hits(self.ryu, self.sag, A.MAPPINGS[key], info1, red)
        self.assertNotIn("0x35C", info["extras"])
        for k, v in g0["mapa_registros"].items():
            self.assertEqual(g1["mapa_registros"][k], v)                          # nenhum indice ja distribuido muda
        for k, v in g0["mapa_esferas_ataque"].items():
            self.assertEqual(g1["mapa_esferas_ataque"][k], v)
        self.assertEqual((g0["registros_cannon"], g0["registros_arremesso"]), (g1["registros_cannon"], g1["registros_arremesso"]))
        self.assertEqual(set(g1["mapa_registros"]) - set(g0["mapa_registros"]), set(range(0x41, 0x44)) | {0x46, 0x47, 0x48, 0x49, 0x4A, 0x55, 0x56, 0x57})

    def test_rule_13_the_storm_hold_pair_comes_after_everything_and_moves_nothing(self):
        """Tiger Storm, bola na mao: o registro 0x0B do EX2 em DOIS slots livres consecutivos depois de tudo (113 e 114, depois dos da
        regra 10), o mesmo registro traduzido nos dois (regras 4 e 11, sem ajuste de forca). Nada ja distribuido muda."""
        key = (0x16, 0x0C)
        self.assertEqual(H.HOLD_RECORDS, (0x0B,))
        _s0, _p, red, info = A.build_bank(self.ryu, self.sag, A.MAPPINGS[key], A.SPLITS.get(key), A.EXTRA_ALIASES.get(key))
        s6_with, s7_with, g1 = H.build_hits(self.ryu, self.sag, A.MAPPINGS[key], info, red)
        old = H.HOLD_RECORDS
        try:
            H.HOLD_RECORDS = ()
            s6_without, s7_without, g0 = H.build_hits(self.ryu, self.sag, A.MAPPINGS[key], info, red)
        finally:
            H.HOLD_RECORDS = old
        self.assertEqual(g1["registros_segurar"], {0x0B: 113})
        self.assertEqual(g0["registros_segurar"], {})
        for k in ("mapa_registros", "mapa_esferas_ataque", "mapa_esferas_corpo", "registros_cannon", "registros_arremesso"):
            self.assertEqual(g1[k], g0[k], k)                                      # nenhum indice distribuido muda
        self.assertEqual(s7_with, s7_without)                                      # nenhuma entrada da secao 7 cita o registro
        self.assertGreater(113, max(g1["mapa_registros"].values()))
        self.assertGreater(113, max(g1["registros_arremesso"].values()))
        self.assertGreater(113, g1["registros_cannon"][9])
        diff = [i for i in range(256) if s6_with[0xA0 + 32 * i:0xA0 + 32 * i + 32] != s6_without[0xA0 + 32 * i:0xA0 + 32 * i + 32]]
        self.assertEqual(diff, [*H.FLIGHT_SLOTS, 113, 114])                        # so o par e os seis do voo (regra 15)
        e6 = X.split_sections(self.sag)[0]
        raw = self.sag[e6[0] + 0xA0 + 32 * 0x0B:e6[0] + 0xA0 + 32 * 0x0C]
        want = H.translate_record(raw)
        for k in (113, 114):
            self.assertEqual(s6_with[0xA0 + 32 * k:0xA0 + 32 * k + 32], want)
        self.assertEqual((want[0], struct.unpack_from("<H", want, 0xC)[0]), (0x0E, 0x3815))   # reacao 0x0E, flags do EX2 (bit 0x800 ligado)
        self.assertEqual(want[3], raw[3])                                          # a forca e a do EX2 (o motor de reacao e o mesmo)

    def test_rule_15_the_flying_ball_uses_the_ex2_records_with_the_slots_damage(self):
        key = (0x16, 0x0C)
        _s0, _p, red, info = A.build_bank(self.ryu, self.sag, A.MAPPINGS[key], A.SPLITS.get(key), A.EXTRA_ALIASES.get(key))
        s6, _s7, _g = H.build_hits(self.ryu, self.sag, A.MAPPINGS[key], info, red)
        old = F.sections(self.ryu)[6] + 0xA0
        e6 = X.split_sections(self.sag)[0][0] + 0xA0
        self.assertEqual((H.FLIGHT_SLOTS, H.FLIGHT_RECORDS), (tuple(range(29, 35)), (0x0C,) * 5 + (0x0D,)))
        for slot, src in zip(H.FLIGHT_SLOTS, H.FLIGHT_RECORDS):
            got = s6[0xA0 + 32 * slot:0xA0 + 32 * slot + 32]
            want = H.translate_record(self.sag[e6 + 32 * src:e6 + 32 * src + 32])
            self.assertEqual((got[0], got[2:]), (want[0], want[2:]), slot)
            self.assertEqual(got[1], self.ryu[old + 32 * slot + 1], slot)                 # o dano continua o do slot
            self.assertTrue(got[0xD] & 0x10, slot)                                        # acerta o adversario em qualquer altura

    def test_translated_reactions_and_damage_exist_in_alpha(self):
        pac, info = self.built[0]
        n6, _ = self._hit_sections(pac)
        for dst in info["golpes"]["mapa_registros"].values():
            r = n6[0xA0 + 32 * dst:0xA0 + 32 * dst + 32]
            self.assertLessEqual(r[0], 0x52)
            self.assertNotIn(r[0], H.NEW_REACTIONS)
            self.assertLess(r[1], 0x20)


if __name__ == "__main__":
    unittest.main()
