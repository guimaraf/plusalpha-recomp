"""Testes de tools/sagat_super_recipe.py: a receita do Guard Break, do Tiger Cannon, do Tiger Raid e do Tiger Cyclone do Sagat no
overlay do Ryu (marcos 1 e 2: dois blocos por lado, o 2 na area morta do Evil).

As partes puras usam os ids reais do conversor (constantes). As conferencias com o disco precisam de disc-a e disc-ex2 (e as da
traducao, do capstone) e sao puladas sem eles. O teste diferencial roda a rotina do EX2 e a traducao do alpha no simulador MIPS
de mips_sim.py, com o mesmo "motor" simulado, e compara as chamadas ao executavel e as lojas nos campos (reaproveita o `World`
dos testes dos especiais)."""
import difflib
import re
import struct
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOOLS / "model_view2"), str(TOOLS), str(Path(__file__).resolve().parent)]

import mips_sim  # noqa: E402
import sagat_special_recipe as S  # noqa: E402
import sagat_super_recipe as U  # noqa: E402
import sagat_throw_recipe as TR  # noqa: E402
import test_sagat_special_recipe as TS  # noqa: E402

IDS = TS.IDS
SUPER_IDS = {"ANIM_GB": 0x340, "ANIM_RAID": 0x34D, "ANIM_RAID2": 0x35C, "ANIM_CYC0": 0x34E, "ANIM_CYC1": 0x35D,
             "ANIM_CYC2": 0x35E, "ANIM_CYC3": 0x35F, "ANIM_STORM": 0x34F, "ANIM_STORM_END": 0x352}
RECS = [101, 113]
FIGHTER, OTHER = TS.FIGHTER, TS.OTHER
HAVE_DISCS = TS.HAVE_DISCS


def have_capstone():
    return TS.have_capstone()


def stock_image(side, fill=0xA5):
    """Janela do overlay do lado com o bloco dos especiais JA gravado (como o plugin faz antes) e as palavras originais que a
    receita dos supers troca ou confere; o resto, de enchimento."""
    rec = U.Recipe(side, IDS, SUPER_IDS, RECS)
    mem = S.ES.Mem()
    span = U.PAC_BASE[side] - U.OVL_BASE[side]
    mem.map(U.OVL_BASE[side], bytes([fill]) * span)
    for addr, new, old in rec.sp.patches:
        mem.w32(addr, old)
    for addr, want in rec.sp.guards:
        mem.w32(addr, want)
    for addr, new, old in rec.patches:
        mem.w32(addr, old)
    for addr, want in rec.guards:                      # o contexto do bloco aereo do Tatsumaki, que a receita so confere
        mem.w32(addr, want)
    rec.sp.apply(mem)                                  # as palavras novas dos especiais; a da decisao fica a do `jal` dos especiais
    return rec, mem, span


