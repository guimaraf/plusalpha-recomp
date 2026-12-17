"""Testes de tools/sagat_throw_recipe.py: a receita dos arremessos do Sagat (soco e chute) no overlay do Ryu.

As partes puras usam ids e registros sinteticos. As conferencias com o disco precisam de disc-a e disc-ex2 (e as da
traducao, do capstone) e sao puladas sem eles."""
import difflib
import re
import struct
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOOLS / "model_view2"), str(TOOLS)]

import sagat_throw_recipe as R  # noqa: E402
import ex2_to_alpha as T  # noqa: E402

IDS = {"ANIM_PT": 0x31F, "ANIM_PV": 0x320, "ANIM_KT": 0x322, "ANIM_KV": 0x323, "ANIM_KLOOP_T": 0x349,
       "ANIM_KFIN_T": 0x34A, "ANIM_KLOOP_V": 0x34B, "ANIM_KFIN_V": 0x34C}
RECS = {0: 87, 1: 88, 2: 89, 0x11: 90}
HAVE_DISCS = T.DISC_A.is_file() and T.DISC_E.is_file()


def have_capstone():
    try:
        import capstone  # noqa: F401
        return True
    except ImportError:
        return False


class Pure(unittest.TestCase):
    def test_both_sides_assemble_and_pass_the_static_checks(self):
        for side in (0, 1):
            rec = R.Recipe(side, IDS, RECS)
            self.assertEqual(R.static_problems(rec), [])
            self.assertEqual(rec.base, R.AREA + side * R.SIDE_DELTA)
            self.assertLessEqual(rec.end, R.PAC_BASE[side])
            self.assertGreaterEqual(rec.base, R.OVL_BASE[side] + 0x9800)       # depois do ultimo setor do overlay

    def test_side_two_differs_only_where_the_overlay_address_is_an_operand(self):
        a, b = R.Recipe(0, IDS, RECS), R.Recipe(1, IDS, RECS)
        self.assertEqual(len(a.words), len(b.words))
        diff = [i for i, (x, y) in enumerate(zip(a.words, b.words)) if x != y]
        self.assertTrue(diff)
        for i in diff[2:]:                                                      # (as primeiras sao as tabelas, iguais)
            wa, wb = a.words[i], b.words[i]
            self.assertIn(wa >> 26, (15, 9, 2), hex(wa))                        # lui, addiu (enderecos) e j (alvo interno)
        data_words = R.TABLES_BYTES // 4
        self.assertEqual(a.words[:data_words], b.words[:data_words])            # as tabelas de numeros nao mudam
        for (xa, na, oa), (xb, nb, ob) in zip(a.patches, b.patches):
            self.assertEqual((xb, nb, ob), (xa + R.SIDE_DELTA, na + R.SIDE_DELTA, oa + R.SIDE_DELTA))

    def test_only_the_two_first_dispatch_entries_change(self):
        rec = R.Recipe(0, IDS, RECS)
        self.assertEqual([a for a, _n, _o in rec.patches], [R.DISPATCH, R.DISPATCH + 4])
        self.assertEqual([o for _a, _n, o in rec.patches], list(R.DISPATCH_OLD))
        self.assertEqual([n for _a, n, _o in rec.patches], [rec.labels["punch"], rec.labels["kick"]])

    def test_apply_is_idempotent_and_touches_only_the_area_and_the_table(self):
        for side in (0, 1):
            rec = R.Recipe(side, IDS, RECS)
            mem = R.ES.Mem()
            span = R.PAC_BASE[side] - R.OVL_BASE[side]
            image = bytearray(b"\xA5" * span)
            for k in range(2):
                struct.pack_into("<I", image, R.DISPATCH + rec.d + 4 * k - R.OVL_BASE[side], R.DISPATCH_OLD[k] + rec.d)
            mem.map(R.OVL_BASE[side], bytes(image))
            rec.apply(mem)
            once = mem.read(R.OVL_BASE[side], span)
            rec.apply(mem)
            self.assertEqual(once, mem.read(R.OVL_BASE[side], span))
            changed = {i for i in range(span) if once[i] != image[i]}
            ok = set(range(rec.base - R.OVL_BASE[side], rec.end - R.OVL_BASE[side]))
            ok |= {a - R.OVL_BASE[side] + k for a, _n, _o in rec.patches for k in range(4)}
            self.assertLessEqual(changed, ok)

    def test_guard_refuses_a_foreign_table_word(self):
        rec = R.Recipe(0, IDS, RECS)
        mem = R.ES.Mem()
        span = R.PAC_BASE[0] - R.OVL_BASE[0]
        image = bytearray(span)
        struct.pack_into("<I", image, R.DISPATCH - R.OVL_BASE[0], 0x80012345)
        mem.map(R.OVL_BASE[0], bytes(image))
        with self.assertRaises(ValueError):
            rec.apply(mem)

    def test_ids_and_records_are_immediates_of_the_code(self):
        rec = R.Recipe(0, IDS, RECS)
        words = set(rec.words)
        for name in ("ANIM_PT", "ANIM_PV", "ANIM_KT", "ANIM_KV", "ANIM_KLOOP_T", "ANIM_KFIN_T", "ANIM_KLOOP_V",
                     "ANIM_KFIN_V"):
            self.assertTrue(any(w >> 26 == 9 and (w & 0xFFFF) == IDS[name] and (w >> 16 & 31) == 5 and (w >> 21 & 31) == 0
                                for w in words), name)                        # addiu a1, zero, id
        for slot in RECS.values():
            self.assertTrue(any(w >> 26 == 9 and (w & 0xFFFF) == slot and (w >> 21 & 31) == 0 for w in words), slot)

    def test_other_ids_change_the_words(self):
        a = R.Recipe(0, IDS, RECS)
        b = R.Recipe(0, {**IDS, "ANIM_KLOOP_T": 0x350}, {**RECS, 2: 99})
        self.assertNotEqual(a.words, b.words)
        self.assertEqual(a.punch, b.punch)

    def test_scratch_fields_are_distinct_words_inside_the_block_outside_the_fighter(self):
        fields = [R.SCR_A, R.SCR_B, R.SCR_CNT, R.SCR_ACC, R.SCR_IDX, R.SCR_FLAG, R.SCR_ACC2]
        self.assertEqual(len(set(fields)), 7)
        for f in fields:
            self.assertEqual(f % 4, 0)
            self.assertTrue(0 <= f < R.SCR_BYTES)                               # relativos ao bloco, nao ao lutador
        self.assertEqual(R.OFF_SCR + R.SCR_BYTES, R.TABLES_BYTES)               # o rascunho fecha o bloco de dados
        self.assertGreaterEqual(R.OFF_SCR, R.OFF_TAB_KNEE + 8)                  # e nao pisa nas tabelas

    def test_scratch_is_never_addressed_through_the_fighter_pointer(self):
        """Nenhum acesso da receita cai no vetor do motor +0x1370..+0x13BC, e SCRATCH e um endereco absoluto."""
        for side in (0, 1):
            rec = R.Recipe(side, IDS, RECS)
            self.assertEqual(R.static_problems(rec), [])
            self.assertEqual(rec.syms()["SCRATCH"], rec.base + R.OFF_SCR)
            for start, n in (rec.punch, rec.kick):
                for w in rec.words[(start - rec.base) // 4:(start - rec.base) // 4 + n]:
                    if w >> 26 in (0x20, 0x21, 0x23, 0x24, 0x25, 0x28, 0x29, 0x2B, 9):
                        self.assertFalse(R.VECTOR_RANGE[0] <= (w & 0xFFFF) < R.VECTOR_RANGE[1], hex(w))

    def test_vector_access_is_reported_by_the_static_check(self):
        rec = R.Recipe(0, IDS, RECS)
        i = (rec.kick[0] - rec.base) // 4 + 10
        saved = rec.words[i]
        rec.words[i] = 0x8E020000 | 0x1378                                      # lw v0,0x1378(s0)
        self.assertTrue(any("vetor do motor" in p for p in R.static_problems(rec)))
        rec.words[i] = saved

    def test_kick_and_punch_save_the_scratch_register_in_the_frame(self):
        rec = R.Recipe(0, IDS, RECS)
        for (start, n), reg in ((rec.punch, 18), (rec.kick, 19)):               # s2 no soco, s3 no chute
            words = rec.words[(start - rec.base) // 4:(start - rec.base) // 4 + n]
            self.assertTrue(any(w >> 26 == 0x2B and (w >> 16) & 31 == reg and (w >> 21) & 31 == 29 for w in words))
            self.assertTrue(any(w >> 26 == 0x23 and (w >> 16) & 31 == reg and (w >> 21) & 31 == 29 for w in words))
            self.assertTrue(any(w >> 26 == 15 and (w >> 16) & 31 == reg for w in words))   # lui sN,%hi(SCRATCH)

    def test_speed_tables_have_the_ex2_shape(self):
        self.assertEqual(len(R.pack_pairs(R.TAB_PT)), 12)
        self.assertEqual(len(R.pack_pairs(R.TAB_PV)), 40)
        for tab in (R.TAB_PT, R.TAB_PV):
            frames = [f for f, _v in tab]
            self.assertEqual(frames, sorted(frames))
        rec = R.Recipe(0, IDS, RECS)
        self.assertEqual(rec.words[0], 61 | 0 << 16)
        self.assertEqual(rec.words[1], 85 | (-150 & 0xFFFF) << 16)

    def test_load_delay_check_sees_a_hazard(self):
        lw_v0 = 0x8E020000                      # lw v0, 0(s0)
        addu = 0x00421021                       # addu v0, v0, v0
        nop = 0
        reads, load = R.regs_read(lw_v0)
        self.assertEqual(load, 2)
        self.assertIn(2, R.regs_read(addu)[0])
        self.assertNotIn(2, R.regs_read(nop)[0])
        # um lw seguido de uma instrucao que nao le o registrador carregado nao e problema
        self.assertNotIn(2, R.regs_read(0x8E110068)[0])                        # lw s1, 0x68(s0) le s0

    def test_hazard_is_reported_for_a_bad_routine(self):
        rec = R.Recipe(0, IDS, RECS)
        start, n = rec.punch
        words = rec.words
        i = (start - rec.base) // 4 + 7                                         # troca duas instrucoes: lbu v1 ; lw s1
        saved = words[i], words[i + 1]
        words[i], words[i + 1] = 0x8E020000, 0x00421021                          # lw v0,0(s0) ; addu v0,v0,v0
        problems = R.static_problems(rec)
        words[i], words[i + 1] = saved
        self.assertTrue(any("atraso de carga" in p for p in problems), problems)

    def test_asm_rejects_a_branch_out_of_range(self):
        with self.assertRaises(ValueError):
            R.ES.asm("beq zero, zero, 0x90000000", 0x8004C800, {})


@unittest.skipUnless(HAVE_DISCS, "precisa de disc-a e disc-ex2")
class RealDiscs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = R.load_files()
        cls.ids, cls.recs = R.throw_inputs(cls.files["ryu_pac"], cls.files["sag_pac"])

    def test_check_passes(self):
        self.assertTrue(R.check(self.files))

    def test_ids_are_the_ones_ryus_code_asks_for_and_the_extras(self):
        self.assertEqual([self.ids[k] for k in ("ANIM_PT", "ANIM_PV", "ANIM_KT", "ANIM_KV")], [0x31F, 0x320, 0x322, 0x323])
        extras = [self.ids[k] for k in ("ANIM_KLOOP_T", "ANIM_KFIN_T", "ANIM_KLOOP_V", "ANIM_KFIN_V")]
        self.assertEqual(len(set(extras)), 4)
        self.assertTrue(all(x >= 0x330 for x in extras))

    def test_committed_header_is_current(self):
        header = (TOOLS.parent / "extra_mods" / "extra_characters" / "sagat" / "sagat_throw_recipe.h").read_text(encoding="utf-8")
        self.assertEqual(header, R.emit_header(self.files))

    def test_header_keeps_no_game_bytes_but_the_computed_words(self):
        text = R.emit_header(self.files)
        self.assertEqual(len(re.findall(r"static const uint32_t sg_block_side", text)), 2)
        self.assertIn("sg_expect_anim", text)
        self.assertIn("sg_expect_rec", text)

    def test_tables_are_the_ex2_numbers(self):
        ovl = self.files["sag_ovl"]
        for _name, addr, pairs in R.EX2_TABLES:
            o = addr - R.EX2_OVL_BASE
            self.assertEqual(ovl[o:o + 4 * len(pairs)], R.pack_pairs(pairs))

    def test_guard_words_are_ryus_stock_on_both_sides(self):
        for side in (0, 1):
            mem = R.stock_mem(side, self.files)
            d = side * R.SIDE_DELTA
            self.assertEqual([mem.r32(R.DISPATCH + d + 4 * k) for k in range(2)], [w + d for w in R.DISPATCH_OLD])

    def test_other_dispatch_entry_is_left_alone(self):
        rec = R.Recipe(0, self.ids, self.recs)
        self.assertNotIn(R.DISPATCH + 8, [a for a, _n, _o in rec.patches])

    @unittest.skipUnless(have_capstone(), "precisa do capstone")
    def test_translation_keeps_the_ex2_branch_structure_and_calls(self):
        from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
        md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
        field = {0x1D9: 0x1D5, 0x1E0: 0x1DA, 0x74: 0x72, 0x17AF: 0x1517, 0x17B0: 0x1518, 0x1634: R.SCR_A,
                 0x1638: R.SCR_B, 0x16F4: R.SCR_CNT, 0x16F8: R.SCR_ACC, 0x16FC: R.SCR_IDX, 0x1700: R.SCR_FLAG,
                 0x1704: R.SCR_ACC2}
        scratch_ex2 = {0x1634, 0x1638, 0x16F4, 0x16F8, 0x16FC, 0x1700, 0x1704}

        def text(words, base):
            out = []
            for k, w in enumerate(words):
                ins = list(md.disasm(struct.pack("<I", w), base + 4 * k))
                out.append(f"{ins[0].mnemonic} {ins[0].op_str}" if ins else f".word {w:08x}")
            return out

        def norm(t, scr):
            """Normaliza o texto: campos EX2 -> alpha; o rascunho (EX2 sobre s0, alpha sobre o registro `scr`) vira (S)."""
            t = t.replace("$", "")
            t = re.sub(r"\blw\b(?=.*0x70\()", "lhu", t)

            def mem(m):
                off = int(m.group(1), 0)
                if scr is None:                                        # EX2: s0 com deslocamento do rascunho
                    if m.group(2) == "s0" and off in scratch_ex2:
                        return "0x%x(S)" % field[off]
                elif m.group(2) == scr:
                    return "0x%x(S)" % off
                return "0x%x(%s)" % (field.get(off, off), m.group(2))
            t = re.sub(r"(0x[0-9a-f]+|\d+)\((\w+)\)", mem, t)

            def addr(m):                                               # addiu rX, s0|scr, <rascunho>
                off = int(m.group(3), 0)
                if (scr is None and m.group(2) == "s0" and off in scratch_ex2) or (scr and m.group(2) == scr):
                    return "%s, S, 0x%x" % (m.group(1), field[off] if scr is None else off)
                return m.group(0)
            t = re.sub(r"(addiu \w+), (\w+), (0x[0-9a-f]+|\d+)$", addr, t)
            return re.sub(r"^(j|jal|b\w*|beq|bne)\b(.*)(0x[0-9a-f]+)$", r"\1\2T", t).strip()

        def target(w, pc):
            op = w >> 26
            if op in (1, 4, 5, 6, 7):
                off = w & 0xFFFF
                off = off - 0x10000 if off & 0x8000 else off
                return pc + 4 + (off << 2)
            if op == 2:
                return (pc & 0xF0000000) | ((w & 0x03FFFFFF) << 2)
            return None

        ex2_call = {0x8013DC14: R.F_SETANIM, 0x8013DC48: R.F_SETANIM2, 0x8013ECEC: R.F_ADV, 0x801A776C: R.F_VEL,
                    0x801A788C: R.F_ZERO, 0x801A78B0: R.F_INTEG, 0x801A7AB0: R.F_CLAMP, 0x801A7B18: R.F_SCRIPT,
                    0x801A76B4: R.F_POSTURE, 0x801AD180: R.F_SETSTATE, 0x801AB434: R.F_LAND, 0x80152C84: R.F_SHAKE,
                    0x801B6488: R.F_VOICE, 0x801B6B04: R.F_SFX, 0x801A4D14: R.F_MASH, 0x80031A28: R.F_FX,
                    0x801A9ED4: R.F_DAMAGE}
        omitted = {"punch": {R.F_LAND, R.F_SHAKE, R.F_DAMAGE},        # a reacao 0x45 do alpha faz no toque no chao
                   "kick": set()}                                     # (a camera 0x801530B8 nao tem equivalente)
        rec = R.Recipe(0, self.ids, self.recs)
        for name, (a, b), (start, n) in (("punch", (R.EX2_PUNCH, R.EX2_PUNCH_END), rec.punch),
                                         ("kick", (R.EX2_KICK, R.EX2_KICK_END), rec.kick)):
            ew = list(struct.unpack_from(f"<{(b - a) // 4}I", self.files["sag_ovl"], a - R.EX2_OVL_BASE))
            mw = rec.words[(start - rec.base) // 4:(start - rec.base) // 4 + n]
            scr = "s2" if name == "punch" else "s3"
            sm = difflib.SequenceMatcher(None, [norm(t, None) for t in text(ew, a)],
                                         [norm(t, scr) for t in text(mw, start)], autojunk=False)
            amap = {}
            for tag, i1, i2, j1, j2 in sm.get_opcodes():
                if tag == "equal":
                    amap.update({i1 + k: j1 + k for k in range(i2 - i1)})
            self.assertGreater(sm.ratio(), 0.75, name)
            checked = 0
            for i, w in enumerate(ew):
                t = target(w, a + 4 * i)
                if t is None or w >> 26 == 3 or i not in amap:
                    continue
                ti = (t - a) // 4
                if ti in amap:                                  # destino na parte igual: o mesmo destino na traducao
                    m = target(mw[amap[i]], start + 4 * amap[i])
                    self.assertEqual((m - start) // 4, amap[ti], f"{name}: desvio em 0x{a + 4 * i:08X}")
                    checked += 1
            self.assertGreater(checked, 10, name)
            ex2_calls = {ex2_call[(w & 0x03FFFFFF) << 2 | 0x80000000] for w in ew if w >> 26 == 3
                         and ((w & 0x03FFFFFF) << 2 | 0x80000000) in ex2_call}
            my_calls = {(w & 0x03FFFFFF) << 2 | 0x80000000 for w in mw if w >> 26 == 3}
            self.assertEqual(my_calls, ex2_calls - omitted[name], name)


if __name__ == "__main__":
    unittest.main()