class Pure(unittest.TestCase):
    def test_both_sides_assemble_and_pass_the_static_checks(self):
        for side in (0, 1):
            rec = U.Recipe(side, IDS, SUPER_IDS, RECS)
            self.assertEqual(U.static_problems(rec), [])
            self.assertEqual(rec.base, U.AREA + side * U.SIDE_DELTA)
            self.assertLessEqual(rec.end, U.PAC_BASE[side])
            self.assertGreaterEqual(rec.base, rec.sp.end)                       # depois do bloco dos especiais
            self.assertEqual(rec.base % 16, 0)
            self.assertGreater(rec.base - rec.sp.end, -1)
            self.assertLess(rec.base - rec.sp.end, 16)                          # sem buraco grande
            # bloco 2: na area morta do Evil (0x80046C20..0x8004796F, +0x49A00 no lado 2), sem tocar a rotina de arremesso
            d = side * U.SIDE_DELTA
            self.assertEqual(rec.base2, 0x80046C20 + d)
            self.assertEqual(rec.base2 % 16, 0)
            self.assertLessEqual(rec.end2, 0x80047970 + d)
            self.assertGreater(rec.end2, rec.base2 + U.DATA2_BYTES)
            self.assertEqual(len(rec.words2), (rec.end2 - rec.base2) // 4)

    def test_block_two_holds_the_raid_and_the_cyclone_in_order_after_its_data(self):
        for side in (0, 1):
            rec = U.Recipe(side, IDS, SUPER_IDS, RECS)
            pos = rec.base2 + U.DATA2_BYTES
            for name in U.ROUTINES2:
                a, b = rec.ranges[name]
                self.assertEqual(a, pos, name)
                self.assertGreater(b, a)
                pos = b
            self.assertEqual(pos, rec.end2)
            self.assertEqual(U.ROUTINES2, ("raid", "cyclone"))
            self.assertEqual(rec.labels["raid"], rec.base2 + U.DATA2_BYTES)
            self.assertEqual(U.static_problems(rec), [])

    def test_routines_are_contiguous_and_cover_the_code(self):
        rec = U.Recipe(0, IDS, SUPER_IDS, RECS)
        pos = rec.base + U.DATA_BYTES
        for name in U.ROUTINES:
            a, b = rec.ranges[name]
            self.assertEqual(a, pos, name)
            self.assertGreater(b, a)
            pos = b
        self.assertEqual(pos, rec.end)

    def test_block_two_data_layout_and_the_ex2_numbers(self):
        rec = U.Recipe(0, IDS, SUPER_IDS, RECS)
        sizes = {"RAID_X": 4 * len(U.RAID_X), "CYC_X0": 4 * len(U.CYC_X0), "CYC_X1": 4 * len(U.CYC_X1),
                 "CYC_LINES": 16 * len(U.CYC_LINES), "CYC_Y": 8 * len(U.CYC_Y), "SCRATCH2": U.SCRATCH2_BYTES}
        self.assertEqual(set(sizes), set(U.OFF2))
        spans = sorted((U.OFF2[n], U.OFF2[n] + s, n) for n, s in sizes.items())
        for (a0, a1, n0), (b0, _b1, n1) in zip(spans, spans[1:]):
            self.assertLessEqual(a1, b0, f"{n0} sobrepoe {n1}")
            self.assertEqual(b0 % 4, 0)
        self.assertLessEqual(spans[-1][1], U.DATA2_BYTES)
        self.assertEqual(U.OFF2["SCRATCH2"] + U.SCRATCH2_BYTES, spans[-1][1])
        for off in U.SCRATCH2_FIELDS.values():
            self.assertTrue(0 <= off < U.SCRATCH2_BYTES and off % 4 == 0)
        self.assertEqual(len(set(U.SCRATCH2_FIELDS.values())), len(U.SCRATCH2_FIELDS))
        # as tabelas no bloco: os mesmos numeros do EX2
        data = struct.pack(f"<{U.DATA2_BYTES // 4}I", *rec.words2[:U.DATA2_BYTES // 4])
        self.assertEqual(data[U.OFF2["RAID_X"]:U.OFF2["RAID_X"] + 44],
                         b"".join(struct.pack("<hh", lim, vel) for lim, vel in U.RAID_X))
        self.assertEqual(U.RAID_X[0], (15, 224))
        self.assertEqual(U.RAID_X[-1], (200, 0))
        self.assertEqual(data[U.OFF2["CYC_LINES"]:U.OFF2["CYC_LINES"] + 48],
                         b"".join(struct.pack("<4i", *row) for row in U.CYC_LINES))
        self.assertEqual(data[U.OFF2["CYC_Y"]:U.OFF2["CYC_Y"] + 80],
                         b"".join(struct.pack("<ii", *row) for row in U.CYC_Y))
        self.assertEqual(U.CYC_Y[0], (1, 0))
        self.assertEqual(U.CYC_Y[-1], (99, 0))
        self.assertEqual(data[U.OFF2["SCRATCH2"]:U.OFF2["SCRATCH2"] + U.SCRATCH2_BYTES], bytes(U.SCRATCH2_BYTES))   # nasce zerado

    def test_the_raid_and_the_cyclone_cite_the_served_ids_and_the_scratch_not_the_vector(self):
        rec = U.Recipe(0, IDS, SUPER_IDS, RECS)
        for name, ids in (("raid", ("ANIM_RAID", "ANIM_RAID2")), ("cyclone", ("ANIM_CYC0", "ANIM_CYC1", "ANIM_CYC2", "ANIM_CYC3"))):
            code = rec.routine_words(name)
            for n in ids:
                want = SUPER_IDS[n]
                self.assertTrue(any(w >> 26 == 9 and (w & 0xFFFF) == want and (w >> 21 & 31) == 0 for w in code), (name, n))
            for w in code:
                if w >> 26 in (0x20, 0x21, 0x23, 0x24, 0x25, 0x28, 0x29, 0x2B, 9):
                    self.assertFalse(U.VECTOR_RANGE[0] <= (w & 0xFFFF) < U.VECTOR_RANGE[1], f"{name}: {w:08X}")
            # as duas usam so os campos de estado do alpha (+0x1513..) e nunca o +6 (o motor o zera)
            self.assertFalse(any(w >> 26 in (0x20, 0x24, 0x28) and (w & 0xFFFF) == 6 and (w >> 21 & 31) == 16 for w in code), name)
        self.assertEqual(U.routine_problems(rec, "raid"), [])
        self.assertEqual(U.routine_problems(rec, "cyclone"), [])

    def test_side_two_differs_only_where_an_overlay_address_is_an_operand(self):
        a, b = U.Recipe(0, IDS, SUPER_IDS, RECS), U.Recipe(1, IDS, SUPER_IDS, RECS)
        self.assertEqual(len(a.words), len(b.words))
        data = U.DATA_BYTES // 4
        # a linha da bola e a tabela de comando sao dados; so o rascunho e o bloco mudam de endereco, nao de palavra
        self.assertEqual(a.words[:data], b.words[:data])
        diff = [i for i, (x, y) in enumerate(zip(a.words, b.words)) if x != y]
        self.assertTrue(diff)
        for i in diff:
            self.assertGreaterEqual(i, data)
            self.assertIn(a.words[i] >> 26, (15, 9, 2, 3), hex(a.words[i]))      # lui, addiu (enderecos), j e jal (alvos)
        data2 = U.DATA2_BYTES // 4                                                # o bloco 2: os dados sao iguais, o resto muda so em enderecos
        self.assertEqual(len(a.words2), len(b.words2))
        self.assertEqual(a.words2[:data2], b.words2[:data2])
        diff2 = [i for i, (x, y) in enumerate(zip(a.words2, b.words2)) if x != y]
        self.assertTrue(diff2)
        for i in diff2:
            self.assertGreaterEqual(i, data2)
            self.assertIn(a.words2[i] >> 26, (15, 9, 2, 3), hex(a.words2[i]))
        data3 = U.DATA3_BYTES // 4                                                # o bloco 3 (Storm): rascunho zerado, o resto muda so em enderecos
        self.assertEqual(len(a.words3), len(b.words3))
        self.assertEqual(a.words3[:data3], b.words3[:data3])
        diff3 = [i for i, (x, y) in enumerate(zip(a.words3, b.words3)) if x != y]
        self.assertTrue(diff3)
        for i in diff3:
            self.assertGreaterEqual(i, data3)
            self.assertIn(a.words3[i] >> 26, (15, 9, 2, 3), hex(a.words3[i]))
        for (xa, na, oa), (xb, nb, ob) in list(zip(a.patches, b.patches))[:5]:        # despacho: ponteiros de overlay
            self.assertEqual((xb, nb, ob), (xa + U.SIDE_DELTA, na + U.SIDE_DELTA, oa + U.SIDE_DELTA))
        (xa, na, oa), (xb, nb, ob) = a.patches[5], b.patches[5]                        # Tatsumaki aereo: `jal` do EXE -> a mesma palavra
        self.assertEqual((xb, nb, ob), (xa + U.SIDE_DELTA, na, oa))
        (xa, na, oa), (xb, nb, ob) = a.patches[-2], b.patches[-2]                      # `jal`: so o campo do alvo muda
        self.assertEqual((xb, nb - na, ob - oa), (xa + U.SIDE_DELTA, U.SIDE_DELTA >> 2, U.SIDE_DELTA >> 2))
        (xa, na, oa), (xb, nb, ob) = a.patches[-1], b.patches[-1]                      # gate: `j` (alvo) e `beqz` relativo (igual)
        self.assertEqual((xb, nb - na, ob), (xa + U.SIDE_DELTA, U.SIDE_DELTA >> 2, oa))

    def test_patch_list_order_and_content(self):
        rec = U.Recipe(0, IDS, SUPER_IDS, RECS)
        addrs = [a for a, _n, _o in rec.patches]
        self.assertEqual(addrs[:5], [U.DISPATCH + 4 * s for s in (2, 5, 6, 7, 8)])  # despacho primeiro
        self.assertEqual(addrs[5], U.AIR_SITE)                                      # depois a variante aerea do Tatsumaki do Ryu
        self.assertEqual(addrs[-2:], [rec.decide_call, U.GATE_SITE])                # a chamada da decisao e o gate por ultimo
        self.assertEqual(len(addrs), 8)
        by = {a: (n, o) for a, n, o in rec.patches}
        self.assertEqual(by[U.DISPATCH + 8], (rec.labels["gb"], 0x80045A14))
        self.assertEqual(by[U.DISPATCH + 20], (rec.labels["thunk_hi"], 0x80046394))
        self.assertEqual(by[U.DISPATCH + 24], (rec.labels["raid"], 0x800465E0))      # estado 6: o Tiger Raid
        self.assertEqual(by[U.DISPATCH + 28], (rec.labels["cyclone"], 0x800465E0))   # estado 7: o Tiger Cyclone (repetia o 6)
        self.assertEqual(by[U.DISPATCH + 32], (rec.labels["storm"], 0x80046C1C))     # estado 8: o Tiger Storm (o "estado 8" neutralizado)
        # a unica palavra do bloco aereo (contador 0x135C) que muda: o `jal 0x8015830C` vira `move v0, zero`
        self.assertEqual(by[U.AIR_SITE], (0x00001021, 0x0C0560C3))
        self.assertEqual(rec.guards, [(a, w) for a, w in sorted(U.AIR_CONTEXT.items())])
        # a palavra trocada e o `jal RYU_DECIDE` dos especiais (decide + 0xC), que passa a ser `jal stdecide` (o Storm; ele chama `sdecide`)
        self.assertEqual(rec.decide_call, rec.sp.labels["decide"] + 12)
        new, old = by[rec.decide_call]
        self.assertEqual(old, 0x0C000000 | (U.RYU_DECIDE >> 2 & 0x03FFFFFF))
        self.assertEqual(new, 0x0C000000 | (rec.labels["stdecide"] >> 2 & 0x03FFFFFF))
        self.assertEqual(rec.sp.words[(rec.decide_call - rec.sp.base) // 4], old)    # e e mesmo o que o bloco dos especiais tem
        # nenhuma troca nas palavras do Ryu fora do despacho e da palavra aerea (a decisao do Ryu e a bola ficam intactas)
        for a, _n, _o in rec.patches[:5]:
            self.assertTrue(U.DISPATCH <= a < U.DISPATCH + 0x40, hex(a))
        # a unica palavra do bloco do Hadouken do Ryu que muda: `beqz v0,0x80045158` (regra da dupla) -> `j gate`
        self.assertEqual(by[U.GATE_SITE], (0x08000000 | (rec.labels["gate"] >> 2 & 0x03FFFFFF), 0x10400015))

    def test_apply_is_idempotent_and_touches_only_the_area_and_the_listed_words(self):
        for side in (0, 1):
            rec, mem, span = stock_image(side)
            before = mem.read(U.OVL_BASE[side], span)
            rec.apply(mem)
            once = mem.read(U.OVL_BASE[side], span)
            rec.apply(mem)
            self.assertEqual(once, mem.read(U.OVL_BASE[side], span))
            changed = {i for i in range(span) if once[i] != before[i]}
            ok = set(range(rec.base - U.OVL_BASE[side], rec.end - U.OVL_BASE[side]))
            ok |= set(range(rec.base2 - U.OVL_BASE[side], rec.end2 - U.OVL_BASE[side]))               # o bloco 2 (area morta do Evil)
            ok |= set(range(rec.base3 - U.OVL_BASE[side], rec.end3 - U.OVL_BASE[side]))               # o bloco 3 (handlers mortos do Ryu)
            self.assertEqual(mem.r32(rec.base3 + 0x10), rec.words3[4])
            ok |= {a - U.OVL_BASE[side] + k for a, _n, _o in rec.patches for k in range(4)}
            self.assertEqual(mem.r32(rec.base2), rec.words2[0])
            self.assertEqual(mem.r32(rec.end2 - 4), rec.words2[-1])
            self.assertLessEqual(changed, ok)
            self.assertTrue(any(i < rec.base - U.OVL_BASE[side] for i in changed))   # (as trocas existem)

    def test_guard_refuses_a_foreign_word_and_a_missing_specials_block(self):
        for index in (0, 3, 4, 5, 6):                                               # despacho, o [8] do Storm, o Tatsumaki aereo e a decisao
            rec, mem, _span = stock_image(0)
            addr = rec.patches[index][0]
            mem.w32(addr, 0x80012345)
            with self.assertRaises(ValueError):
                rec.apply(mem)
            self.assertEqual(mem.r32(rec.base), 0xA5A5A5A5)                         # nada foi gravado
            self.assertEqual(mem.r32(rec.base2), 0xA5A5A5A5)
        rec = U.Recipe(0, IDS, SUPER_IDS, RECS)                                       # sem os especiais gravados
        mem = S.ES.Mem()
        mem.map(U.OVL_BASE[0], bytes(U.PAC_BASE[0] - U.OVL_BASE[0]))
        for addr, _new, old in rec.patches[:-1]:
            mem.w32(addr, old)
        for addr, want in rec.guards:
            mem.w32(addr, want)
        with self.assertRaises(ValueError):
            rec.apply(mem)
        self.assertEqual(mem.r32(rec.base), 0)
        self.assertEqual(mem.r32(rec.base2), 0)
        # a guarda do Tatsumaki aereo: uma palavra vizinha estranha (outro bloco) recusa tudo
        rec, mem, _span = stock_image(0)
        mem.w32(U.AIR_SITE - 0x18, 0x12345678)
        with self.assertRaises(ValueError):
            rec.apply(mem)
        self.assertEqual(mem.r32(rec.base2), 0xA5A5A5A5)

    def test_the_dead_area_guard_by_hash_accepts_the_stock_and_the_new_head_and_refuses_anything_else(self):
        """Com o hash das palavras originais da area morta (aqui, palavras sinteticas): a cauda tem de ser a original; o trecho do
        bloco, o original ou ja o novo (idempotente); uma palavra estranha em qualquer parte recusa e nada e gravado."""
        for side in (0, 1):
            d = side * U.SIDE_DELTA
            stock = [(0x9E3779B9 * (k + 1)) & 0xFFFFFFFF for k in range((U.AREA2_END - U.AREA2) // 4)]
            rec = U.Recipe(side, IDS, SUPER_IDS, RECS, stock)
            self.assertEqual(len(stock), 852)

            def image():
                _rec, mem, _span = stock_image(side)
                for k, w in enumerate(stock):
                    mem.w32(U.AREA2 + d + 4 * k, w)
                return mem
            mem = image()
            rec.apply(mem)
            self.assertEqual([mem.r32(rec.base2 + 4 * k) for k in range(len(rec.words2))], rec.words2)
            rec.apply(mem)                                                           # de novo: o trecho ja e o novo
            for k in (3, rec.area2_head - 1):                                       # trecho do bloco estranho: recusa
                mem = image()
                mem.w32(U.AREA2 + d + 4 * k, 0xDEADBEEF)
                with self.assertRaises(ValueError):
                    rec.apply(mem)
                self.assertEqual(mem.r32(rec.base), 0xA5A5A5A5)
                self.assertEqual(mem.r32(U.AREA2 + d + 4 * (k - 1)), stock[k - 1])
            for k in (rec.area2_head, len(stock) - 1):                              # cauda estranha: recusa mesmo com o trecho novo
                mem = image()
                rec.apply(mem)
                mem.w32(U.AREA2 + d + 4 * k, 0xDEADBEEF)
                with self.assertRaises(ValueError):
                    rec.apply(mem)
        h = 2166136261
        for b in (4, 3, 2, 1):                                                       # FNV-1a por byte (little-endian), como o plugin
            h = ((h ^ b) * 16777619) & 0xFFFFFFFF
        self.assertEqual(U.fnv32([0x01020304]), h)

    def test_ids_and_records_are_in_the_code_and_the_data(self):
        rec = U.Recipe(0, IDS, SUPER_IDS, RECS)
        code = rec.words[U.DATA_BYTES // 4:]
        for name in ("ANIM_GB", "ANIM_SHOT_HI"):
            want = (SUPER_IDS | IDS)[name]
            self.assertTrue(any(w >> 26 == 9 and (w & 0xFFFF) == want and (w >> 21 & 31) == 0 for w in code), name)
        lines = struct.unpack("<IHBB", struct.pack("<2I", *rec.words[:2]))
        self.assertEqual(lines, (U.CANNON_SPEED, U.CANNON_LIFE, 101, U.CANNON_FLAGS))
        other = U.Recipe(0, IDS, SUPER_IDS, [7, RECS[1]])
        self.assertNotEqual(rec.words, other.words)
        self.assertEqual(rec.ranges, other.ranges)
        other = U.Recipe(0, IDS, dict(SUPER_IDS, ANIM_GB=0x350), RECS)
        self.assertNotEqual(rec.words, other.words)
        other = U.Recipe(0, IDS, dict(SUPER_IDS, ANIM_CYC3=0x350), RECS)                 # o id do final do Cyclone esta so no bloco 2
        self.assertEqual(rec.words, other.words)
        self.assertNotEqual(rec.words2, other.words2)

    def test_data_layout_does_not_overlap_and_fits(self):
        sizes = {"LINES_CANNON": 8, "CMD_236236K": 16, "SCRATCH": U.SCRATCH_BYTES}
        self.assertEqual(set(sizes), set(U.OFF))
        spans = sorted((U.OFF[n], U.OFF[n] + s, n) for n, s in sizes.items())
        for (a0, a1, n0), (b0, _b1, n1) in zip(spans, spans[1:]):
            self.assertLessEqual(a1, b0, f"{n0} sobrepoe {n1}")
            self.assertEqual(b0 % 4, 0)
        self.assertEqual(U.OFF["SCRATCH"] + U.SCRATCH_BYTES, U.DATA_BYTES)
        for off in U.SCRATCH_FIELDS.values():
            self.assertTrue(0 <= off < U.SCRATCH_BYTES and off % 4 == 0)
        self.assertEqual(len(set(U.SCRATCH_FIELDS.values())), len(U.SCRATCH_FIELDS))

    def test_only_the_cannon_touches_the_vector_field_and_only_the_release_signal(self):
        rec = U.Recipe(0, IDS, SUPER_IDS, RECS)
        for name in U.ROUTINES + U.ROUTINES2:
            offs = set()
            for w in rec.routine_words(name):
                if w >> 26 in (0x20, 0x21, 0x23, 0x24, 0x25, 0x28, 0x29, 0x2B, 9):
                    if U.VECTOR_RANGE[0] <= (w & 0xFFFF) < U.VECTOR_RANGE[1]:
                        offs.add(w & 0xFFFF)
            self.assertEqual(offs, {0x13A0} if name == "cannon" else set(), name)
        start, _end = rec.ranges["cannon"]
        i = (start - rec.base) // 4 + 12
        saved = rec.words[i]
        rec.words[i] = 0x8E220000 | 0x13A4                                         # lw v0,0x13a4(s1)
        self.assertTrue(any("vetor do motor" in p for p in U.routine_problems(rec, "cannon")))
        rec.words[i] = saved
        self.assertEqual(U.routine_problems(rec, "cannon"), [])

    def test_load_delay_and_delay_slot_checks_see_a_hazard(self):
        rec = U.Recipe(0, IDS, SUPER_IDS, RECS)
        start, _end = rec.ranges["gb"]
        i = (start - rec.base) // 4 + 8
        saved = rec.words[i:i + 2]
        rec.words[i:i + 2] = [0x8E020000, 0x00421021]                              # lw v0,0(s0) ; addu v0,v0,v0
        self.assertTrue(any("atraso de carga" in p for p in U.routine_problems(rec, "gb")))
        rec.words[i:i + 2] = saved
        j = (rec.ranges["sdecide"][0] - rec.base) // 4 + 11
        saved = rec.words[j]
        rec.words[j] = 0x08000000 | (rec.labels["sdecide"] >> 2 & 0x03FFFFFF)       # j no atraso do jal
        self.assertTrue(any("atraso de desvio" in p for p in U.routine_problems(rec, "sdecide")))
        rec.words[j] = saved
        self.assertEqual(U.static_problems(rec), [])

    def test_a_leaf_routine_cannot_touch_saved_registers(self):
        rec = U.Recipe(0, IDS, SUPER_IDS, RECS)
        start, _end = rec.ranges["gb_pay"]
        i = (start - rec.base) // 4
        saved = rec.words[i]
        rec.words[i] = 0x8E100000                                                  # lw s0,0(s0)
        self.assertTrue(any("folha" in p for p in U.routine_problems(rec, "gb_pay")))
        rec.words[i] = saved

    def test_thunks_set_the_scratch_flag_and_animation(self):
        rec = U.Recipe(0, IDS, SUPER_IDS, RECS)
        scr = rec.base + U.OFF["SCRATCH"]
        for name, low, anim in (("thunk_hi", 0, IDS["ANIM_SHOT_HI"]),):
            sim = mips_sim.Sim()
            sim.load(rec.base, struct.pack(f"<{len(rec.words)}I", *rec.words))
            sim.poke(scr + U.SCRATCH_FIELDS["SC_FLAG"], 4, 0x77)
            pc = rec.labels[name]
            sim.r[31] = mips_sim.END
            for _ in range(20):
                pc = sim.step(pc)
                if pc == rec.labels["cannon"]:
                    break
            self.assertEqual(pc, rec.labels["cannon"])
            self.assertEqual(sim.rd(scr + U.SCRATCH_FIELDS["SC_FLAG"], 4), low)
            self.assertEqual(sim.rd(scr + U.SCRATCH_FIELDS["SC_ANIM"], 4), anim)

    def test_cannon_geometry_matches_the_ex2_observations(self):
        # y observado no EX2 (obj 0x21): -424 (alto) e -272 (baixo); y = dono - 0x130 + u16 e o desenho no mesmo y (+0xAE = 0)
        self.assertEqual({k: v - 0x130 for k, v in U.CANNON_HEIGHT.items()}, U.CANNON_COLLISION_Y)
        self.assertEqual(U.CANNON_COLLISION_Y, {"CHEIGHT_HIGH": -424})
        self.assertEqual(U.CANNON_SPEED >> 3, 244)                                  # 244 por quadro (0x7A0 / 8)
        self.assertEqual(len(U.pack_cannon_lines(RECS[:U.N_CANNON_RECS])), 8)


# --- Comportamento no simulador (a decisao, o pagamento e a bola) -----------------------------------------------------------
def sim_for(rec, fields=None):
    """Simulador com o bloco dos especiais (ball_slot) e o dos supers carregados."""
    sim = mips_sim.Sim()
    sim.load(rec.sp.base, struct.pack(f"<{len(rec.sp.words)}I", *rec.sp.words))
    sim.load(rec.base, struct.pack(f"<{len(rec.words)}I", *rec.words))
    sim.watch = (FIGHTER, FIGHTER + 0x2000)
    f = {0x68: (4, OTHER), 0x1513: (1, 0), 0x1514: (1, 0), 0x1515: (1, 60), 0x70: (2, 0)}
    f.update(fields or {})
    for off, (n, v) in f.items():
        sim.poke(FIGHTER + off, n, v)
    return sim


class Behavior(unittest.TestCase):
    def setUp(self):
        self.rec = U.Recipe(0, IDS, SUPER_IDS, RECS)
        self.cmd = self.rec.base + U.OFF["CMD_236236K"]

    def run_sdecide(self, matches, fields=None, perm=True, slot=0x80300000, mem=None):
        sim = sim_for(self.rec, fields)
        for a, n, v in (mem or ()):
            sim.poke(a, n, v)
        log = TS.decide_world(sim, self.rec, matches, perm, slot)
        sim.call(self.rec.labels["sdecide"], [FIGHTER])
        return sim, log

    def test_the_cyclone_is_tested_first_and_the_ryu_decision_runs_after_when_nothing_fires(self):
        sim, log = self.run_sdecide({})
        self.assertEqual([e[0] for e in log], ["match", "ryu"])
        self.assertEqual(log[1], ("ryu", FIGHTER))                                    # a0 = lutador preservado
        self.assertEqual(log[0][1:], (0x136C, self.cmd, 7))                           # contador +0x136C, tabela, prioridade 7
        self.assertEqual(sim.rd(FIGHTER + 0x1517, 1), 0)
        self.assertEqual([e for e in sim.events if e[0] == "st"], [])

    def test_the_cyclone_command_is_236236_and_the_kick_mask_and_has_no_ball_test(self):
        """A mascara de chutes 0x0640 esta ligada na tabela (era 0 no marco 1) e o bloco nao chama o teste de bola livre."""
        words = self.rec.words
        table = words[U.OFF["CMD_236236K"] // 4:U.OFF["CMD_236236K"] // 4 + 4]
        self.assertEqual(table, list(U.CMD_236236K))
        # forma do Evil Ryu (0x800431FC): tipo 0, 5 passos 4000,6000,2000,4000,6000 e a mascara de chutes (o ultimo "frente"
        # nao e esperado: o K no baixo-frente da 2a meia-volta ja vale, antes do 236+K do Ground Tiger Shot)
        self.assertEqual(table, [0x00050000, 0x60004000, 0x40002000, 0x06406000])
        self.assertEqual(table[3] >> 16, 0x0640)
        self.assertEqual(U.CMD_236236K[3] >> 16, U.CYCLONE_MASK)
        raw = struct.pack("<4I", *table)
        self.assertEqual(struct.unpack("<7H", raw[:14]), (0, 5, 0x4000, 0x6000, 0x2000, 0x4000, 0x6000))
        self.assertEqual(struct.unpack_from("<H", raw, 4 + 2 * 5)[0], 0x0640)
        a, b = self.rec.ranges["sdecide"]
        targets = {S.branch_target(w, 0x80000000) for w in self.rec.routine_words("sdecide") if w >> 26 == 3}
        self.assertNotIn(self.rec.sp.labels["ball_slot"], targets)                          # (sem BALL_SLOT)
        self.assertEqual(targets, {U.RYU_DECIDE, S.F_MATCH, S.F_PERM, S.F_SETMODE})
        self.assertEqual(self.rec.routine_words("sdecide")[0], 0x27BDFFD8)                  # mesmo quadro de pilha

    def test_236236k_fires_state_7_with_the_strength_and_clears_both_counters(self):
        for strength in (0, 1, 2):
            sim, log = self.run_sdecide({0x136C: strength})
            # (sem o teste de bola livre; e SEM a decisao do Ryu: o Crush 623+K que casa junto nao roda)
            self.assertEqual([e[0] for e in log], ["match", "perm", "mode"])
            self.assertEqual(log[1][1:], (0xF, 7))                                    # permissao com o limiar 0xF para o estado 7
            self.assertEqual(log[2], ("mode", 0x13))
            self.assertEqual(sim.rd(FIGHTER + 0x1517, 1), 7)
            self.assertEqual(sim.rd(FIGHTER + 0x1518, 1), strength)
            self.assertEqual(sim.rd(FIGHTER + 0x136C, 4), 0)
            self.assertEqual(sim.rd(FIGHTER + 0x1364, 4), 0)                          # o 236+K (Ground Tiger Shot) e engolido

    def test_a_fired_cyclone_skips_the_ryu_decision_so_the_crush_cannot_steal_the_frame(self):
        """236236+K contem 623+K (Tiger Crush, dentro de RYU_DECIDE): com o comando do Cyclone completo, RYU_DECIDE nao roda."""
        sim, log = self.run_sdecide({0x136C: 1})
        self.assertNotIn("ryu", [e[0] for e in log])
        self.assertEqual(sim.rd(FIGHTER + 0x1517, 1), 7)
        # se o Cyclone nao dispara (no ar, sem permissao, barra baixa), a decisao do Ryu roda como antes, com a0 = lutador
        for fields, perm in (({0x1513: (1, 3)}, True), ({}, False), ({0x1515: (1, 49)}, True)):
            sim, log = self.run_sdecide({0x136C: 1}, fields, perm)
            self.assertEqual(log[-1], ("ryu", FIGHTER))
            self.assertEqual(sim.rd(FIGHTER + 0x1517, 1), 0)

    def test_it_does_not_fire_in_the_air_or_without_permission_ball_or_bar(self):
        for fields, perm, slot in (({0x1513: (1, 3)}, True, 0x80300000), ({}, False, 0x80300000),
                                   ({0x1515: (1, 49)}, True, 0x80300000)):
            sim, log = self.run_sdecide({0x136C: 1}, fields, perm, slot)
            self.assertNotIn(("mode", 0x13), log)
            self.assertEqual(sim.rd(FIGHTER + 0x1517, 1), 0)
            self.assertEqual(sim.rd(FIGHTER + 0x136C, 4), 0)                          # (nunca gravado: o contador e do motor)
        # sem bola livre (a rotina de bolas devolve 0) o Cyclone sai: o bloco do EX2 nao cria bola nem pede uma livre
        sim, log = self.run_sdecide({0x136C: 1}, {}, True, 0)
        self.assertIn(("mode", 0x13), log)
        self.assertNotIn("slot", [e[0] for e in log])
        self.assertEqual(sim.rd(FIGHTER + 0x1517, 1), 7)
        # barra baixa, mas o atalho de depuracao [0x801D7894] & 0x2000 (o mesmo que o Ryu aceita): dispara
        sim, log = self.run_sdecide({0x136C: 1}, {0x1515: (1, 49)}, mem=[(0x801D7894, 2, 0x2000)])
        self.assertIn(("mode", 0x13), log)
        self.assertEqual(sim.rd(FIGHTER + 0x1517, 1), 7)
        # barra exatamente 50 dispara
        sim, log = self.run_sdecide({0x136C: 1}, {0x1515: (1, 50)})
        self.assertIn(("mode", 0x13), log)

    def test_sdecide_keeps_the_stack_and_saved_registers(self):
        sim = sim_for(self.rec)
        TS.decide_world(sim, self.rec, {0x136C: 1})
        for n in (16, 31):
            sim.r[n] = 0xABC0 + n
        sp = 0x801FF000
        sim.call(self.rec.labels["sdecide"], [FIGHTER], sp=sp)
        self.assertEqual((sim.r[16], sim.r[29]), (0xABC0 + 16, sp))

    def pay(self, bar, opp=0, game=1):
        sim = sim_for(self.rec, {0x1515: (1, bar)})
        sim.poke(OTHER + 0x1514, 1, opp)
        sim.poke(0x801D39C4, 2, game)
        sim.call(self.rec.labels["gb_pay"], [FIGHTER])
        return sim.rd(FIGHTER + 0x1515, 1)

    def test_gb_pay_takes_fifty_with_a_floor_of_zero(self):
        self.assertEqual([self.pay(b) for b in (150, 100, 60, 50, 49, 10, 0)], [100, 50, 10, 0, 0, 0, 0])
        self.assertEqual(self.pay(100, opp=0xFF), 100)                                # sem adversario vivo: nao paga
        self.assertEqual(self.pay(100, game=0), 100)                                  # sem o flag de partida: nao paga

    def test_gb_pay_keeps_nothing_but_the_bar(self):
        sim = sim_for(self.rec)
        sim.poke(0x801D39C4, 2, 1)
        sim.call(self.rec.labels["gb_pay"], [FIGHTER])
        self.assertEqual([e[1] for e in sim.events if e[0] == "st"], [0x1515])        # a unica loja no lutador

    def test_trail_builds_the_effect_with_the_foot_bone_id(self):
        sim = sim_for(self.rec)
        obj = 0x80310000
        sim.stubs[U.F_POOL2] = lambda s: obj
        sim.call(self.rec.labels["trail"], [FIGHTER])
        self.assertEqual((sim.rb(obj), sim.rb(obj + 2), sim.rb(obj + 3), sim.rd(obj + 0xB8, 4)), (1, 0x10, 10, FIGHTER))
        sim2 = sim_for(self.rec)
        sim2.stubs[U.F_POOL2] = lambda s: 0
        sim2.call(self.rec.labels["trail"], [FIGHTER])                               # sem objeto livre: nada acontece

    def cannon_run(self, low, ticks=60, slot=0x80300000, mem=()):
        rec = self.rec
        sim = sim_for(rec, {0x1517: (1, 7 if low else 5), 0x1519: (1, 0)})
        for a, n, v in mem:
            sim.poke(a, n, v)
        log = []
        state = {"frame": 0}
        names = {S.F_ANIM: "ANIM", S.F_ADV: "ADV", S.F_TURN: "TURN", S.F_ZERO: "ZERO", S.F_POS: "POS", S.F_VOICE: "VOICE",
                 S.F_POSTURE: "POSTURE", S.F_NEWOBJ: "NEWOBJ", S.F_FACE: "FACE", U.F_FLASH: "FLASH"}

        def stub(name):
            def f(s):
                log.append((name, s.r[4], s.r[5], s.r[6], s.r[7], state["frame"]))
                if name == "ANIM":
                    state["frame"] = 0
                    s.poke(FIGHTER + 0x1DA, 2, 0)
                if name == "ADV":
                    state["frame"] += 1
                    s.poke(FIGHTER + 0x1DA, 2, state["frame"])
                if name == "FLASH":
                    return 0x80320000
                return 0
            return f
        for a, n in names.items():
            sim.stubs[a] = stub(n)
        sim.stubs[S.F_SLOT] = (lambda s: log.append(("SLOT", s.r[4])) or slot(s)) if callable(slot) \
            else (lambda s: log.append(("SLOT", s.r[4])) or slot)
        entry = rec.labels["thunk_hi"]
        self.ticks_at_frame = 0
        for _ in range(ticks):
            if sim.rd(FIGHTER + 0x1DA, 2) == 6 and sim.rb(FIGHTER + 5) == 1:
                self.ticks_at_frame += 1
            sim.call(entry, [FIGHTER])
        return sim, log

    def test_the_cannon_creates_the_ball_with_the_own_row_height_and_releases_it_at_once(self):
        for low in (0,):                                                            # so o alto: o Ground Tiger Cannon saiu
            sim, log = self.cannon_run(low)
            obj = 0x80300000
            created = [e for e in log if e[0] == "NEWOBJ"]
            self.assertEqual(len(created), 1)
            self.assertEqual(created[0][1:5], (obj, FIGHTER, 0, 0))                    # tipo 0, forca 0
            self.assertEqual(created[0][5], 7)                                          # no quadro 7 (depois da pausa do 6)
            self.assertEqual(sim.rd(obj + 0x10B8, 4), self.rec.base + U.OFF["LINES_CANNON"] + 8 * low)
            u16 = mips_sim.s16(sim.rd(S.HEIGHT_HW, 2))
            self.assertEqual(u16, 32 if low else -120)
            self.assertEqual(sim.rd(obj + 0xAE, 2), 0)                                  # desenho no mesmo y da colisao
            self.assertEqual(mips_sim.s16(sim.rd(obj + 0x16, 2)), -272 if low else -424)
            self.assertEqual(sim.rd(obj + 3, 1), 0)
            self.assertEqual(sim.rd(FIGHTER + 0x13A0, 4), 1)                            # solta na criacao
            self.assertEqual(sim.rd(FIGHTER + 0x1513, 1), low)
            self.assertEqual((sim.rd(FIGHTER + 0x151A, 1), sim.rd(FIGHTER + 0x151C, 1)), (7, 7))
            anim = IDS["ANIM_SHOT_LO" if low else "ANIM_SHOT_HI"]
            self.assertEqual([e[2] for e in log if e[0] == "ANIM"], [anim])
            voice = [e for e in log if e[0] == "VOICE"]
            self.assertEqual([(e[3], e[5]) for e in voice], [(U.VOICES["VOICE_CANNON"], 7)])
            self.assertEqual(sim.rd(FIGHTER + 5, 1), 3)                                 # o subestado chegou ao 3 (quadro 12)

    def test_the_cannon_flash_is_the_ryu_super_flash_at_frame_5_with_bone_3(self):
        sim, log = self.cannon_run(0)
        flash = [e for e in log if e[0] == "FLASH"]
        self.assertEqual(len(flash), 1)
        self.assertEqual(flash[0][5], 5)
        obj = 0x80320000
        self.assertEqual((sim.rb(obj), sim.rb(obj + 2), sim.rb(obj + 3), sim.rd(obj + 8, 2), sim.rd(obj + 0xA, 2),
                          sim.rd(obj + 0x3A, 2)), (1, 8, 0, 0, 0, U.FLASH_BONE))
        # sem debito em codigo: nenhuma loja na barra
        self.assertNotIn(0x1515, [e[1] for e in sim.events if e[0] == "st"])

    def test_the_cannon_holds_the_pose_at_frame_6_for_four_ticks(self):
        sim, log = self.cannon_run(0)
        frames = [e[5] for e in log if e[0] == "ADV"]                                   # quadro em que cada avanco foi pedido
        self.assertEqual(frames.count(6), 1)                                            # so avanca no 4o tique do quadro 6
        self.assertEqual(self.ticks_at_frame, 4)

    def test_the_cannon_allocates_the_ball_directly_even_with_a_tiger_shot_alive(self):
        # 0x80123CA8 de verdade: o primeiro objeto do lado com +0 == 0 (lado 0: A em 0x801DF158, B em +0x10C4). Com o Tiger
        # Shot vivo em A (linha propria, bit 7 desligado) a regra da dupla do Ryu recusaria; o Cannon nao a consulta
        a, b = 0x801DF158, 0x801DF158 + 0x10C4

        def real_slot(s):
            return next((o for o in (a, b) if s.rb(o) == 0), 0)
        shot_row = self.rec.sp.base + S.OFF["LINES_SHOT"]
        sim, log = self.cannon_run(0, slot=real_slot, mem=[(a, 1, 2), (a + 0x10B8, 4, shot_row), (a + 0x10BE, 1, 0),
                                                           (b + 0x10BE, 1, 1)])
        created = [e for e in log if e[0] == "NEWOBJ"]
        self.assertEqual([e[1] for e in created], [b])                                  # o segundo slot
        self.assertEqual([e for e in log if e[0] == "SLOT"], [("SLOT", 0)])             # o lado (bit 0 de +0x70) e nada mais
        self.assertEqual(sim.rd(b + 0x10B8, 4), self.rec.base + U.OFF["LINES_CANNON"])
        self.assertEqual(sim.rd(a + 0x10B8, 4), shot_row)                               # o Shot nao foi tocado
        self.assertEqual(sim.rd(FIGHTER + 0x13A0, 4), 1)
        # com os dois slots ocupados o Cannon nao cria (a decisao do Ryu ja o teria recusado: 0x80123CA8 = 0)
        sim, log = self.cannon_run(0, slot=real_slot, mem=[(a, 1, 2), (b, 1, 2)])
        self.assertEqual([e for e in log if e[0] == "NEWOBJ"], [])

    def test_the_cannon_marks_its_ball_with_the_ex2_shock_sphere(self):
        sim, _ = self.cannon_run(0)
        obj = 0x80300000
        self.assertEqual((sim.rb(obj + 0x10C2), sim.rb(obj + 0x10C3)), (0x20, 0x50))        # dy do EX2 (alto) e raio 0x50

    def run_gate(self, other_active, other_row, other_b3=0, sub_slot=0x80300000):
        """Roda `gate` como o `j` da decisao do Ryu a faz: s0 = lutador; os dois pontos de saida (0x80045108, 0x80045158) sao
        pedacinhos que gravam t9 (1 = segue, 2 = recusa) e voltam ao fim da simulacao."""
        rec = self.rec
        sim = sim_for(rec)
        other = 0x801DF158 + 0x10C4
        sim.poke(other, 1, 2 if other_active else 0)
        sim.poke(other + 3, 1, other_b3)
        sim.poke(other + 0x10B8, 4, other_row)
        sim.poke(sub_slot + 0x10BE, 1, 0)
        sim.stubs[S.F_SLOT] = lambda s: sub_slot
        for mark, addr in ((1, U.GATE_OK), (2, U.GATE_NO)):
            words = [0x34190000 | mark, 0x3C1FFFFF, 0x37FFFFF0, 0x03E00008, 0]      # ori t9,zero,mark; ra = fim; jr ra; nop
            sim.load(addr, struct.pack("<5I", *words))
        sim.r[16] = FIGHTER                                                         # s0 (a0 e s0 como na decisao do Ryu)
        sim.r[5] = 0x1234                                                           # a1: o atraso do `j` ja rodou
        sim.call(rec.labels["gate"], [FIGHTER])
        return sim

    def test_gate_lets_a_tiger_shot_out_with_the_cannon_alive_and_refuses_with_a_shot_alive(self):
        shot = self.rec.sp.base + S.OFF["LINES_SHOT"]
        cannon = self.rec.base + U.OFF["LINES_CANNON"]
        for row in (shot, shot + 8, shot + 16):                                    # outro = Tiger Shot (as tres forcas): recusa
            sim = self.run_gate(True, row)
            self.assertEqual(sim.r[25], 2, hex(row))
            self.assertEqual((sim.r[4], sim.r[5]), (FIGHTER, FIGHTER + 0x135C))        # a0 = s0, a1 = contador +0x135C
        sim = self.run_gate(True, cannon)                                          # outro = Tiger Cannon: segue
        self.assertEqual((sim.r[25], sim.r[4]), (1, FIGHTER))
        self.assertEqual(self.run_gate(True, shot + 24).r[25], 1)                  # fora das tres linhas: nao e Shot
        self.assertEqual(self.run_gate(True, shot, other_b3=0x80).r[25], 1)        # bit 7 ligado: como o Ryu
        self.assertEqual(self.run_gate(False, shot).r[25], 1)                      # o outro parado
        self.assertEqual(self.run_gate(True, cannon, sub_slot=0).r[25], 2)         # sem objeto livre: recusa

    def test_the_cannon_without_a_free_ball_does_not_create_one(self):
        sim, log = self.cannon_run(0, slot=0)
        self.assertEqual([e for e in log if e[0] == "NEWOBJ"], [])
        self.assertEqual(sim.rd(S.HEIGHT_HW, 2), 0)                                     # a altura nem foi tocada
        self.assertEqual(sim.rd(FIGHTER + 0x13A0, 4), 0)
        self.assertEqual(len([e for e in log if e[0] == "VOICE"]), 1)                   # a voz e o golpe seguem
        self.assertEqual(sim.rd(FIGHTER + 5, 1), 3)



BALL_LINE = 0x80310000        # linha de parametros do tipo 6 do Ryu (velocidade, vida, registro, raio), so o que a bola na mao le
BALL_LINE_REC, BALL_LINE_LIFE = 29, 0x2C


class BallEngine:
    """O objeto tipo 6 do Shinku-Hado do Ryu (handler 0x8004BB38) e o teste de acerto (0x80121F7C), resumidos ao que a bola na mao usa:
    a cada tique, depois da rotina do Storm: o objeto (init, estagio 1 mao/soltura, estagio 3/4 do acerto com pausa de 3 quadros) e
    o acerto (o adversario esta sempre sobre a bola: acerta toda vez que o bit 1 de +0x10C1 esta ligado)."""

    def __init__(self, slot, owner=FIGHTER, order="obj_then_hit"):
        self.slot, self.owner, self.order = slot, owner, order
        self.hits = []          # (tique, +0x72 no acerto)
        self.hit_state = []     # (tique, +7, +0x10C0, +0x72) no acerto: o que o handler desenha (+7) e o raio de acerto
        self.released = None    # tique da soltura (a rotina do Storm deixa o estagio 1 com +5 = 1 e a velocidade da linha em +0x40)
        self.tick = 0
        self.dead_at = None
        self.flying_hits = []

    def update(self, sim):
        o = self.slot
        if sim.rb(o) == 0:
            return
        st = sim.rb(o + 4)
        if st == 0:                                                   # init (0x8004BD28) e logo o estagio 1
            sim.poke(o + 4, 1, 1)
            sim.poke(o + 5, 1, 0)
            sim.poke(o + 0x10C1, 1, sim.rb(o + 0x10C1) | 1)
            sim.poke(o + 0xA, 2, 8)
            sim.poke(o + 7, 1, 0)                                     # 0x8004BDB0: o init desliga o desenho da esfera 3D
            sim.poke(o + 0x10C0, 1, sim.rb(sim.rd(o + 0x10B8, 4) + 7))   # 0x8004BDE8: o raio da linha
            sim.poke(o + 0x72, 1, sim.rb(sim.rd(o + 0x10B8, 4) + 6))
            sim.poke(o + 8, 2, sim.rd(sim.rd(o + 0x10B8, 4) + 4, 2))
            st = 1
        if self.released is None and sim.rd(o + 0x40, 4):             # a velocidade da linha em +0x40: a rotina do Storm soltou a bola
            self.released = self.tick                                 # (segurando, +0x40 fica 0; um acerto logo apos a soltura so a desloca >> 3)
        if st == 1:
            if sim.rb(o + 5) == 0:
                if sim.rb(self.owner + 0x1512) != 0x13:               # o dono saiu do modo: o objeto acaba
                    sim.poke(o + 4, 1, 6)
                    sim.poke(o + 0x10C1, 1, sim.rb(o + 0x10C1) & 0xFE)
                    self.dead_at = self.tick
            return
        if st == 6:
            sim.poke(o, 4, 0)
            return
        if st == 4:                                                   # estagio 3/4 (0x8004C304)
            if sim.rb(o + 5) == 0:
                n = (sim.rd(o + 0xA, 2) - 1) & 0xFFFF
                sim.poke(o + 0xA, 2, n)
                if n == 0:
                    sim.poke(o + 4, 1, 6)
                    sim.poke(o + 0x10C1, 1, (sim.rb(o + 0x10C1) & 0xFE) | 8)
                    self.dead_at = self.tick
                else:
                    sim.poke(o + 0xC, 2, 3)
                    sim.poke(o + 5, 1, 1)
            else:
                n = (sim.rd(o + 0xC, 2) - 1) & 0xFFFF
                sim.poke(o + 0xC, 2, n)
                if n == 0:                                            # fim da pausa: de volta ao estagio 1 com +5 = 1
                    sim.poke(o + 4, 1, 1)
                    sim.poke(o + 5, 1, 1)
                    sim.poke(o + 0x10C1, 1, sim.rb(o + 0x10C1) | 2)
                    sim.poke(o + 0x72, 1, sim.rb(o + 0x72) + 1)

    def hit(self, sim):
        o = self.slot
        if sim.rb(o) and sim.rb(o + 0x10C1) & 2:                      # a colisao: so com o bit 1; grava +4 = 4, +5 = 0 e desliga o bit
            self.hits.append((self.tick, sim.rb(o + 0x72)))
            self.hit_state.append((self.tick, sim.rb(o + 7), sim.rb(o + 0x10C0), sim.rb(o + 0x72)))
            sim.poke(o + 4, 1, 4)
            sim.poke(o + 5, 1, 0)
            sim.poke(o + 0x10C1, 1, sim.rb(o + 0x10C1) & 0xFD)

    def step(self, sim):
        self.tick += 1
        if self.order == "obj_then_hit":
            self.update(sim)
            self.hit(sim)
        else:
            self.hit(sim)
            self.update(sim)


# --- A bola do Cannon na rotina do Ryu (handler 0x8004B154), na ordem do jogo -----------------------------------------------
class StormBehavior(unittest.TestCase):
    """O Tiger Storm (bloco 3): decisao (`stdecide`) e a sequencia de subestados (`storm`) no simulador MIPS."""

    def setUp(self):
        self.rec = U.Recipe(0, IDS, SUPER_IDS, RECS)
        self.cmd = self.rec.base3 + U.OFF3["SCRATCH3"]

    def sim3(self, fields=None):
        sim = sim_for(self.rec, fields)
        sim.load(self.rec.base3, struct.pack(f"<{len(self.rec.words3)}I", *self.rec.words3))
        sim.poke(0x801D39B9, 1, 4)                                                    # modo de jogo 4..6: os tres socos valem
        return sim

    def run_decide(self, hist=(0, 0x980, 0x980), match=True, fields=None, perm=True, mem=()):
        f = {0x1500: (2, hist[2]), 0x1502: (2, hist[1]), 0x1504: (2, hist[0]), 0x1515: (1, 0x96)}
        f.update(fields or {})
        sim = self.sim3(f)
        for a, n, v in mem:
            sim.poke(a, n, v)
        log = []

        def matcher(s):
            log.append(("match", s.r[5], s.r[6], s.rd(s.r[29] + 0x10, 4)))
            if match:
                s.poke(s.r[7], 1, 2)
                return 0x10000 | 1
            return 0
        sim.stubs[S.F_MATCH] = matcher
        sim.stubs[S.F_PERM] = lambda s: log.append(("perm", s.r[5], s.r[6])) or int(perm)
        sim.stubs[S.F_SETMODE] = lambda s: log.append(("mode", s.r[5])) or 0
        sim.stubs[self.rec.labels["sdecide"]] = lambda s: log.append(("sdecide", s.r[4])) or 0
        sim.poke(self.cmd, 4, 5)                                                      # contador do combinador "sujo"
        sim.poke(FIGHTER + 0x136C, 4, 7)
        sim.poke(FIGHTER + 0x1364, 4, 7)
        sim.call(self.rec.labels["stdecide"], [FIGHTER])
        return sim, log

    def test_three_punches_with_a_full_bar_fire_state_8(self):
        sim, log = self.run_decide()
        self.assertEqual([e[0] for e in log], ["match", "perm", "mode"])
        self.assertEqual(log[0][1:], (self.cmd, self.rec.d + U.RYU_CMD_SHINKU, 8))      # contador do bloco 3, tabela do Shinku-Hado, prioridade 8
        self.assertEqual(log[1][1:], (0x63, 8))                                       # permissao: limiar 0x63, estado 8
        self.assertEqual(log[2], ("mode", 0x13))
        self.assertEqual(sim.rd(FIGHTER + 0x1517, 1), 8)
        self.assertEqual(sim.rd(FIGHTER + 0x1518, 1), 2)                              # a forca do matcher, como o Cyclone
        self.assertEqual([sim.rd(a, 4) for a in (self.cmd, FIGHTER + 0x136C, FIGHTER + 0x1364)], [0, 0, 0])
        self.assertNotIn("sdecide", [e[0] for e in log])                               # nem o Cyclone nem a decisao do Ryu rodam

    def test_one_punch_or_a_missing_condition_falls_through_to_the_cyclone_decision(self):
        cases = {"um soco": dict(hist=(0, 0x100, 0x100)), "dois socos": dict(hist=(0, 0x180, 0x180)),
                 "sem o comando": dict(match=False), "no ar": dict(fields={0x1513: (1, 3)}),
                 "barra baixa": dict(fields={0x1515: (1, 0x95)}), "sem permissao": dict(perm=False),
                 "modo de jogo 3": dict(mem=[(0x801D39B9, 1, 3)]), "modo de jogo 7": dict(mem=[(0x801D39B9, 1, 7)])}
        for name, kw in cases.items():
            sim, log = self.run_decide(**kw)
            self.assertNotIn(("mode", 0x13), log, name)
            self.assertEqual(log[-1], ("sdecide", FIGHTER), name)                       # a0 = lutador
            self.assertEqual(sim.rd(FIGHTER + 0x1517, 1), 0, name)
            self.assertEqual(sim.rd(FIGHTER + 0x136C, 4), 7, name)                      # nenhum contador foi zerado

    def test_the_debug_shortcut_and_the_two_player_flag_bypass_the_bar_and_the_button_test(self):
        sim, log = self.run_decide(fields={0x1515: (1, 10)}, mem=[(0x801D7894, 2, 0x2000)])
        self.assertIn(("mode", 0x13), log)
        sim, log = self.run_decide(hist=(0, 0, 0), fields={0x70: (2, 2)})              # +0x70 & 2: o teste dos socos devolve 1
        self.assertIn(("mode", 0x13), log)
        sim, log = self.run_decide(hist=(0, 0, 0), mem=[(0x801D39B9, 1, 0)])           # modo 0 e sem +0x70 & 2: nao
        self.assertNotIn(("mode", 0x13), log)

    def test_the_three_punch_test_is_the_ex2_xor_of_the_last_three_button_reads(self):
        for hist, ok in (((0, 0x980, 0), True), ((0x980, 0, 0), True), ((0, 0x900, 0x900), False), ((0x100, 0x880, 0), True),
                         ((0x100, 0x100, 0x100), False), ((0xFFFF, 0, 0), True), ((0x680, 0x680, 0x680), False)):
            _sim, log = self.run_decide(hist=hist)
            self.assertEqual(("mode", 0x13) in log, ok, [hex(h) for h in hist])

    def test_stdecide_keeps_the_stack_and_saved_registers(self):
        sim, _log = self.run_decide()
        sim2 = self.sim3()
        for r in (16, 17, 18, 19, 30):
            sim2.r[r] = 0x1000 + r
        sim2.stubs[S.F_MATCH] = lambda s: 0
        sim2.stubs[self.rec.labels["sdecide"]] = lambda s: 0
        sim2.call(self.rec.labels["stdecide"], [FIGHTER], sp=0x801FF000)
        self.assertEqual([sim2.r[r] for r in (16, 17, 18, 19, 30)], [0x1000 + r for r in (16, 17, 18, 19, 30)])
        self.assertEqual(sim2.r[29], 0x801FF000)
        sim3 = self.sim3({0x1515: (1, 0x96)})                                         # e a rotina inteira, no meio do caminho
        sim3.stubs.update({a: (lambda s: 0) for a in (S.F_ANIM, S.F_ADV, S.F_TURN, S.F_ZERO, S.F_POS, S.F_FACE, S.F_VOICE, S.F_VEL)})
        for r in (16, 17, 18, 19, 30):
            sim3.r[r] = 0x2000 + r
        sim3.call(self.rec.labels["storm"], [FIGHTER], sp=0x801FF000)
        self.assertEqual([sim3.r[r] for r in (16, 17, 18, 19, 30)], [0x2000 + r for r in (16, 17, 18, 19, 30)])
        self.assertEqual(sim3.r[29], 0x801FF000)

    def storm_run(self, ticks=400, bar=0x96, opp_alive=True, game=1, mode=1, slot=0x80300000, hits_obj=None, engine=None, on_tick=None):
        rec = self.rec
        sim = self.sim3({0x1517: (1, 8), 0x1519: (1, 0), 0x1515: (1, bar), 0x1512: (1, 0x13), 0x13A0: (4, 0)})
        sim.load(BALL_LINE, struct.pack("<IHBB", 0x7A0, BALL_LINE_LIFE, BALL_LINE_REC, 0x20))
        sim.poke(OTHER + 0x1514, 1, 0 if opp_alive else 0xFF)
        sim.poke(0x801D39C4, 2, game)
        sim.poke(0x801D39B9, 1, mode)
        log = []
        state = {"frame": 0, "anim": 0}

        def stub(name):
            def f(s):
                log.append((name, s.r[4], s.r[5], s.r[6], s.r[7], state["frame"], sim.rb(FIGHTER + 5)))
                if name == "ANIM":
                    state["frame"], state["anim"] = 0, s.r[5]
                    s.poke(FIGHTER + 0x1DA, 2, 0)
                    s.poke(FIGHTER + 0x1D5, 1, 0)
                if name == "ADV":
                    state["frame"] += 1
                    s.poke(FIGHTER + 0x1DA, 2, state["frame"])
                    if state["frame"] >= 0x70:
                        s.poke(FIGHTER + 0x1D5, 1, 1)
                if name == "FLASH":                                               # o efeito tipo 8 do alpha debita 50 (+= 0xCE) ao ser criado
                    s.poke(FIGHTER + 0x1515, 1, (s.rb(FIGHTER + 0x1515) + 0xCE) & 0xFF)
                    return 0x80320000
                if name == "NEWOBJ":                                              # o que 0x8014E3C4 deixa no objeto novo
                    s.poke(s.r[4] + 0x10BF, 1, s.r[7])
                    s.poke(s.r[4], 1, 1)
                    s.poke(s.r[4] + 4, 1, 0)
                    s.poke(s.r[4] + 0x10B4, 4, s.r[5])
                    s.poke(s.r[4] + 0x10B8, 4, BALL_LINE)
                return 0
            return f
        names = {S.F_ANIM: "ANIM", S.F_ADV: "ADV", S.F_TURN: "TURN", S.F_ZERO: "ZERO", S.F_POS: "POS", S.F_VOICE: "VOICE",
                 S.F_POSTURE: "POSTURE", S.F_NEWOBJ: "NEWOBJ", S.F_FACE: "FACE", U.F_FLASH: "FLASH", S.F_VEL: "VEL"}
        for a, n in names.items():
            sim.stubs[a] = stub(n)
        sim.stubs[S.F_SLOT] = lambda s: log.append(("SLOT", s.r[4], 0, 0, 0, state["frame"], sim.rb(FIGHTER + 5))) or slot
        entry = rec.labels["storm"]
        bars = []
        for t in range(ticks):
            sim.call(entry, [FIGHTER])
            bars.append(sim.rb(FIGHTER + 0x1515))
            if engine is not None:
                engine.step(sim)
            if on_tick is not None:
                on_tick(t, sim, state)
        return sim, log, bars

    def test_the_sequence_walks_the_ex2_substates_with_the_ex2_frames_voices_and_animations(self):
        sim, log, _bars = self.storm_run()
        anims = [(e[2], e[5]) for e in log if e[0] == "ANIM"]
        self.assertEqual([a for a, _f in anims], [SUPER_IDS["ANIM_STORM"], SUPER_IDS["ANIM_STORM_END"]])
        voices = [(e[3], e[5], e[6]) for e in log if e[0] == "VOICE"]                  # (indice, quadro, subestado)
        self.assertEqual([v[0] for v in voices], [3, 0xA, 9, 0xB, 8])                    # as vozes do EX2, na ordem
        self.assertEqual([v[1] for v in voices[:4]], [0, 12, 0x28, 0x4F])                # quadros 0 (init), 12, 40 e 79
        self.assertEqual([v[2] for v in voices], [1, 2, 3, 4, 6])                        # o subestado ja somado: 0->1 ... (o 8 no 5->6)
        self.assertEqual(sim.rb(FIGHTER + 5), 7)

    def test_the_storm_pays_the_bar_100_with_floor_then_the_flash_takes_the_last_fifty(self):
        for bar, want in ((150, 0), (200, 50), (255, 105)):
            _sim, log, bars = self.storm_run(bar=bar)
            self.assertEqual(bars[-1], want, bar)
            self.assertEqual(len([e for e in log if e[0] == "FLASH"]), 1)
            flash = [e for e in log if e[0] == "FLASH"][0]
            self.assertEqual(flash[5], 5)                                                 # no quadro 5, como o EX2
        # modo 5 (treino): nenhuma conta de barra do codigo (o efeito tipo 8 e do jogo), sem adversario ou sem o flag de partida idem
        _sim, _log, bars = self.storm_run(bar=150, mode=5)
        self.assertEqual(bars[-1], (150 + 0xCE) & 0xFF)
        _sim, _log, bars = self.storm_run(bar=150, game=0)
        self.assertEqual(bars[-1], (150 + 0xCE) & 0xFF)
        _sim, _log, bars = self.storm_run(bar=150, opp_alive=False)
        self.assertEqual(bars[-1], (150 + 0xCE) & 0xFF)

    def test_the_ball_is_made_at_the_start_of_the_final_in_the_hand_and_released_at_the_fire_frame(self):
        for order in ("obj_then_hit", "hit_then_obj"):
            eng = BallEngine(0x80300000, order=order)
            seen = {}

            def watch(t, sim, state, seen=seen):
                if state["frame"] == U.STORM_FIRE - 1 and sim.rb(FIGHTER + 5) == 6 and "before" not in seen:
                    seen["before"] = (sim.rd(FIGHTER + 0x13A0, 4), sim.rb(0x80300000 + 4), sim.rb(0x80300000 + 5))
            sim, log, _bars = self.storm_run(engine=eng, on_tick=watch)
            news = [e for e in log if e[0] == "NEWOBJ"]
            self.assertEqual(len(news), 1, order)                                         # um so objeto, nunca um segundo no STORM_FIRE
            self.assertEqual((news[0][1], news[0][2], news[0][3], news[0][4]), (0x80300000, FIGHTER, 6, 0), order)  # (slot, dono, tipo 6, forca 0)
            self.assertEqual((news[0][5], news[0][6]), (0, 6), order)                      # no inicio da 0x352: quadro 0, subestado 5 -> 6
            self.assertEqual(seen["before"][0], 0, order)                                  # ate o fim: sem o sinal de soltar (segue a mao)
            self.assertIn(seen["before"][1:], ((1, 0), (4, 0), (4, 1), (1, 1)), order)     # mao (1, 0) ou no meio de um acerto (4, x), nunca voando
            self.assertEqual(sim.rb(0x80300000 + 3), 0, order)                             # linha de sprite 0, como o Shinku-Hado
            self.assertIsNotNone(eng.released, order)
            held = [h for h in eng.hits if h[0] < eng.released]
            self.assertGreaterEqual(len(held), 8, (order, eng.hits))                       # ~10 acertos enquanto segura (um a cada 5 quadros)
            self.assertLessEqual({r for _t, r in held}, {RECS[1], RECS[1] + 1}, (order, held))   # so o par de segurar (nunca o 29 do Ryu)
            self.assertIn(RECS[1], {r for _t, r in held}, order)
            self.assertTrue(eng.dead_at is None or eng.dead_at > eng.released, order)         # a bola nao morreu enquanto segurava
            self.assertEqual(sim.rd(FIGHTER + 0x13A0, 4), 0, order)                        # a soltura nao usa o sinal do dono (teleportaria a bola)
            # enquanto segura: o handler so desenha a esfera 3D com +7 != 0 e a bola cresce de 0x20 ate STORM_HOLD_RADIUS
            sizes = [s[2] for s in eng.hit_state if s[0] < eng.released]
            self.assertTrue(all(s[1] == 1 for s in eng.hit_state if s[0] < eng.released), (order, eng.hit_state))
            self.assertEqual((sizes, set(sizes[3:])), (sorted(sizes), {U.STORM_HOLD_RADIUS}), order)
            # no voo: o tamanho e a velocidade do EX2, +7 continua 1 e o quadro do sprite e 0
            self.assertTrue(all(s[1] == 1 and s[2] == U.STORM_FLY_RADIUS for s in eng.hit_state if s[0] >= eng.released), (order, eng.hit_state))
            self.assertEqual(sim.rd(0x80300000 + 0x40, 4), U.STORM_FLY_SPEED, order)
            self.assertEqual(sim.rd(0x80300000 + 0xB6, 2), 0, order)
            flight = [h for h in eng.hits if h[0] >= eng.released]
            self.assertEqual(flight[0][1], BALL_LINE_REC, order)                           # o voo parte do registro da linha (o do Ryu) ...
            self.assertEqual([r for _t, r in flight], list(range(BALL_LINE_REC, BALL_LINE_REC + len(flight))), order)  # ... e sobe a cada acerto
            self.assertEqual(len(flight), U.STORM_HITS, order)                             # 6 acertos fixos
            self.assertEqual(sim.rd(self.cmd + U.SCRATCH3_FIELDS["S3_OBJ"], 4), 0, order)  # e esquecido
            self.assertEqual(len([e for e in log if e[0] == "SLOT"]), 1, order)

    def test_the_hold_keeps_the_ball_alive_in_the_hand_and_the_release_sets_the_final_hits_and_life(self):
        eng = BallEngine(0x80300000)
        snap = {}

        def watch(t, sim, state):
            if eng.released is not None and "after" not in snap:
                snap["after"] = {f: sim.rd(0x80300000 + o, n) for f, (o, n) in
                                 {"stage": (4, 1), "sub": (5, 1), "hits": (0xA, 2), "life": (8, 2), "rec": (0x72, 1)}.items()}
            if state["frame"] == U.STORM_FIRE - 1 and sim.rb(FIGHTER + 5) == 6 and "pre" not in snap:
                snap["pre"] = sim.rd(0x80300000 + 0xA, 2)
        sim, _log, _bars = self.storm_run(engine=eng, on_tick=watch)
        self.assertGreaterEqual(snap["pre"], 1)                                           # nunca zerou (o acerto desconta 1)
        self.assertLessEqual(snap["pre"], U.STORM_HOLD_LIFE)
        self.assertIn(snap["after"]["stage"], (1, 4))                                     # soltou (voa) e pode ja ter acertado
        self.assertEqual(snap["after"]["life"], BALL_LINE_LIFE)

    def test_the_release_is_forced_even_if_the_ball_is_in_the_middle_of_a_hit_pause(self):
        for order in ("obj_then_hit", "hit_then_obj"):
            eng = BallEngine(0x80300000, order=order)
            self.storm_run(engine=eng)
            self.assertIsNotNone(eng.released, order)
        # soltar com a bola em plena pausa (+4 = 4, +5 = 1): o codigo volta o estagio a 1 com +5 = 0 e o ramo de soltura roda
        eng = BallEngine(0x80300000)

        def force_pause(t, sim, state):
            if state["frame"] == U.STORM_FIRE - 1 and sim.rb(FIGHTER + 5) == 6:
                sim.poke(0x80300000 + 4, 1, 4)
                sim.poke(0x80300000 + 5, 1, 1)
                sim.poke(0x80300000 + 0xC, 2, 2)
        sim, _log, _bars = self.storm_run(engine=eng, on_tick=force_pause)
        self.assertIsNotNone(eng.released)
        self.assertEqual(sim.rd(FIGHTER + 0x13A0, 4), 0)                                   # sem o sinal: a soltura e da propria rotina
        self.assertEqual(sim.rb(0x80300000 + 7), 1)

    BONES = {U.BONE_HAND_A: (100, -300, -40), U.BONE_HAND_B: (141, -340, 20), U.BONE_CHEST: (90, -420, 6)}

    def bones(self, sim, t=0):
        """Os ossos 7, 11 e 3 do Sagat (s32 x, y, z), andando com o tempo para que uma bola parada apareca."""
        for off, p in self.BONES.items():
            for k, v in enumerate(p):
                sim.poke(FIGHTER + off + 4 * k, 4, (v + t * (k + 1)) & 0xFFFFFFFF)

    def test_the_held_ball_is_between_the_hands_in_every_frame_even_during_the_hit_pause(self):
        """O defeito de 2026-12-27: a cada acerto a bola parava e a mao subia sem ela (uma magia no chao e outra no alto)."""
        eng = BallEngine(0x80300000)
        seen, prev = [], {}

        def tick(t, sim, state):
            o = 0x80300000
            if prev and sim.rb(FIGHTER + 5) == 6 and eng.released is None and prev["live"]:
                got = [sim.rd(o + k, 2) for k in (0x12, 0x16, 0x1A)]
                seen.append((prev["stage"], got == [v & 0xFFFF for v in prev["mid"]]))
            self.bones(sim, t)
            a, b = self.BONES[U.BONE_HAND_A], self.BONES[U.BONE_HAND_B]
            prev.update(mid=[(x + y + 2 * t * (k + 1)) >> 1 for k, (x, y) in enumerate(zip(a, b))], stage=sim.rb(o + 4),
                        live=sim.rb(o + 4) in (1, 2, 3, 4))
        self.storm_run(engine=eng, on_tick=tick)
        self.assertTrue(seen and all(ok for _s, ok in seen), seen)
        self.assertEqual({s for s, _ok in seen}, {1, 4})                                  # nos voos parados e nas pausas de acerto

    def test_the_release_starts_the_flight_ahead_of_the_chest_at_the_hands_height_like_the_ex2(self):
        for vx, vz in ((-0x1A0000, 0), (0x1A0000, 0), (-0x120000, 0x90000)):
            eng = BallEngine(0x80300000)
            snap = {}

            def tick(t, sim, state, snap=snap, eng=eng):
                self.bones(sim)
                sim.poke(0x80300000 + 0x28, 4, vx & 0xFFFFFFFF)                             # o que o F_VEL (stub) deixaria
                sim.poke(0x80300000 + 0x30, 4, vz & 0xFFFFFFFF)
                if eng.released is not None and not snap:
                    snap.update({k: sim.rd(0x80300000 + o, n) for k, (o, n) in
                                 {"x": (0x10, 4), "y": (0x16, 2), "z": (0x18, 4), "speed": (0x40, 4), "r": (0x10C0, 1)}.items()})
            self.storm_run(engine=eng, on_tick=tick)
            cx, _cy, cz = self.BONES[U.BONE_CHEST]
            self.assertEqual(snap["x"], ((cx << 16) - 11 * vx) & 0xFFFFFFFF)                 # a posicao anda contra o sinal de +0x28
            self.assertEqual(snap["z"], ((cz << 16) - 11 * vz) & 0xFFFFFFFF)
            self.assertEqual(snap["y"], self.BONES[U.BONE_HAND_A][1] & 0xFFFF)
            self.assertEqual((snap["speed"], snap["r"]), (U.STORM_FLY_SPEED, U.STORM_FLY_RADIUS))

    def held_opponent(self, x, y=-200, mode=0x1C, react=0x18):
        """[(quadro, x, y, vy)] do adversario, que so a rotina do Storm move aqui; a bola fica em x = 120."""
        rows = []

        def tick(t, sim, state):
            self.bones(sim)
            sim.poke(FIGHTER + 0x68, 4, OTHER)
            sim.poke(OTHER + 0x1512, 1, mode)
            sim.poke(OTHER + 0x1517, 1, react)
            if sim.rb(FIGHTER + 5) != 6:
                sim.poke(OTHER + 0x12, 2, x & 0xFFFF)
                sim.poke(OTHER + 0x16, 2, y & 0xFFFF)
                sim.poke(OTHER + 0x2C, 4, 0x180000)
            else:
                s = lambda v: v - 0x10000 if v & 0x8000 else v
                rows.append((state["frame"], s(sim.rd(OTHER + 0x12, 2)), s(sim.rd(OTHER + 0x16, 2)), sim.rd(OTHER + 0x2C, 4)))
        self.storm_run(ticks=300, engine=BallEngine(0x80300000), on_tick=tick)
        return rows

    def test_the_held_opponent_stays_within_reach_and_then_waits_at_the_height_of_the_flying_ball(self):
        for x, want in ((900, 120 + U.STORM_HOLD_DIST), (-900, 120 - U.STORM_HOLD_DIST), (300, 300), (-60, -60)):
            rows = self.held_opponent(x)
            self.assertEqual({r[1] for r in rows if 12 < r[0] < U.STORM_HOLD_END}, {want}, x)
            self.assertEqual({r[2] for r in rows if r[0] < U.STORM_HOLD_END}, {-200})       # a altura e a dos acertos ate o fim deles
            ys = [r[2] for r in rows if r[0] > U.STORM_HOLD_END + 2]
            self.assertEqual(ys, sorted(ys))                                               # so desce, sem saltos
            self.assertTrue(U.STORM_FLY_Y - 40 <= ys[-1] <= U.STORM_FLY_Y, ys)
            self.assertLessEqual(max(b - a for a, b in zip(ys, ys[1:])), 16)
            self.assertEqual(rows[-1][3], 0)

    def test_an_opponent_that_is_not_held_is_never_moved(self):
        for kw in (dict(mode=0x1B), dict(mode=0), dict(react=0x0A, x=300), dict(y=0, x=300)):
            rows = self.held_opponent(**{"x": 900, **kw})
            self.assertEqual({(r[1], r[2]) for r in rows}, {(kw.get("x", 900), kw.get("y", -200))}, kw)

    def test_the_charge_runs_slower_until_the_last_hit_and_then_at_full_speed(self):
        frames = []
        self.storm_run(on_tick=lambda t, sim, state: frames.append(state["frame"]) if sim.rb(FIGHTER + 5) == 6 else None)
        slow = [f for f in frames if f < U.STORM_SLOW_END]
        self.assertAlmostEqual(len(slow), U.STORM_SLOW_END * 8 / U.STORM_SLOW, delta=2)
        fast = [f for f in frames if f >= U.STORM_SLOW_END]
        self.assertEqual(fast, list(range(fast[0], fast[0] + len(fast))))

    def test_the_hand_does_not_hit_while_it_winds_up_behind_the_body(self):
        eng = BallEngine(0x80300000)
        marks = {}
        self.storm_run(engine=eng, on_tick=lambda t, sim, state: marks.setdefault(eng.tick, (state["frame"], sim.rb(FIGHTER + 5))))
        late = [t for t, _r in eng.hits if t < eng.released and marks[t][1] == 6 and marks[t][0] > U.STORM_HOLD_END + 1]
        self.assertEqual(late, [])

    def test_a_ball_in_the_fade_or_end_stage_is_left_alone_by_the_hold(self):
        for stage in (5, 6):
            def fade(t, sim, state, stage=stage):
                if state["frame"] == 20 and sim.rb(FIGHTER + 5) == 6:
                    o = 0x80300000
                    sim.poke(o + 4, 1, stage)
                    sim.poke(o + 7, 1, 0)
                    sim.poke(o + 0x10C0, 1, 0x1C)
            sim, _log, _bars = self.storm_run(on_tick=fade)
            self.assertEqual((sim.rb(0x80300000 + 7), sim.rb(0x80300000 + 0x10C0)), (0, 0x1C), stage)   # nem +7 nem o raio

    def test_a_ball_that_is_gone_or_belongs_to_someone_else_is_forgotten_without_touching_it(self):
        for kind in ("dead", "other_owner"):
            def spoil(t, sim, state, kind=kind):
                if state["frame"] == 20 and sim.rb(FIGHTER + 5) == 6:
                    o = 0x80300000
                    sim.poke(o, 1, 0 if kind == "dead" else 1)
                    sim.poke(o + 4, 1, 1)
                    sim.poke(o + 5, 1, 1)
                    sim.poke(o + 0x10B4, 4, FIGHTER if kind == "dead" else OTHER)
                    sim.poke(o + 0xA, 2, 0x77)
                    sim.poke(o + 0x72, 1, 0x55)
            sim, _log, _bars = self.storm_run(on_tick=spoil)
            self.assertEqual(sim.rd(0x80300000 + 0xA, 2), 0x77, kind)                     # nao regravou nada
            self.assertEqual(sim.rb(0x80300000 + 0x72), 0x55, kind)
            self.assertEqual(sim.rb(0x80300000 + 5), 1, kind)
            self.assertEqual(sim.rd(self.cmd + U.SCRATCH3_FIELDS["S3_OBJ"], 4), 0, kind)  # esquecida
            self.assertEqual(sim.rd(FIGHTER + 0x13A0, 4), 0, kind)                         # e nao ha soltura

    def test_while_the_object_is_not_initialised_the_hold_writes_nothing_and_the_move_ends_it(self):
        # sem o motor do objeto o init nunca roda (+4 = 0): nada de +0xA, +0x72 nem bit de acerto, e a soltura espera; ao fim a bola
        # que nunca foi solta e encerrada (estagio 6)
        sim, _log, _bars = self.storm_run(ticks=400)
        self.assertEqual(sim.rb(0x80300000 + 4), 6)
        self.assertEqual(sim.rd(0x80300000 + 0xA, 2), 0)
        self.assertEqual(sim.rb(0x80300000 + 0x72), 0)
        self.assertEqual(sim.rb(0x80300000 + 0x10C1), 0)
        self.assertEqual(sim.rd(FIGHTER + 0x13A0, 4), 0)
        self.assertEqual(sim.rb(FIGHTER + 5), 7)                                           # e o golpe termina assim mesmo

    def test_a_ball_never_released_is_ended_when_the_move_leaves_the_final(self):
        # sem o motor do objeto nem o init nem a soltura rodam; com o init feito a mao, a soltura nao e esperada (o quadro passa) e
        # uma bola que sobrou (sem chegar ao STORM_FIRE) e encerrada: estagio 6 e bit 0 desligado
        sim = self.sim3({0x1517: (1, 8), 0x1512: (1, 0x13)})
        sim.stubs[S.F_ADV] = lambda s: 0
        sim.stubs[S.F_POSTURE] = lambda s: 0
        sim.poke(self.cmd + U.SCRATCH3_FIELDS["S3_OBJ"], 4, 0x80300000)
        sim.poke(0x80300000, 1, 1)
        sim.poke(0x80300000 + 0x10B4, 4, FIGHTER)
        sim.poke(0x80300000 + 4, 1, 1)
        sim.poke(0x80300000 + 0x10C1, 1, 0x07)
        sim.poke(FIGHTER + 5, 1, 7)
        sim.call(self.rec.labels["storm"], [FIGHTER], sp=0x801FF000)
        self.assertEqual(sim.rb(0x80300000 + 4), 6)
        self.assertEqual(sim.rb(0x80300000 + 0x10C1), 0x06)
        self.assertEqual(sim.rd(self.cmd + U.SCRATCH3_FIELDS["S3_OBJ"], 4), 0)
        # de outro dono: so esquece
        sim = self.sim3({0x1517: (1, 8)})
        sim.stubs[S.F_ADV] = lambda s: 0
        sim.stubs[S.F_POSTURE] = lambda s: 0
        sim.poke(self.cmd + U.SCRATCH3_FIELDS["S3_OBJ"], 4, 0x80300000)
        sim.poke(0x80300000, 1, 1)
        sim.poke(0x80300000 + 0x10B4, 4, OTHER)
        sim.poke(0x80300000 + 4, 1, 1)
        sim.poke(FIGHTER + 5, 1, 7)
        sim.call(self.rec.labels["storm"], [FIGHTER], sp=0x801FF000)
        self.assertEqual(sim.rb(0x80300000 + 4), 1)
        self.assertEqual(sim.rd(self.cmd + U.SCRATCH3_FIELDS["S3_OBJ"], 4), 0)

    def test_the_start_of_a_new_storm_forgets_a_ball_left_by_an_interrupted_one(self):
        sim = self.sim3({0x1517: (1, 8)})
        for a in (S.F_ANIM, S.F_ADV, S.F_TURN, S.F_ZERO, S.F_POS, S.F_VOICE, S.F_FACE):
            sim.stubs[a] = lambda s: 0
        sim.poke(self.cmd + U.SCRATCH3_FIELDS["S3_OBJ"], 4, 0x80300000)
        sim.poke(FIGHTER + 5, 1, 0)                                                    # subestado 0 (o inicio do golpe)
        sim.call(self.rec.labels["storm"], [FIGHTER], sp=0x801FF000)
        self.assertEqual(sim.rd(self.cmd + U.SCRATCH3_FIELDS["S3_OBJ"], 4), 0)

    def test_without_a_free_object_no_projectile_is_made_and_the_move_still_ends(self):
        sim, log, _bars = self.storm_run(slot=0)
        self.assertEqual([e for e in log if e[0] == "NEWOBJ"], [])
        self.assertEqual(sim.rb(FIGHTER + 5), 7)

    def test_the_sequence_ends_with_the_posture_when_the_animation_ends(self):
        sim, log, _bars = self.storm_run(ticks=400)
        self.assertGreaterEqual(len([e for e in log if e[0] == "POSTURE"]), 1)
        first = [e for e in log if e[0] == "POSTURE"][0]
        self.assertEqual(first[6], 7)                                                  # so no subestado 7 (a animacao do final acabou)

    def pull_run(self, opp_x, opp_y, opp=OTHER, sagat_x=2300):
        """Roda o Storm com o adversario em (opp_x, opp_y) regravados a cada quadro fora da janela; devolve [(subestado, quadro, x)]."""
        seen = []

        def tick(t, sim, state):
            sim.poke(FIGHTER + 0x10, 4, (sagat_x & 0xFFFF) << 16)
            sim.poke(FIGHTER + 0x68, 4, opp)
            sim.poke(OTHER + 0x16, 2, opp_y & 0xFFFF)
            if t == 0:                                                                  # antes do 2o tique (o 1o so faz o subestado 0/1)
                sim.poke(OTHER + 0x10, 4, (opp_x & 0xFFFF) << 16)
            x = sim.rd(OTHER + 0x12, 2)
            seen.append((sim.rb(FIGHTER + 5), state["frame"], x - 0x10000 if x & 0x8000 else x))
        self.storm_run(ticks=300, on_tick=tick)
        return seen

    def test_the_launched_opponent_is_pulled_to_the_pull_distance_only_between_the_second_and_third_kicks(self):
        d = U.STORM_PULL_DIST
        for opp_x, want in ((2700, 2300 + d), (1800, 2300 - d)):                      # a direita e a esquerda do Sagat
            seen = self.pull_run(opp_x, -300)
            before = [x for sub, fr, x in seen if fr < U.STORM_PULL_FROM - 1 and sub <= 3 and fr > 0]
            # o teste do quadro roda antes do F_ADV do tique; o registro aqui e o quadro depois dele (+1)
            inside = [x for sub, fr, x in seen if sub in (3, 4) and U.STORM_PULL_FROM < fr <= U.STORM_PULL_TO]
            self.assertTrue(before and all(x == opp_x for x in before), (opp_x, before[:5]))
            self.assertTrue(inside and all(x == want for x in inside), (opp_x, inside[:5]))
            self.assertEqual(seen[-1][2], want)                                            # depois da janela nada mais o move
        # no chao (abaixo de STORM_PULL_Y) ou sem adversario: nunca e movido
        for kw in (dict(opp_y=0), dict(opp_y=U.STORM_PULL_Y), dict(opp_y=-300, opp=0)):
            seen = self.pull_run(2700, **kw)
            self.assertTrue(all(x == 2700 for _s, fr, x in seen[1:]), kw)

    def test_only_the_storm_flag_and_level_bytes_are_written_to_the_fighter(self):
        sim, _log, _bars = self.storm_run()
        offs = {e[1] for e in sim.events if e[0] == "st"}
        self.assertLessEqual(offs, {0x5, 0x70, 0x71, 0x12, 0x13, 0x1A, 0x1B, 0x1513, 0x1515, 0x1516, 0x1519, 0x151A, 0x151C, 0x13A0, 0x13A1,
                                    0x13A2, 0x13A3, 0x1DA, 0x1DB, 0x1D5})
        self.assertEqual(sim.rb(FIGHTER + 0x1516), 3)                                  # a cor do flash: vermelho, a do nivel 3


class StormPure(unittest.TestCase):
    def test_block_three_layout_data_and_routines(self):
        for side in (0, 1):
            rec = U.Recipe(side, IDS, SUPER_IDS, RECS)
            d = side * U.SIDE_DELTA
            self.assertEqual(rec.base3, 0x80045480 + d)
            self.assertEqual(rec.base3 % 16, 0)
            self.assertEqual(rec.words3[:U.DATA3_BYTES // 4], [0] * (U.DATA3_BYTES // 4))
            self.assertEqual(U.SCRATCH3_FIELDS["S3_CMD"], 0)                               # o combinador recebe o ponteiro do offset 0
            a, b = rec.ranges["stdecide"]
            self.assertEqual(a, rec.base3 + U.DATA3_BYTES)
            self.assertEqual(rec.ranges["storm"][0], b)
            self.assertEqual(rec.ranges["storm"][1], rec.end3)
            self.assertLessEqual(rec.end3, U.AREA3_END + d)
            self.assertGreater(U.AREA3_END + d - rec.end3, 0xC00)                         # sobra o grosso da faixa
            self.assertEqual(U.static_problems(rec), [])
        self.assertEqual(U.AREA3_END, U.DEAD_LO)                                           # a faixa termina onde comeca a area morta do Evil

    def test_the_storm_calls_only_known_functions_and_uses_the_ids_and_voices(self):
        rec = U.Recipe(0, IDS, SUPER_IDS, RECS)
        calls = {S.branch_target(w, 0x80000000) for w in rec.routine_words("storm") if w >> 26 == 3}
        self.assertEqual(calls, {S.F_TURN, S.F_ZERO, S.F_POS, S.F_ANIM, S.F_VOICE, S.F_FACE, S.F_ADV, U.F_FLASH, S.F_SLOT,
                                 S.F_NEWOBJ, S.F_POSTURE, S.F_VEL, rec.labels["gb_pay"]})
        self.assertEqual({S.branch_target(w, 0x80000000) for w in rec.routine_words("stdecide") if w >> 26 == 3},
                         {S.F_MATCH, S.F_PERM, S.F_SETMODE, rec.labels["sdecide"]})
        code = rec.routine_words("storm")
        for name in ("ANIM_STORM", "ANIM_STORM_END"):
            self.assertTrue(any(w >> 26 == 9 and (w & 0xFFFF) == SUPER_IDS[name] and (w >> 21 & 31) == 0 for w in code), name)
        for idx in U.STORM_VOICES.values():
            self.assertTrue(any(w >> 26 == 9 and (w & 0xFFFF) == idx and (w >> 16 & 31) == 6 for w in code), idx)   # addiu a2,zero,indice
        self.assertEqual(U.STORM_HITS, 6)
        self.assertTrue(any(w >> 26 == 9 and (w & 0xFFFF) == U.STORM_HITS and (w >> 21 & 31) == 0 for w in code))
        # o rascunho e o contador so do bloco 3: nenhum acesso ao vetor do motor alem do +0x13A0 do final
        offs = {w & 0xFFFF for w in code if w >> 26 in (0x20, 0x21, 0x23, 0x24, 0x25, 0x28, 0x29, 0x2B)}
        self.assertEqual({o for o in offs if U.VECTOR_RANGE[0] <= o < U.VECTOR_RANGE[1]}, {0x13A0})

    def test_the_handler_area_guard_by_hash_accepts_the_stock_and_the_new_head_and_refuses_anything_else(self):
        for side in (0, 1):
            d = side * U.SIDE_DELTA
            stock = [(0x7F4A7C15 * (k + 3)) & 0xFFFFFFFF for k in range((U.AREA3_END - U.AREA3) // 4)]
            self.assertEqual(len(stock), 1511)
            rec = U.Recipe(side, IDS, SUPER_IDS, RECS, None, stock)

            def image():
                _rec, mem, _span = stock_image(side)
                for k, w in enumerate(stock):
                    mem.w32(U.AREA3 + d + 4 * k, w)
                return mem
            mem = image()
            rec.apply(mem)
            self.assertEqual([mem.r32(rec.base3 + 4 * k) for k in range(len(rec.words3))], rec.words3)
            self.assertEqual(mem.r32(rec.end3), stock[len(rec.words3)])                       # a cauda continua a original
            rec.apply(mem)                                                                  # de novo: o trecho ja e o novo
            for k in (2, rec.area3_head - 1):                                              # trecho do bloco estranho: recusa e nada e gravado
                mem = image()
                mem.w32(U.AREA3 + d + 4 * k, 0xDEADBEEF)
                with self.assertRaises(ValueError):
                    rec.apply(mem)
                self.assertEqual(mem.r32(rec.base), 0xA5A5A5A5)
            for k in (rec.area3_head, len(stock) - 1):                                     # cauda estranha: recusa mesmo com o trecho novo
                mem = image()
                rec.apply(mem)
                mem.w32(U.AREA3 + d + 4 * k, 0xDEADBEEF)
                with self.assertRaises(ValueError):
                    rec.apply(mem)


def ball_timeline(files, side, low, ticks=30):
    """Roda `thunk_*` (dono) e o handler da bola do overlay de `side`, nesta ordem a cada quadro. Devolve {"born", "release",
    "launch", "draws": [(quadro, y, +0xAE, +5)], "speed", "life", "record"}."""
    sp_ids, _sp_recs = S.special_inputs(files["ryu_pac"], files["sag_pac"])
    super_ids, recs = U.super_inputs(files["ryu_pac"], files["sag_pac"])
    rec = U.Recipe(side, sp_ids, super_ids, recs)
    d = rec.d
    mem = TR.stock_mem(side, files)
    rec.sp.apply(mem)
    rec.apply(mem)
    sim = mips_sim.SimFull()
    sim.load(U.OVL_BASE[side], mem.read(U.OVL_BASE[side], U.PAC_BASE[side] - U.OVL_BASE[side]))
    for off, (n, v) in {0x68: (4, OTHER), 0x1513: (1, 0), 0x1514: (1, 0), 0x1515: (1, 60), 0x70: (2, side),
                        0x1518: (1, 0), 0x1519: (1, 0), 0x1517: (1, 7 if low else 5), 0x1512: (1, 0x13),
                        0x16: (2, TS.OWNER_Y)}.items():
        sim.poke(FIGHTER + off, n, v)
    sim.poke(0x801D3518, 2, 0x2000)
    st = {"frame": 0, "tick": 0, "born": None}
    draws = []

    def adv(s):
        st["frame"] += 1
        s.poke(FIGHTER + 0x1DA, 2, st["frame"])
        return 0

    def anim(s):
        st["frame"] = 0
        s.poke(FIGHTER + 0x1DA, 2, 0)
        return 0

    def newobj(s):
        b, o, kind, force = s.r[4:8]
        for off, n, v in ((0, 1, 2), (4, 4, 0), (2, 1, kind), (0x10BF, 1, force), (0x10B4, 4, o), (0xB0, 2, 0),
                          (0xAE, 2, 0), (0xAC, 2, 0), (0x10C1, 1, 0)):
            s.poke(b + off, n, v)
        for off in (0x12, 0x16, 0x1A, 0x70):
            s.poke(b + off, 2, s.rd(o + off, 2))
        st["born"] = st["tick"]
        return 0

    def draw(s):
        a = s.r[4]
        draws.append((st["tick"], mips_sim.s16(s.rd(a + 0x16, 2)), mips_sim.s16(s.rd(a + 0xAE, 2)), s.rd(a + 5, 1)))
        return 0
    for a in TS.BALL_STUBS_ZERO:
        sim.stubs[a] = lambda s: 0
    sim.stubs.update({S.F_ADV: adv, S.F_ANIM: anim, S.F_NEWOBJ: newobj, S.F_SLOT: lambda s: TS.BALL, TS.BALL_DRAW: draw,
                      U.F_FLASH: lambda s: 0x80320000})
    entry = rec.labels["thunk_hi"]
    release = None
    first_life = None
    for t in range(ticks):
        st["tick"] = t
        sim.call(entry, [FIGHTER])
        if st["born"] is None:
            continue
        if release is None and sim.rd(FIGHTER + 0x13A0, 4):
            release = t
        for off in (0x784, 0xA84):
            for k, v in enumerate((0x1000, 0, 0x1000, 0, 0x1000)):
                sim.poke(FIGHTER + off + 4 * k, 4, v)
            for k, v in enumerate((5, (-100 - 9 * t) & 0xFFFFFFFF, 7)):
                sim.poke(FIGHTER + off + 0x14 + 4 * k, 4, v)
        sim.call(TS.BALL_FN + d, [TS.BALL])
        if t == st["born"]:
            first_life = sim.rd(TS.BALL + 8, 2)
    launch = next((q for q, _y, _ae, state in draws if state), None)
    return {"born": st["born"], "release": release, "launch": launch, "draws": draws,
            "speed": sim.rd(TS.BALL + 0x40, 4), "life": first_life, "record": sim.rd(TS.BALL + 0x72, 1),
            "radius": sim.rd(TS.BALL + 0x10C0, 1)}


# --- Disco real ---------------------------------------------------------------------------------------------------------
EX2_CALLS2 = dict(TS.EX2_CALLS)
EX2_CALLS2.update({0x801AB804: "PAY", 0x8017122C: "TRAIL", 0x80144470: "ALLOC", 0x8013DC14: "SETANIM",
                   0x80031AA8: "MODELFX", 0x801BC944: "NOOP", 0x801BC94C: "NOOP"})     # os tres ultimos: so existem no EX2
AL_CALLS2 = dict(TS.AL_CALLS)
AL_CALLS2.update({U.F_POOL2: "TRAIL", U.F_PART: "PART", U.F_FLASH: "ALLOC", U.F_SETANIM: "SETANIM"})
EX2_ID2 = dict(TS.EX2_ID)
EX2_ID2.update({0x30A: "GB", 0x32B: "SHOT_HI", 0x32C: "SHOT_LO", 0x32D: "RAID", 0x32E: "RAID2", 0x32F: "CYC0", 0x330: "CYC1",
                0x331: "CYC2", 0x33A: "CYC3"})
AL_ID2 = dict(TS.AL_ID)
AL_ID2.update({0x340: "GB", 0x34D: "RAID", 0x35C: "RAID2", 0x34E: "CYC0", 0x35D: "CYC1", 0x35E: "CYC2", 0x35F: "CYC3"})
EX2_FIELDS3 = {k: v for k, v in TS.EX2_FIELDS.items() if k not in (0x1700, 0x1704)}
EX2_FIELDS3[0x17AD] = "bar"
AL_FIELDS3 = {k: v for k, v in TS.AL_FIELDS.items() if k not in (0x13A0, 0x139C)}
AL_FIELDS3[0x1515] = "bar"
EX2_FIELDS2 = {5: "sub", 0x17AB: "posture", 0x17AD: "bar", 0x70: "flags", 0x17B1: "hitgroup", 0x17B2: "inv2", 0x17B4: "inv4",
               0x12: "x", 0x1A: "z", 0x14: "y"}
AL_FIELDS2 = {5: "sub", 0x1513: "posture", 0x1515: "bar", 0x70: "flags", 0x1519: "hitgroup", 0x151A: "inv2", 0x151C: "inv4",
              0x12: "x", 0x1A: "z", 0x14: "y"}
EFFECT_OBJ = 0x80310000


class SuperWorld(TS.World):
    def call(self, name):
        if name == "SETANIM":                                                   # 0x8013DC14 / 0x801154EC: como a troca de animacao
            self.sim.events.append(("call", name, self.ids.get(self.sim.r[5], hex(self.sim.r[5]))))
            self.p(self.frame, 2, 0)
            self.p(self.flags, 1, self.g(self.flags, 1) & ~1)
            return 0
        if name in ("MODELFX", "NOOP"):                                         # so o EX2: o efeito de modelo 0x53 e os no-ops
            self.sim.events.append(("call", name))
            return 0
        if name == "ALLOC":
            self.sim.events.append(("call", "ALLOC"))
            return EFFECT_OBJ
        if name == "PAY":                                                       # EX2 0x801AB804, so a parte da barra (validada a parte)
            self.sim.events.append(("call", "PAY"))
            pf = 0x17AD
            opp = self.sim.rd(self.sim.r[4] + 0x68, 4)
            if self.sim.rb(opp + 0x17AC) != 0xFF and self.sim.rd(0x801E667C, 2):
                bar = self.sim.rb(self.sim.r[4] + pf)
                self.sim.st(self.sim.r[4] + pf, 1, 0 if bar < 0x32 else bar - 0x32)
            return 0
        return super().call(name)


@unittest.skipUnless(HAVE_DISCS, "precisa de disc-a e disc-ex2")
class RealDiscs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = TR.load_files()
        cls.sp_ids, cls.sp_recs = S.special_inputs(cls.files["ryu_pac"], cls.files["sag_pac"])
        cls.super_ids, cls.recs = U.super_inputs(cls.files["ryu_pac"], cls.files["sag_pac"])

    def test_check_passes(self):
        self.assertTrue(U.check(self.files))

    def test_earlier_checks_still_pass_and_their_headers_are_unchanged(self):
        self.assertTrue(TR.check(self.files))
        self.assertTrue(S.check(self.files))
        self.assertEqual((TOOLS.parent / "extra_mods" / "extra_characters" / "sagat" / "sagat_throw_recipe.h").read_text(encoding="utf-8"), TR.emit_header(self.files))
        self.assertEqual((TOOLS.parent / "extra_mods" / "extra_characters" / "sagat" / "sagat_special_recipe.h").read_text(encoding="utf-8"), S.emit_header(self.files))

    def test_ids_and_records_are_the_expected_ones_and_nothing_already_given_moved(self):
        self.assertEqual(self.sp_ids, IDS)
        self.assertEqual(self.sp_recs, list(range(92, 101)))
        self.assertEqual(self.super_ids, SUPER_IDS)
        self.assertEqual(self.recs, RECS)
        throw = TR.throw_inputs(self.files["ryu_pac"], self.files["sag_pac"])
        self.assertEqual(throw[1], {0: 87, 1: 88, 2: 89, 0x11: 90})
        self.assertGreater(min(self.recs), max(self.sp_recs))

    def test_committed_header_is_current(self):
        header = (TOOLS.parent / "extra_mods" / "extra_characters" / "sagat" / "sagat_super_recipe.h").read_text(encoding="utf-8")
        self.assertEqual(header, U.emit_header(self.files))

    def test_header_keeps_no_game_bytes_but_the_computed_words(self):
        text = U.emit_header(self.files)
        self.assertEqual(len(re.findall(r"static const uint32_t su_block_side", text)), 2)
        self.assertEqual(len(re.findall(r"static const uint32_t su_block2_side", text)), 2)
        self.assertEqual(len(re.findall(r"static const uint32_t su_block3_side", text)), 2)
        for needle in ("su_expect_anim", "su_expect_rec", "su_expect_shot_anim", "su_patches_side1", "su_patches_side2",
                       "su_area2_side1", "su_area2_side2", "su_guards_side1", "su_guards_side2", "SU_EXPECT_ANIMS 9", "su_area3_side1", "su_area3_side2", "SU_BLOCK3_BASE_SIDE1 0x80045480u",
                       "SU_BLOCK3_BASE_SIDE2 0x8008EE80u",
                       "SU_BLOCK2_BASE_SIDE1 0x80046C20u", "SU_BLOCK2_BASE_SIDE2 0x80090620u"):
            self.assertIn(needle, text)
        self.assertIn("su_expect_anim[9] = {0x340u, 0x34Du, 0x35Cu, 0x34Eu, 0x35Du, 0x35Eu, 0x35Fu, 0x34Fu, 0x352u}", text)

    def test_header_area_hashes_and_the_plugin_agree_with_the_stock_overlay_words(self):
        """Os hashes do cabecalho sao os das palavras originais da area morta de cada lado (o plugin calcula o mesmo FNV-1a) e o
        plugin usa os nomes que o cabecalho gera."""
        text = (TOOLS.parent / "extra_mods" / "extra_characters" / "sagat" / "sagat_super_recipe.h").read_text(encoding="utf-8")
        for side in (0, 1):
            rec = U.Recipe(side, self.sp_ids, self.super_ids, self.recs, U.area2_stock(self.files, side))
            m = re.search(rf"su_area2_side{side + 1} = \{{0x([0-9A-F]+)u, (\d+)u, 0x([0-9A-F]+)u, 0x([0-9A-F]+)u, 0x([0-9A-F]+)u\}}", text)
            base, nwords, end, head, tail = (int(m.group(1), 16), int(m.group(2)), int(m.group(3), 16), int(m.group(4), 16),
                                             int(m.group(5), 16))
            d = side * U.SIDE_DELTA
            self.assertEqual((base, nwords, end), (rec.base2, len(rec.words2), U.AREA2_END + d))
            stock = U.area2_stock(self.files, side)
            self.assertEqual((head, tail), (U.fnv32(stock[:nwords]), U.fnv32(stock[nwords:])))
            self.assertEqual((end - base) // 4, len(stock))
        plugin = (TOOLS.parent / "extra_mods" / "extra_characters" / "sagat" / "sagat_moves.c").read_text(encoding="utf-8")
        for needle in ("su_area2_side1", "su_area2_side2", "su_block2_side1", "su_block2_side2", "su_guards_side1",
                       "su_guards_side2", "SU_EXPECT_ANIMS", "su_fnv(", "sagat.supers_guard"):
            self.assertIn(needle, plugin)

    def test_the_dead_area_of_the_evil_is_dead_on_both_sides(self):
        """Os dois lados e o executavel: so o despacho [8..15] e a jump table do Evil apontam para a area; nenhum desvio, `j`,
        `jal` ou `lui`+`addiu` de codigo vivo entra nela. A conferencia pega uma area que invada a rotina de arremesso."""
        self.assertEqual(U.dead_area_problems(self.files), [])
        saved = U.AREA2_END
        try:
            U.AREA2_END = 0x80047A40                                               # invadiria a rotina de arremesso (0x80047970)
            self.assertTrue(U.dead_area_problems(self.files))
        finally:
            U.AREA2_END = saved
        self.assertEqual(U.dead_area_problems(self.files), [])

    def test_the_handler_range_of_the_storm_is_dead_on_both_sides_and_nothing_else_writes_it(self):
        """Os handlers do Ryu dos estados 0..7 (o bloco 3) so sao alcancados pelo despacho [0..7] (reapontado) e pela jump table interna
        (so lida de dentro da faixa); nenhuma receita aplicada grava palavras nela alem do bloco 3 (`check` aplica todas)."""
        self.assertEqual(U.dead3_problems(self.files), [])
        saved = U.AREA3
        try:
            U.AREA3 = 0x80044A60                                                          # invadiria a decisao do Ryu (viva)
            self.assertTrue(U.dead3_problems(self.files))
        finally:
            U.AREA3 = saved
        saved = U.AREA3_END
        try:
            U.AREA3_END = 0x80046C20 + 0x400                                              # invadiria a area morta do Evil e alem
            self.assertTrue(U.dead3_problems(self.files))
        finally:
            U.AREA3_END = saved
        self.assertEqual(U.dead3_problems(self.files), [])
        for side in (0, 1):
            d = side * U.SIDE_DELTA
            o = self.files["ryu_ovl2" if side else "ryu_ovl"]
            self.assertEqual([U.u32(o, U.DISPATCH + d + 4 * k - U.OVL_BASE[side]) for k in range(8)],
                             [x + d for x in (0x80045480, 0x8004572C, 0x80045A14, 0x80045B64, 0x80045480, 0x80046394, 0x800465E0, 0x800465E0)])

    def test_state_8_has_a_single_ryu_writer_with_a_neutralised_command_and_the_storm_dispatch_entry_replaces_it(self):
        for side in (0, 1):
            rec = U.Recipe(side, self.sp_ids, self.super_ids, self.recs, U.area2_stock(self.files, side), U.area3_stock(self.files, side))
            mem = TR.stock_mem(side, self.files)
            rec.sp.apply(mem)
            d = side * U.SIDE_DELTA
            self.assertEqual(mem.r32(S.STATE8_NEW[0] + d), S.STATE8_NEW[1])               # mascara 0: o B5 nunca casa
            before = mem.r32(U.DISPATCH + d + 32)
            self.assertEqual(before, 0x80046C1C + d)
            rec.apply(mem)
            self.assertEqual(mem.r32(U.DISPATCH + d + 32), rec.labels["storm"])

    def test_the_storm_kicks_follow_the_ex2_and_only_the_second_gets_the_vertical_rule(self):
        """Rodada 2 (2026-12-17): K1 e K3 como o EX2 (regras gerais); K2 (reacao 0x58, inexistente no alpha) vira reacao 0x0E, b5 = 8,
        b3 = 0x4n e bit 0x800 (indice 4 da tabela de ar do alpha = 0x1F0000 = 31 px/quadro, o vy da reacao 0x58 do EX2). Rodada 4: o K1
        (so ele, regra 14) encurta o empurrao de chao: nibble baixo de b3 = 0 (o resto do registro continua o do EX2)."""
        import ex2_hits as H
        import ex2_formats as X
        info, hit = U._conversion(self.files["ryu_pac"], self.files["sag_pac"])
        pac = self.files["sag_pac"]
        e6 = X.split_sections(pac)[0]
        raw = lambda r: pac[e6[0] + H.REC_OFF + H.REC_SIZE * r:e6[0] + H.REC_OFF + H.REC_SIZE * (r + 1)]
        self.assertEqual([(raw(r)[0], raw(r)[3], raw(r)[5]) for r in (0x4B, 0x4C, 0x4D)],
                         [(0x0A, 0x96, 6), (0x58, 0xF6, 7), (0x0E, 0xF6, 8)])                    # o EX2
        self.assertEqual(H.translate_record(raw(0x4C))[0], H.HOOK_REACTION)                  # sem a regra 12: a regra geral (0x58 > 0x52)
        for r in (0x4B, 0x4E, 0x4D, 0x50):                                                    # chutes 1 e 3: so as regras gerais
            t = H.translate_record(raw(r))
            self.assertEqual((t[0], t[3], t[5], t[0xD] & 8), (raw(r)[0], raw(r)[3], raw(r)[5], 0), hex(r))
            self.assertEqual(t[2], raw(r)[2])
        for r in H.STORM_K1_RECORDS:                                                          # chute 1: regra 14 (so a distancia do empurrao)
            g = H.translate_record(raw(r))
            t = H.translate_record(raw(r), None, False, True)
            self.assertEqual(t[3], (raw(r)[3] & 0xF0) | 0, hex(r))                           # 0x96 -> 0x90: indice 0 da tabela de chao
            self.assertEqual(bytes(t[:3]) + bytes(t[4:]), bytes(g[:3]) + bytes(g[4:]), hex(r))  # nada mais muda
            self.assertEqual((t[0], t[3], t[5], t[0xD] & 8), (0x0A, 0x90, 6, 0), hex(r))
        self.assertEqual(H.translate_record(raw(0x4D), None, False, False), H.translate_record(raw(0x4D)))   # a regra so olha o K1
        self.assertEqual(H.translate_record(raw(0x4C), None, True, False), H.translate_record(raw(0x4C), None, True))
        self.assertEqual(H.STORM_K1_RECORDS, (0x4B, 0x4E))
        gnd = [U.u32(self.files["exe_a"], 0x800 + 0x801B5258 - 0x80101000 + 4 * i) for i in (H.STORM_K1_LO, 6)]
        self.assertEqual(gnd, [16 << 16, 29 << 16])                                           # 16 px/quadro (~65 unidades com atrito 2,25) em vez de 29 (~200)
        for r in H.STORM_K2_RECORDS:                                                          # chute 2: regra 12
            t = H.translate_record(raw(r), None, True)
            self.assertEqual((t[0], t[3], t[5], t[0xD] & 8), (0x0E, 0x46, 8, 8), hex(r))
            self.assertEqual((t[1], t[2], t[4], t[6:0xD]), (H.translate_record(raw(r))[1], raw(r)[2], raw(r)[4], raw(r)[6:0xD]), hex(r))
        self.assertEqual(H.STORM_K2_RECORDS, (0x4C, 0x4F))
        self.assertEqual(H.STORM_RECORDS, (0x4B, 0x4C, 0x4D, 0x4E, 0x4F, 0x50))
        air = U.u32(self.files["exe_a"], 0x800 + 0x801B5298 - 0x80101000 + 4 * H.STORM_K2_HI)
        self.assertEqual(air, 0x1F0000)                                                       # 31 px/quadro, o vy da reacao 0x58 do EX2
        self.assertEqual({hit["mapa_registros"][r] for r in (0x4B, 0x4C, 0x4D)}, {83, 84, 85})   # os slots nao mudam

    def test_the_storm_timing_is_the_ex2s(self):
        self.assertEqual((U.STORM_S4_END, U.STORM_FIRE), (124, 0x39))

    def test_the_air_tatsumaki_word_is_the_block_of_counter_135c_and_state_6_has_two_writers(self):
        for side in (0, 1):
            o = self.files["ryu_ovl2" if side else "ryu_ovl"]
            d = side * U.SIDE_DELTA
            base = U.OVL_BASE[side]
            w = lambda a: struct.unpack_from("<I", o, a + d - base)[0]
            self.assertEqual(w(U.AIR_SITE), 0x0C0560C3)                                  # jal 0x8015830C (o combinador de comando)
            self.assertEqual(w(0x80045154), 0x2605135C)                                  # addiu a1,s0,0x135C: o contador do bloco
            self.assertEqual(w(0x80045164), 0x34020007)                                  # ori v0,zero,7: a prioridade do bloco aereo
            self.assertEqual(w(0x800451F4), 0x3402001A)                                  # ori v0,zero,0x1A / sb +0x1518: o ar
            sixes = U.state_loads(o, base, 0x80043250 + d, 0x8004C500 + d, 6)
            self.assertEqual(sixes, [0x80044B2C + d, 0x800451EC + d])                    # os dois unicos que gravam o estado 6
            sevens = U.state_loads(o, base, 0x80043250 + d, 0x8004C500 + d, 7)
            self.assertEqual(sevens, [])                                                 # o 7 nunca e gravado pelo Ryu
            high = {a - d: v for a, v in U.stores_state(o, base, 0x80043250 + d, 0x8004C500 + d).items()
                    if v is not None and 8 <= v < 16}
            self.assertEqual(sorted(high), [0x80044C78, 0x80044D18, 0x80044D80, 0x80044DE8, 0x80044E54, 0x80044EC0, 0x80044FDC])
            self.assertEqual(sorted(a for a in high if not 0x80044BE0 <= a < 0x80044ED4), [0x80044FDC])   # B5: estado 8 neutralizado
            for k in range(3):                                                           # lbu v1,2(s0) ; ori v0,zero,0x12 ; bne v1,v0
                self.assertEqual(w(0x80044BE0 + 4 * k) >> 26, (0x24, 0x0D, 5)[k])
            # o EX2 usa o mesmo comando para o Raid (214214+K, mascara 0x0640) que o Ryu tem para o Tatsumaki no chao
            self.assertEqual(w(0x800431E0 + 16), 0x640)

    def test_the_stock_tatsumaki_air_block_is_unreachable_after_the_swap_and_the_ground_one_is_not(self):
        """Roda a decisao do Ryu (0x80044A60) com a tabela de comando do Tatsumaki casando: no chao o estado vira 6; no ar, com a
        troca do `jal`, o bloco do 0x135C nunca casa e o estado nao muda."""
        class SimJ(mips_sim.Sim):
            def step(self, pc):
                w = self.fetch(pc)
                if w >> 26 == 0 and w & 63 == 9:
                    tgt = self.r[(w >> 21) & 31]
                    self.r[(w >> 11) & 31 or 31] = pc + 8
                    self.delay(pc)
                    if tgt in self.stubs:
                        self.r[2] = self.stubs[tgt](self) & 0xFFFFFFFF
                        return pc + 8
                    return tgt
                return super().step(pc)
        for side in (0, 1):
            d = side * U.SIDE_DELTA
            for patched in (False, True):
                for air in (False, True):
                    mem = TR.stock_mem(side, self.files)
                    if patched:
                        rec = U.Recipe(side, self.sp_ids, self.super_ids, self.recs)
                        rec.sp.apply(mem)
                    sim = SimJ()
                    sim.load(U.OVL_BASE[side], mem.read(U.OVL_BASE[side], 0x95F0 + 0))
                    if patched:
                        new = [(a, n) for a, n, _o in rec.patches if a == U.AIR_SITE + d]
                        self.assertEqual(len(new), 1)
                        sim.poke(U.AIR_SITE + d, 4, new[0][1])
                    for off, n, v in ((0x68, 4, OTHER), (0x1513, 1, 3 if air else 0), (0x1515, 1, 150), (0x1512, 1, 0x12),
                                      (0x16, 2, 0xFF00 if air else 0), (2, 1, 0x0C), (0x70, 2, 0)):
                        sim.poke(FIGHTER + off, n, v)
                    state = {}

                    def match(s, tag):
                        # a1 = &contador ; a2 = tabela ; devolve "casou" so para a tabela do 214214+K (0x800431E0 + d)
                        hit = s.r[6] == 0x800431E0 + d
                        state.setdefault("tables", []).append((s.r[5] - FIGHTER, s.r[6] - d, hit))
                        if hit:
                            s.poke(s.r[7], 1, 1)
                            return 0x0640
                        return 0
                    sim.stubs[0x8015830C] = lambda s: match(s, 0)
                    for a in (0x8015D718, 0x8015E12C):
                        sim.stubs[a] = lambda s: 1
                    sim.call(0x80044A60 + d, [FIGHTER])
                    tables = [t for t in state["tables"] if t[2]]
                    if patched and air:
                        self.assertEqual(sim.rd(FIGHTER + 0x1517, 1), 0, (side, patched, air))        # o bloco aereo nao casa mais
                        self.assertNotIn(0x135C, [t[0] for t in tables], (side, patched, air))         # (nem chama o combinador)
                        self.assertIn(0x1358, [t[0] for t in tables])                                    # o do chao continua sendo testado
                    elif air:
                        self.assertEqual(sim.rd(FIGHTER + 0x1517, 1), 6)                              # no Ryu original o ar casa (estado 6)
                        self.assertEqual(sim.rd(FIGHTER + 0x1518, 1), 0x1A)
                        self.assertIn(0x135C, [t[0] for t in tables])
                    else:
                        self.assertEqual(sim.rd(FIGHTER + 0x1517, 1), 6, (side, patched, air))        # no chao o estado 6 (Tiger Raid)
                        self.assertEqual(sim.rd(FIGHTER + 0x1518, 1), 0)

    def test_the_guard_break_entry_keeps_the_unblockable_record(self):
        """A entrada de colisao do id servido da 0x30A tem o registro 0x1A do EX2 (b2 = 0x63: o nibble baixo 3 = indefensavel)."""
        import ex2_anims as A
        import ex2_hits as H
        key = (0x16, 0x0C)
        mapping = A.MAPPINGS[key]
        _s0, _poses, redirects, info = A.build_bank(self.files["ryu_pac"], self.files["sag_pac"], mapping, A.SPLITS.get(key),
                                                     A.EXTRA_ALIASES.get(key))
        s6, s7, hit = H.build_hits(self.files["ryu_pac"], self.files["sag_pac"], mapping, info, redirects)
        entry = H.entry_table(s7)[self.super_ids["ANIM_GB"]]
        slot = entry[0]
        self.assertEqual(slot, hit["mapa_registros"][0x1A])
        rec = s6[H.REC_OFF + 32 * slot:H.REC_OFF + 32 * slot + 32]
        self.assertEqual(rec[:8], bytes.fromhex("11046366600600" "05"))                  # b0 = 0x11, b1 = 4, b2 = 0x63
        self.assertEqual(rec[2] & 0xF, 3)
        # as esferas: 4 esferas de ataque no osso 17 (raio 40) e a janela (25, 5, 15)
        spheres = [s6[H.ATK_OFF + 8 * i:H.ATK_OFF + 8 * i + 8] for i in entry[3:7]]
        self.assertEqual([(s[0], s[1]) for s in spheres], [(17, 40)] * 4)
        self.assertIn(bytes([25, 5, 15]), entry[13:])
        # as bolas do Cannon: registros 9 e 0xA do EX2, reacoes 0x13 e 0x14, nivel de dano 7
        for slot_, ex2, reaction in zip(self.recs, (9,), (0x13,)):
            r = s6[H.REC_OFF + 32 * slot_:H.REC_OFF + 32 * slot_ + 32]
            self.assertEqual((r[0], r[1]), (reaction, 7))
        self.assertEqual(hit["registros_cannon"], {9: 101})

    def test_cannon_ball_row_is_the_ex2_one_with_the_init_speed(self):
        exe = self.files["exe_e"]
        o = U.EX2_BALL_ROWS - 0x80130000 + 0x800
        rows = [struct.unpack_from("<IHBB", exe, o + 8 * k) for k in range(2)]
        self.assertEqual([(h, r, f) for _v, h, r, f in rows], [(U.CANNON_LIFE, 9, U.CANNON_FLAGS), (U.CANNON_LIFE, 0xA, U.CANNON_FLAGS)])
        self.assertEqual(rows[0][0], 0x1A0)                                              # a linha traz 0x1A0; o init sobrescreve com 0x7A0
        rec = U.Recipe(0, self.sp_ids, self.super_ids, self.recs)
        lines = struct.unpack("<IHBBIHBB", struct.pack("<4I", *rec.words[:4]))
        self.assertEqual((lines[0], lines[1], lines[3]), (U.CANNON_SPEED, U.CANNON_LIFE, U.CANNON_FLAGS))
        # as linhas do Hadou-Ken do alpha tem a mesma forma (velocidade, vida 0x60, registro, flags 0x20)
        al = struct.unpack_from("<IHBB", self.files["exe_a"], TS.S.BALL_ROWS_EXE - 0x80101000 + 0x800)
        self.assertEqual(al[3], U.CANNON_FLAGS)

    def test_the_cannon_ball_runs_through_the_ryu_ball_handler_on_both_sides(self):
        """A bola nasce no quadro 7 na altura do EX2 (-424 alto, -272 baixo), desenhada no mesmo y (+0xAE = 0), e e lancada no
        mesmo tique em que nasce (o objeto do EX2 voa desde a criacao), com a velocidade, a vida e o registro da linha."""
        for side in (0, 1):
            for low in (0,):
                tl = ball_timeline(self.files, side, low)
                tag = (side, low)
                self.assertIsNotNone(tl["born"], tag)
                self.assertEqual(tl["release"], tl["born"], tag)
                self.assertEqual(tl["launch"], tl["born"], tag)
                want = TS.OWNER_Y + (-272 if low else -424)
                for q, y, ae, state in tl["draws"]:
                    self.assertEqual((y, ae), (want, 0), (tag, q))
                    self.assertEqual(state, 1, (tag, q))
                self.assertEqual(tl["speed"], U.CANNON_SPEED, tag)
                self.assertEqual(tl["life"], U.CANNON_LIFE, tag)
                self.assertEqual(tl["record"], self.recs[low], tag)

    def test_gb_pay_equals_the_ex2_function_on_the_bar(self):
        """Roda o 0x801AB804 do EX2 (codigo do disco) e o `gb_pay`: a barra final e a mesma em todos os casos."""
        exe = self.files["exe_e"]
        o = 0x801AB688 - 0x80130000 + 0x800
        code = exe[o:o + 0x801AB8C4 - 0x801AB688]
        rec = U.Recipe(0, self.sp_ids, self.super_ids, self.recs)
        for bar in (150, 100, 51, 50, 49, 1, 0):
            for opp in (0, 0xFF):
                for game in (0, 1):
                    sim = mips_sim.Sim()
                    sim.load(0x801AB688, code)
                    sim.stubs[0x801AB688] = lambda s: 0
                    sim.stubs[0x80182138] = lambda s: 0
                    sim.poke(FIGHTER + 0x17AD, 1, bar)
                    sim.poke(FIGHTER + 0x68, 4, OTHER)
                    sim.poke(OTHER + 0x17AC, 1, opp)
                    sim.poke(0x801E667C, 2, game)
                    sim.call(0x801AB804, [FIGHTER])
                    ex2_bar = sim.rb(FIGHTER + 0x17AD)
                    sim2 = sim_for(rec, {0x1515: (1, bar)})
                    sim2.poke(OTHER + 0x1514, 1, opp)
                    sim2.poke(0x801D39C4, 2, game)
                    sim2.call(rec.labels["gb_pay"], [FIGHTER])
                    self.assertEqual(sim2.rb(FIGHTER + 0x1515), ex2_bar, (bar, opp, game))

    @unittest.skipUnless(have_capstone(), "precisa do capstone")
    def test_translation_keeps_the_ex2_structure_and_calls(self):
        from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
        md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
        field = {0x17AA: 0x1512, 0x17AB: 0x1513, 0x17AC: 0x1514, 0x17AD: 0x1515, 0x17AF: 0x1517, 0x17B0: 0x1518,
                 0x17B1: 0x1519, 0x17B2: 0x151A, 0x17B4: 0x151C, 0x1D9: 0x1D5, 0x1E0: 0x1DA, 0x1700: 0x13A0}
        scratch = {0x16F4: U.SCRATCH_FIELDS["SC_ANIM"], 0x16F8: U.SCRATCH_FIELDS["SC_FLAG"], 0x1704: U.SCRATCH_FIELDS["SC_HOLD"]}

        def text(words, base):
            out = []
            for k, w in enumerate(words):
                ins = list(md.disasm(struct.pack("<I", w), base + 4 * k))
                out.append(f"{ins[0].mnemonic} {ins[0].op_str}" if ins else f".word {w:08x}")
            return out

        def norm(t, scr):
            t = t.replace("$", "")
            t = re.sub(r"\blw\b(?=.*0x70\()", "lhu", t)
            t = re.sub(r"\bsw\b(?=.*0x70\()", "sh", t)

            def mem(m):
                off = int(m.group(1), 0)
                if scr is None:
                    if m.group(2) in ("s0", "s1") and off in scratch:
                        return "0x%x(S)" % scratch[off]
                elif m.group(2) == scr:
                    return "0x%x(S)" % off
                return "0x%x(%s)" % (field.get(off, off), m.group(2))
            t = re.sub(r"(0x[0-9a-f]+|\d+)\((\w+)\)", mem, t)
            return re.sub(r"^(j|jal|b\w*|beq|bne)\b(.*)(0x[0-9a-f]+)$", r"\1\2T", t).strip()

        ex2_call = {0x8013DC94: S.F_ANIM, 0x8013DEC8: S.F_ANIMAT, 0x8013ECEC: S.F_ADV, 0x801A788C: S.F_ZERO,
                    0x801A76B4: S.F_POSTURE, 0x801A7C64: S.F_TURN, 0x801A8CF4: S.F_POS, 0x801A80CC: S.F_FACE,
                    0x801B6488: S.F_VOICE, 0x8019AED4: S.F_NEWOBJ, 0x801AB804: "gb_pay", 0x8017122C: "trail",
                    0x80031A28: U.F_FLASH}
        # chamadas so de um lado: o EX2 cria o efeito 0x19 (GB); o alpha cria as particulas no pe (GB), checa a bola livre e
        # troca o som 0x2A do Cannon por nada
        rec = U.Recipe(0, self.sp_ids, self.super_ids, self.recs)
        local = {rec.labels["gb_pay"]: "gb_pay", rec.labels["trail"]: "trail", rec.sp.labels["ball_slot"]: "ball_slot"}
        minimum = {"gb": 0.7, "cannon": 0.65}
        for name, ex2, scr in (("gb", U.EX2_GB, None), ("cannon", U.EX2_CANNON, "s2")):
            ew = list(struct.unpack_from(f"<{(U.EX2_ENDS[ex2] - ex2) // 4}I", self.files["sag_ovl"], ex2 - U.EX2_OVL_BASE))
            a, _b = rec.ranges[name]
            mw = rec.routine_words(name)
            sm = difflib.SequenceMatcher(None, [norm(t, None) for t in text(ew, ex2)], [norm(t, scr) for t in text(mw, a)],
                                         autojunk=False)
            self.assertGreater(sm.ratio(), minimum[name], name)
            ex2_set = set()
            for w in ew:
                if w >> 26 == 3:
                    t = (w & 0x03FFFFFF) << 2 | 0x80000000
                    ex2_set.add(ex2_call.get(t, ("?", t)))
            my_set = {local.get(t, t) for t in ((w & 0x03FFFFFF) << 2 | 0x80000000 for w in mw if w >> 26 == 3)}
            if name == "gb":
                # EX2: troca de animacao, vira, posicao, zera, pagamento, efeito 0x19 (0x80031A28), voz, avanca, rastro, postura
                self.assertEqual(my_set - {U.F_PART}, ex2_set - {U.F_FLASH})
                self.assertIn(U.F_PART, my_set)
            else:
                self.assertEqual(my_set - {U.F_SLOT}, ex2_set - {("?", 0x801B6B04)})           # (sem o som 0x2A do EX2)
                self.assertIn(U.F_SLOT, my_set)             # o Cannon aloca direto (0x80123CA8), sem a regra "uma bola por vez"
                self.assertNotIn("ball_slot", my_set)

    def diff_run(self, kind, name, flag, flags70, ticks=140):
        files = self.files
        sim = mips_sim.Sim()
        sim.watch = (FIGHTER, FIGHTER + 0x2000)
        sim.poke(0x1F800000, 4, 0x1234)
        sim.poke(0x1F800008, 4, 0x5678)
        if kind == "ex2":
            world = SuperWorld(sim, 0x1E0, 0x1D9, 0x17AB, EX2_CALLS2, EX2_ID2)
            fields = EX2_FIELDS3 if name in ("raid", "cyclone") else EX2_FIELDS2
            sim.load(U.EX2_OVL_BASE, files["sag_ovl"])
            entry = {"gb": U.EX2_GB, "cannon": U.EX2_CANNON, "raid": U.EX2_RAID, "cyclone": U.EX2_CYCLONE}[name]
            world.p(0x17AF, 1, {"gb": 0, "raid": 7, "cyclone": 8}.get(name, 6 if flag else 5))
            world.p(6, 1, 0)                                                      # o +6 (rodada do Cyclone) comeca zerado
            world.p(0x17B0, 1, 2 if name == "gb" else 1)
            world.p(0x16F8, 4, flag)
            world.p(0x16F4, 4, (0x32C if flag else 0x32B))
            world.p(2, 1, 0x16)
            world.p(0x17AD, 1, 100)
            world.p(0x68, 4, OTHER)
            sim.poke(OTHER + 0x17AC, 1, 0)
            sim.poke(0x801E667C, 2, 1)
        else:
            world = SuperWorld(sim, 0x1DA, 0x1D5, 0x1513, AL_CALLS2, AL_ID2)
            fields = AL_FIELDS3 if name in ("raid", "cyclone") else AL_FIELDS2
            rec = U.Recipe(0, self.sp_ids, self.super_ids, self.recs)
            sim.load(rec.sp.base, struct.pack(f"<{len(rec.sp.words)}I", *rec.sp.words))
            sim.load(rec.base, struct.pack(f"<{len(rec.words)}I", *rec.words))
            sim.load(rec.base2, struct.pack(f"<{len(rec.words2)}I", *rec.words2))
            entry = {"gb": rec.labels["gb"], "cannon": rec.labels["thunk_hi"], "raid": rec.labels["raid"],
                     "cyclone": rec.labels["cyclone"]}[name]
            world.p(0x1517, 1, {"gb": 2, "raid": 6, "cyclone": 7}.get(name, 7 if flag else 5))
            world.p(0x1518, 1, 2 if name == "gb" else 1)
            world.p(2, 1, 0x0C)
            world.p(0x1515, 1, 100)
            world.p(0x68, 4, OTHER)
            sim.poke(OTHER + 0x1514, 1, 0)
            sim.poke(0x801D39C4, 2, 1)
        world.p(0x70, 4, flags70)
        for t in range(ticks):
            sim.events.append(("tick", t))
            sim.call(entry, [FIGHTER])
            if world.stop:
                break
        obj = [sim.rb(EFFECT_OBJ + k) for k in range(0x40)]
        ev = [e for e in TS.normalize(sim.events, fields)]
        if name in ("raid", "cyclone"):
            ev = [e for e in ev if e not in (("call", "MODELFX"), ("call", "NOOP"))]    # so do EX2: o efeito de modelo e os no-ops
        if name == "gb":
            ev = [e for e in ev if e not in (("call", "ALLOC"), ("call", "PART"))]     # so de um lado (efeito 0x19 / particulas)
        if kind == "ex2":
            ev = [e for e in ev if e != ("call", "PAY")]                                # o pagamento aparece como a loja da barra
        return ev, obj

    def test_raid_and_cyclone_agree_with_the_ex2_routines_in_the_simulator(self):
        """O Tiger Raid (EX2 0x8002F8C4) e o Tiger Cyclone (0x8002FC4C) do disco contra a traducao, no mesmo motor simulado:
        mesmas chamadas ao executavel (e os ids que elas recebem), as mesmas lojas nos campos (subestado, postura, velocidades,
        gravidade, posicao, grupo de acerto, flags) e o mesmo objeto de flash. So o que nao foi traduzido difere (escala de
        tempo, efeito de modelo 0x53, no-ops, voz) e o EX2 grava o nivel +0x17B2/+0x17B4 (mascarado: a constante e igual)."""
        for name, subs, anims in (("raid", {0, 1, 2, 3, 4}, ("RAID", "RAID2")), ("cyclone", set(range(9)), ("CYC0", "CYC1", "CYC2", "CYC3"))):
            for flags70 in (0x0000, 0x0081):
                a, oa = self.diff_run("ex2", name, 0, flags70, ticks=900)
                b, ob = self.diff_run("alpha", name, 0, flags70, ticks=900)
                label = f"{name} flags {flags70:#x}"
                self.assertGreater(len(a), 100, label)                              # andou por todos os subestados ate a postura
                self.assertEqual(a, b, label)
                self.assertIn(("call", "POSTURE"), a, label)
                names = {e[2] for e in a if e[0] == "call" and e[1] in ("ANIM", "ANIMAT", "SETANIM")}
                self.assertEqual(names, set(anims), label)                         # as animacoes pedidas: as servidas, pelos ids
                self.assertEqual(oa, ob, label)                                    # o objeto do flash: mesmos campos
                self.assertEqual((ob[0], ob[2], ob[0x3A]), (1, 8, U.RAID_FLASH_BONE if name == "raid" else U.CYCLONE_FLASH_BONE), label)
                self.assertEqual(sum(1 for e in a if e == ("call", "ALLOC")), 1, label)       # um flash (paga os 50 no efeito)

    def test_raid_keeps_the_ex2_events_and_the_translation_calls_the_same_functions(self):
        """Nos quadros 1, 3 e 69 do Raid acontecem o flash (+0x3A = 0xE), a voz e o salto; nos demais nada (as jump tables do EX2
        viraram comparacoes). Confere por quadro, no alpha, quais chamadas cada quadro faz."""
        b, ob = self.diff_run("alpha", "raid", 0, 0, ticks=900)
        frame_of = {}
        cur = None
        calls_at = {}
        for e in b:
            if e[0] == "tick":
                cur = e[1]
            elif e[0] == "call":
                calls_at.setdefault(cur, []).append(e[1:])
        voices = [t for t, c in calls_at.items() if any(x[0] == "VOICE" for x in c)]
        flashes = [t for t, c in calls_at.items() if ("ALLOC",) in c]
        self.assertEqual((len(voices), len(flashes)), (1, 1))
        self.assertLess(flashes[0], voices[0])                                     # o flash (quadro 1) vem antes da voz (quadro 3)
        self.assertEqual(sum(1 for t, c in calls_at.items() for x in c if x[0] == "ANIMAT"), 2)   # 0x32E no 69 e no pouso (99)

    def test_ex2_routines_and_the_translation_agree_in_the_simulator(self):
        for name, flag in (("gb", 0), ("cannon", 0)):
            for flags70 in (0x0000, 0x0081):
                a, oa = self.diff_run("ex2", name, flag, flags70)
                b, ob = self.diff_run("alpha", name, flag, flags70)
                label = f"{name} baixo={flag} flags {flags70:#x}"
                self.assertGreater(len(a), 20, label)                              # a rotina andou por todos os subestados
                a_ev = a
                if name == "cannon":                                               # a constante do nivel (14 no EX2, 7 no alpha)
                    a_ev = [e for e in a if not (e[0] == "st" and e[1] in ("inv2", "inv4"))]
                    b = [e for e in b if not (e[0] == "st" and e[1] in ("inv2", "inv4"))]
                self.assertEqual(a_ev, b, label)
                self.assertIn(("call", "POSTURE"), a, label)                         # e voltou a postura no fim
                if name == "cannon":                                                 # o objeto do flash: mesmos campos
                    self.assertEqual(oa, ob, label)
                    self.assertEqual((ob[0], ob[2], ob[0x3A]), (1, 8, U.FLASH_BONE))
                else:
                    self.assertEqual(sum(1 for e in a if e == ("st", "bar", 50)), 1, label)   # 100 -> 50 uma vez
                    self.assertEqual(sum(1 for e in b if e == ("st", "bar", 50)), 1, label)
                    self.assertIn(("call", "TRAIL"), b, label)
                    self.assertIn(("call", "TRAIL"), a, label)


if __name__ == "__main__":
    unittest.main()
