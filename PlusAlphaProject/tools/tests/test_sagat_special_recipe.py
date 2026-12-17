"""Testes de tools/sagat_special_recipe.py: a receita dos golpes especiais do Sagat no overlay do Ryu.

As partes puras usam os ids reais do conversor (constantes). As conferencias com o disco precisam de disc-a e disc-ex2 (e as
da traducao, do capstone) e sao puladas sem eles. O teste diferencial roda a rotina do EX2 e a traducao do alpha no
simulador MIPS de mips_sim.py, com o mesmo "motor" simulado, e compara as chamadas ao executavel e as lojas nos campos."""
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
import sagat_throw_recipe as TR  # noqa: E402
import ex2_to_alpha as T  # noqa: E402

IDS = {"ANIM_SHOT_HI": 0x345, "ANIM_SHOT_LO": 0x346, "ANIM_BLOW_L": 0x347, "ANIM_CRUSH": 0x348, "ANIM_FAKE": 0x354,
       "ANIM_BLOW_M": 0x359, "ANIM_BLOW_H": 0x35A, "ANIM_BLOW_S": 0x35B}
THROW_IDS = {"ANIM_PT": 0x31F, "ANIM_PV": 0x320, "ANIM_KT": 0x322, "ANIM_KV": 0x323, "ANIM_KLOOP_T": 0x349,
             "ANIM_KFIN_T": 0x34A, "ANIM_KLOOP_V": 0x34B, "ANIM_KFIN_V": 0x34C}
THROW_RECS = {0: 87, 1: 88, 2: 89, 0x11: 90}
HAVE_DISCS = T.DISC_A.is_file() and T.DISC_E.is_file()


def have_capstone():
    try:
        import capstone  # noqa: F401
        return True
    except ImportError:
        return False


def stock_image(side, fill=0xA5):
    """Janela do overlay do lado com as palavras originais que a receita confere (o resto, de enchimento)."""
    rec = S.Recipe(side, IDS)
    d = rec.d
    mem = S.ES.Mem()
    span = S.PAC_BASE[side] - S.OVL_BASE[side]
    mem.map(S.OVL_BASE[side], bytes([fill]) * span)
    for addr, new, old in rec.patches:
        mem.w32(addr, old)
    for addr, want in rec.guards:
        mem.w32(addr, want)
    return rec, mem, span


class Pure(unittest.TestCase):
    def test_both_sides_assemble_and_pass_the_static_checks(self):
        for side in (0, 1):
            rec = S.Recipe(side, IDS)
            self.assertEqual(S.static_problems(rec), [])
            self.assertEqual(rec.base, S.AREA + side * S.SIDE_DELTA)
            self.assertLessEqual(rec.end, S.PAC_BASE[side])
            self.assertGreaterEqual(rec.base, S.OVL_BASE[side] + S.SG_OVL_READ)
            throws = TR.Recipe(side, THROW_IDS, THROW_RECS)
            self.assertGreaterEqual(rec.base, throws.end)                       # nenhuma sobreposicao com os arremessos
            self.assertEqual(rec.base % 16, 0)

    def test_routines_are_contiguous_and_cover_the_code(self):
        rec = S.Recipe(0, IDS)
        pos = rec.base + S.DATA_BYTES
        for name in S.ROUTINES:
            a, b = rec.ranges[name]
            self.assertEqual(a, pos, name)
            self.assertGreater(b, a)
            pos = b
        self.assertEqual(pos, rec.end)

    def test_side_two_differs_only_where_an_overlay_address_is_an_operand(self):
        a, b = S.Recipe(0, IDS), S.Recipe(1, IDS)
        self.assertEqual(len(a.words), len(b.words))
        data = S.DATA_BYTES // 4
        self.assertEqual(a.words[:data], b.words[:data])                          # as tabelas de numeros nao mudam
        diff = [i for i, (x, y) in enumerate(zip(a.words, b.words)) if x != y]
        self.assertTrue(diff)
        for i in diff:
            self.assertGreaterEqual(i, data)
            self.assertIn(a.words[i] >> 26, (15, 9, 2, 3), hex(a.words[i]))      # lui, addiu (enderecos), j e jal (alvos)
        for (xa, na, oa), (xb, nb, ob) in zip(a.patches, b.patches):
            if xa in (S.ENTRY1, S.SEMPU_HANDLER, S.CRHK_ENTRY) or S.DISPATCH <= xa < S.DISPATCH + 0x40:    # ponteiros de overlay
                self.assertEqual((xb, nb, ob), (xa + S.SIDE_DELTA, na + S.SIDE_DELTA, oa + S.SIDE_DELTA))
            else:                                                                 # palavras de dados: so o endereco muda
                self.assertEqual((xb, nb, ob), (xa + S.SIDE_DELTA, na, oa))

    def test_patch_list_order_and_content(self):
        rec = S.Recipe(0, IDS)
        addrs = [a for a, _n, _o in rec.patches]
        self.assertEqual(addrs[:6], [0x800431B8, 0x800431BC, 0x800431F8, 0x800432AC, 0x800432D4, 0x80043320])   # tabelas primeiro
        self.assertEqual(addrs[-1], S.ENTRY1)                                     # a entrada 1 por ultimo
        dispatch = {a: (n, o) for a, n, o in rec.patches if S.DISPATCH <= a < S.DISPATCH + 0x40}
        self.assertEqual(sorted((a - S.DISPATCH) // 4 for a in dispatch), [0, 1, 3, 4, 9])
        for state, name in ((0, "thunk_hi"), (1, "blow"), (3, "crush"), (4, "thunk_lo"), (9, "fake")):
            new, old = dispatch[S.DISPATCH + 4 * state]
            self.assertEqual(new, rec.labels[name])
            self.assertEqual(old, S.DISPATCH_OLD[state])
        self.assertEqual(rec.patches[-1][1], rec.labels["decide"])
        self.assertEqual(rec.patches[-1][2], S.RYU_DECIDE)
        self.assertEqual(dict((a, (n, o)) for a, n, o in rec.patches)[0x800431F8], (0x0000F000, 0x0980F000))   # estado 8: mascara 0
        # Sempuu-Kyaku: o estado 0x12 do modo 0x12 recebe a rotina, a animacao e a linha do estado 4 (chute medio em pe)
        sempu = {a: (n, o) for a, n, o in rec.patches if a in (0x800432AC, 0x800432D4, 0x80043320)}
        self.assertEqual(sempu, {0x800432AC: (0x800447F8, 0x800449B8), 0x800432D4: (0x31B, 0x318),
                                 0x80043320: (0x0A040000, 0x0A0C2400)})
        # o estado 2 (contra-ataque) e os supers nao sao tocados
        self.assertNotIn(S.DISPATCH + 8, addrs)
        self.assertNotIn(S.DISPATCH + 4 * 5, addrs)

    def test_crouching_hard_kick_entry_points_to_the_no_cancel_stub(self):
        for side in (0, 1):
            rec = S.Recipe(side, IDS)
            d = rec.d
            by_addr = {a: (n, o) for a, n, o in rec.patches}
            self.assertEqual(S.CRHK_ENTRY, 0x80043290)
            self.assertEqual(by_addr[S.CRHK_ENTRY + d], (rec.labels["crhk"], 0x800447F8 + d))   # a generica (lado 2 relocada)
            self.assertLess(rec.patches.index((S.CRHK_ENTRY + d,) + by_addr[S.CRHK_ENTRY + d]),
                            rec.patches.index((S.DISPATCH + d,) + by_addr[S.DISPATCH + d]))     # antes do despacho dos especiais
            self.assertEqual(S.static_problems(rec), [])

    def test_crouching_hard_kick_stub_saturates_the_cancel_counter_only_for_anim_0x31E(self):
        rec = S.Recipe(0, IDS)
        generic = 0x800447F8
        for anim, counter, want in ((0x31E, 6, 0x7F), (0x31E, 0x85, 0xFF), (0x31B, 6, 6), (0x200, 0, 0)):
            sim = mips_sim.Sim()
            sim.load(rec.base, struct.pack(f"<{len(rec.words)}I", *rec.words))
            sim.poke(FIGHTER + 0x1D6, 2, anim)
            sim.poke(FIGHTER + 0x1521, 1, counter)
            sim.r[4] = FIGHTER
            sim.r[31] = mips_sim.END
            pc = rec.labels["crhk"]
            for _ in range(20):
                pc = sim.step(pc)
                if pc == generic:
                    break
            self.assertEqual(pc, generic)                                      # sempre segue para a rotina generica
            self.assertEqual(sim.r[4], FIGHTER)                                # a0 e ra intactos
            self.assertEqual(sim.r[31], mips_sim.END)
            self.assertEqual(sim.rd(FIGHTER + 0x1521, 1), want)

    def test_only_two_ryu_code_words_are_swapped_and_both_become_nop(self):
        for side in (0, 1):
            rec = S.Recipe(side, IDS)
            nops = [(a, n, o) for a, n, o in rec.patches if n == 0]
            self.assertEqual(nops, [(S.HOLD_Y_STORE + rec.d, 0, 0xA6220016), (S.LAUNCH_AE_STORE + rec.d, 0, 0xA62300AE)])
            code = [a for a, _n, _o in rec.patches if S.BALL_FN[0] + rec.d <= a < S.BALL_FN[1] + rec.d]
            self.assertEqual(code, [a for a, _n, _o in nops])                   # nada mais na rotina da bola
            self.assertTrue(rec.patches.index(nops[0]) < len(rec.patches) - 1 - 5)   # antes do despacho e da entrada 1

    def test_apply_is_idempotent_and_touches_only_the_area_and_the_listed_words(self):
        for side in (0, 1):
            rec, mem, span = stock_image(side)
            before = mem.read(S.OVL_BASE[side], span)
            rec.apply(mem)
            once = mem.read(S.OVL_BASE[side], span)
            rec.apply(mem)
            self.assertEqual(once, mem.read(S.OVL_BASE[side], span))
            changed = {i for i in range(span) if once[i] != before[i]}
            ok = set(range(rec.base - S.OVL_BASE[side], rec.end - S.OVL_BASE[side]))
            ok |= {a - S.OVL_BASE[side] + k for a, _n, _o in rec.patches for k in range(4)}
            self.assertLessEqual(changed, ok)
            self.assertTrue(any(i < rec.base - S.OVL_BASE[side] for i in changed))   # (as trocas existem)

    def test_guard_refuses_a_foreign_word(self):
        for target in ("patch", "guard"):
            rec, mem, _span = stock_image(0)
            addr = (rec.patches[3][0] if target == "patch" else rec.guards[0][0])
            mem.w32(addr, 0x80012345)
            with self.assertRaises(ValueError):
                rec.apply(mem)
            self.assertEqual(mem.r32(rec.base), 0xA5A5A5A5)                       # nada foi gravado

    def test_ids_are_immediates_of_the_code(self):
        rec = S.Recipe(0, IDS)
        code = rec.words[S.DATA_BYTES // 4:]
        for name in ("ANIM_SHOT_HI", "ANIM_SHOT_LO", "ANIM_CRUSH", "ANIM_FAKE", "ANIM_BLOW_H", "ANIM_BLOW_S"):
            self.assertTrue(any(w >> 26 == 9 and (w & 0xFFFF) == IDS[name] and (w >> 21 & 31) == 0 for w in code), name)
        blow_id = rec.words[S.OFF["BLOW_ID"] // 4:S.OFF["BLOW_ID"] // 4 + 2]
        self.assertEqual(blow_id[0] & 0xFFFF, IDS["ANIM_BLOW_L"])
        self.assertEqual(blow_id[0] >> 16, IDS["ANIM_BLOW_M"])
        self.assertEqual(blow_id[1] & 0xFFFF, IDS["ANIM_BLOW_H"])

    def test_other_ids_change_the_words(self):
        a = S.Recipe(0, IDS)
        b = S.Recipe(0, {**IDS, "ANIM_FAKE": 0x360})
        self.assertNotEqual(a.words, b.words)
        self.assertEqual(a.ranges, b.ranges)

    def test_data_layout_does_not_overlap_and_fits(self):
        spans = []
        sizes = {"LINES_SHOT": 24, "ROW_BLOW": 48, "ROW_CRUSH": 48, "SLIDE_BLOW": 12, "X_CRUSH": 20, "Y_CRUSH": 80,
                 "REL_FRAME": 3, "PAUSE": 3, "BLOW_ID": 6, "CMD_236K": 12, "CMD_421P": 12, "SCRATCH": S.SCRATCH_BYTES}
        self.assertEqual(set(sizes), set(S.OFF))
        for name, size in sizes.items():
            self.assertEqual(S.OFF[name] % 4, 0, name)
            spans.append((S.OFF[name], S.OFF[name] + size, name))
        spans.sort()
        for (a0, a1, n0), (b0, _b1, n1) in zip(spans, spans[1:]):
            self.assertLessEqual(a1, b0, f"{n0} sobrepoe {n1}")
        self.assertLessEqual(spans[-1][1], S.DATA_BYTES)
        self.assertEqual(S.OFF["SCRATCH"] + S.SCRATCH_BYTES, S.DATA_BYTES)
        self.assertEqual(len(S.pack_lines(S.LINES_SHOT)), 24)
        self.assertEqual(len(S.pack_rows(S.ROW_BLOW + S.ROW_CRUSH)), 96)
        self.assertEqual(len(S.pack_pairs32(S.Y_CRUSH)), 80)
        self.assertEqual(len(S.pack_pairs16(S.X_CRUSH)), 20)
        self.assertEqual(sorted(S.SCRATCH_FIELDS.values()), sorted(set(S.SCRATCH_FIELDS.values())))
        for off in S.SCRATCH_FIELDS.values():
            self.assertTrue(0 <= off < S.SCRATCH_BYTES and off % 4 == 0)

    def test_roteiros_are_sorted_and_end_in_the_99_frame_sentinel(self):
        for tab in (S.SLIDE_BLOW, S.X_CRUSH, S.Y_CRUSH):
            frames = [f for f, _v in tab]
            self.assertEqual(frames, sorted(frames))
            self.assertEqual(frames[-1], 99)

    def test_vector_access_is_reported_by_the_static_check(self):
        rec = S.Recipe(0, IDS)
        start, _end = rec.ranges["blow"]
        i = (start - rec.base) // 4 + 10
        saved = rec.words[i]
        rec.words[i] = 0x8E020000 | 0x1378                                       # lw v0,0x1378(s0)
        self.assertTrue(any("vetor do motor" in p for p in S.routine_problems(rec, "blow")))
        rec.words[i] = saved
        self.assertEqual(S.routine_problems(rec, "blow"), [])

    def test_only_the_shot_uses_the_two_hadouken_fields_of_the_vector(self):
        rec = S.Recipe(0, IDS)
        for name in S.ROUTINES:
            offs = set()
            for w in rec.routine_words(name):
                if w >> 26 in (0x20, 0x21, 0x23, 0x24, 0x25, 0x28, 0x29, 0x2B, 9):
                    if S.VECTOR_RANGE[0] <= (w & 0xFFFF) < S.VECTOR_RANGE[1]:
                        offs.add(w & 0xFFFF)
            self.assertEqual(offs, {0x139C, 0x13A0} if name == "shot" else set(), name)
        start, _end = rec.ranges["shot"]
        i = (start - rec.base) // 4 + 12
        saved = rec.words[i]
        rec.words[i] = 0x8E220000 | 0x13A4                                       # lw v0,0x13a4(s1)
        self.assertTrue(any("vetor do motor" in p for p in S.routine_problems(rec, "shot")))
        rec.words[i] = saved

    def test_load_delay_and_delay_slot_checks_see_a_hazard(self):
        rec = S.Recipe(0, IDS)
        start, _end = rec.ranges["fake"]
        i = (start - rec.base) // 4 + 8
        saved = rec.words[i:i + 2]
        rec.words[i:i + 2] = [0x8E020000, 0x00421021]                            # lw v0,0(s0) ; addu v0,v0,v0
        self.assertTrue(any("atraso de carga" in p for p in S.routine_problems(rec, "fake")))
        rec.words[i:i + 2] = saved
        j = (rec.ranges["decide"][0] - rec.base) // 4 + 4
        saved = rec.words[j]
        rec.words[j] = 0x08000000 | (rec.labels["decide"] >> 2 & 0x03FFFFFF)     # j no atraso do jal
        self.assertTrue(any("atraso de desvio" in p for p in S.routine_problems(rec, "decide")))
        rec.words[j] = saved
        self.assertEqual(S.static_problems(rec), [])

    def test_assembler_encodings(self):
        words, labels = S.asm("a:\n    bgez v0, b\n    nop\n    bltz v1, a\n    nop\n    bgtz a0, b\n    nop\n    blez a1, b\n"
                              "    negu v0, v1\nb:\n    nop\n", 0x8004D000, {})
        self.assertEqual(words[0], 0x04410000 | 7)                                # bgez v0, b (7 palavras depois do atraso)
        self.assertEqual(words[2], 0x04600000 | (-3 & 0xFFFF))                    # bltz v1, a
        self.assertEqual(words[4], 0x1C800000 | 3)                                # bgtz a0, b
        self.assertEqual(words[6], 0x18A00000 | 1)                                # blez a1, b
        self.assertEqual(words[7], 0x00031023)                                    # negu v0,v1 = subu v0,zero,v1
        with self.assertRaises(ValueError):
            S.asm("beq zero, zero, 0x90000000", 0x8004D000, {})
        with self.assertRaises(ValueError):
            S.asm("x:\nx:\n nop", 0x8004D000, {})

    def test_thunks_set_the_scratch_flag_and_animation(self):
        rec = S.Recipe(0, IDS)
        scr = rec.base + S.OFF["SCRATCH"]
        for name, low, anim in (("thunk_hi", 0, IDS["ANIM_SHOT_HI"]), ("thunk_lo", 1, IDS["ANIM_SHOT_LO"])):
            sim = mips_sim.Sim()
            sim.load(rec.base, struct.pack(f"<{len(rec.words)}I", *rec.words))
            sim.stubs[rec.labels["shot"]] = lambda s: 0                         # `j shot`: so confere o salto
            sim.poke(scr + S.SCRATCH_FIELDS["SC_FLAG"], 4, 0x77)
            pc = rec.labels[name]
            sim.r[31] = mips_sim.END
            for _ in range(20):
                pc = sim.step(pc)
                if pc == rec.labels["shot"]:
                    break
            self.assertEqual(pc, rec.labels["shot"])
            self.assertEqual(sim.rd(scr + S.SCRATCH_FIELDS["SC_FLAG"], 4), low)
            self.assertEqual(sim.rd(scr + S.SCRATCH_FIELDS["SC_ANIM"], 4), anim)


# --- Comportamento no simulador (a decisao e a bola) ---------------------------------------------------------------------
FIGHTER = 0x80200000
OTHER = 0x80201000


def sim_for(rec, fighter_fields=None):
    sim = mips_sim.Sim()
    sim.load(rec.base, struct.pack(f"<{len(rec.words)}I", *rec.words))
    sim.watch = (FIGHTER, FIGHTER + 0x2000)
    f = {0x68: (4, OTHER), 0x1513: (1, 0), 0x1514: (1, 0), 0x1515: (1, 10), 0x70: (2, 0)}
    f.update(fighter_fields or {})
    for off, (n, v) in f.items():
        sim.poke(FIGHTER + off, n, v)
    return sim


def decide_world(sim, rec, matches, perm=True, slot=0x80300000):
    """Registra os stubs da decisao; `matches` {contador: forca}: o matcher casa quando o contador esta na lista."""
    log = []
    sim.stubs[S.RYU_DECIDE + rec.d] = lambda s: log.append(("ryu", s.r[4])) or 0

    def match(s):
        counter = s.r[5] - FIGHTER
        table = s.r[6]
        log.append(("match", counter, table, s.rd(s.r[29] + 0x10, 4)))
        if counter in matches:
            s.poke(s.r[7], 1, matches[counter])
            return 0x10000 | 1
        return 0
    sim.stubs[S.F_MATCH] = match
    sim.stubs[S.F_PERM] = lambda s: log.append(("perm", s.r[5], s.r[6])) or int(perm)
    sim.stubs[S.F_SETMODE] = lambda s: log.append(("mode", s.r[5])) or 0
    sim.stubs[S.F_SLOT] = lambda s: log.append(("slot", s.r[4])) or slot
    return log


class Behavior(unittest.TestCase):
    def setUp(self):
        self.rec = S.Recipe(0, IDS)
        self.cmd236k = self.rec.base + S.OFF["CMD_236K"]
        self.cmd421p = self.rec.base + S.OFF["CMD_421P"]

    def run_decide(self, matches, fields=None, perm=True, slot=0x80300000, mem=None):
        sim = sim_for(self.rec, fields)
        for a, n, v in (mem or ()):
            sim.poke(a, n, v)
        log = decide_world(sim, self.rec, matches, perm, slot)
        sim.call(self.rec.labels["decide"], [FIGHTER])
        return sim, log

    def test_ryu_decision_runs_first_with_the_fighter_and_nothing_fires_without_a_match(self):
        sim, log = self.run_decide({})
        self.assertEqual(log[0], ("ryu", FIGHTER))
        self.assertEqual([e[0] for e in log], ["ryu", "match", "match"])
        self.assertEqual(sim.rd(FIGHTER + 0x1517, 1), 0)
        self.assertFalse([e for e in sim.events if e[0] == "st"])                 # nenhuma loja no lutador
        # contadores e tabelas: 236+K no +0x1364, 421+P no +0x1368; prioridades 0xF e 0x10
        self.assertEqual([(e[1], e[2], e[3]) for e in log[1:]], [(0x1364, self.cmd236k, 0xF), (0x1368, self.cmd421p, 0x10)])

    def test_236k_fires_state_4_with_the_strength_and_the_bar_gain(self):
        sim, log = self.run_decide({0x1364: 2})
        self.assertEqual([e[0] for e in log], ["ryu", "match", "perm", "slot", "mode"])
        self.assertEqual(log[2], ("perm", 6, 4))
        self.assertEqual(log[4], ("mode", 0x13))
        self.assertEqual((sim.rd(FIGHTER + 0x1517, 1), sim.rd(FIGHTER + 0x1518, 1)), (4, 2))
        self.assertEqual(sim.rd(FIGHTER + 0x1515, 1), 10)                         # sem a bandeira 0x801D39C4: sem ganho
        # com o adversario valido e a bandeira 0x801D39C4 ligada, +3 e teto 0x96
        sim, _ = self.run_decide({0x1364: 0}, {0x1515: (1, 0x95)}, mem=[(OTHER + 0x1514, 1, 0), (0x801D39C4, 2, 1)])
        self.assertEqual(sim.rd(FIGHTER + 0x1515, 1), 0x96)
        sim, _ = self.run_decide({0x1364: 0}, mem=[(OTHER + 0x1514, 1, 0), (0x801D39C4, 2, 1)])
        self.assertEqual(sim.rd(FIGHTER + 0x1515, 1), 13)
        sim, _ = self.run_decide({0x1364: 0}, mem=[(OTHER + 0x1514, 1, 0xFF), (0x801D39C4, 2, 1)])
        self.assertEqual(sim.rd(FIGHTER + 0x1515, 1), 10)                         # adversario 0xFF: sem ganho
        sim, _ = self.run_decide({0x1364: 0}, mem=[(OTHER + 0x1514, 1, 0), (0x801D39C4, 2, 0)])
        self.assertEqual(sim.rd(FIGHTER + 0x1515, 1), 10)                         # bandeira desligada: sem ganho

    def test_236k_in_the_air_or_without_permission_or_without_a_free_ball_does_not_fire(self):
        for kw in ({"fields": {0x1513: (1, 3)}}, {"perm": False}, {"slot": 0}):
            sim, log = self.run_decide({0x1364: 1}, **kw)
            self.assertEqual(sim.rd(FIGHTER + 0x1517, 1), 0, kw)
            self.assertNotIn(("mode", 0x13), log, kw)
            self.assertEqual(log[-1][0], "match", kw)                              # cai no bloco do Fake (que nao casou)

    def test_ball_slot_rule_matches_the_hadouken_of_ryu(self):
        rec = self.rec
        # o objeto livre tem +0x10BE = 0; o outro da dupla fica em 0x801DF158 + 1 * 0x10C4 (lado 0)
        other = 0x801DF158 + 0x10C4
        shot = rec.base + S.OFF["LINES_SHOT"]
        # (+0, +3, linha de parametros +0x10B8 do outro, deixa criar?): so um Tiger Shot vivo (linha de LINES_SHOT) recusa; o
        # Tiger Cannon (linha propria, fora) convive com o Shot, como no EX2; o bit 7 ainda libera, como no Ryu
        for byte0, byte3, row, ok in ((0, 0, 0, True), (2, 0, shot, False), (2, 0, shot + 8, False), (2, 0, shot + 16, False),
                                      (2, 0x80, shot, True), (2, 0, shot + 24, True), (2, 0, shot - 8, True),
                                      (2, 0, 0x8004DD00, True)):
            sim = sim_for(rec)
            sim.stubs[S.F_SLOT] = lambda s: 0x80300000
            sim.poke(0x80300000 + 0x10BE, 1, 0)
            sim.poke(other, 1, byte0)
            sim.poke(other + 3, 1, byte3)
            sim.poke(other + 0x10B8, 4, row)
            sim.call(rec.labels["ball_slot"], [FIGHTER])
            self.assertEqual(sim.r[2], 0x80300000 if ok else 0, (byte0, byte3, hex(row)))
        sim = sim_for(rec)
        sim.stubs[S.F_SLOT] = lambda s: 0                                          # nenhum objeto livre
        sim.call(rec.labels["ball_slot"], [FIGHTER])
        self.assertEqual(sim.r[2], 0)
        # lado 1 (bit 0 de +0x70): o outro objeto fica depois de 0x2188
        sim = sim_for(rec, {0x70: (2, 1)})
        sim.stubs[S.F_SLOT] = lambda s: 0x80300000
        sim.poke(0x80300000 + 0x10BE, 1, 1)                                       # o livre e o de indice 1: o outro e o 0
        sim.poke(0x801DF158 + 0x2188, 1, 3)
        sim.poke(0x801DF158 + 0x2188 + 0x10B8, 4, shot + 8)                       # (o outro e um Tiger Shot)
        sim.call(rec.labels["ball_slot"], [FIGHTER])
        self.assertEqual(sim.r[2], 0)

    def test_421p_fires_state_9_without_bar_gain_and_after_the_ground_block(self):
        sim, log = self.run_decide({0x1368: 1}, mem=[(OTHER + 0x1514, 1, 0), (0x801D39C4, 2, 1)])
        self.assertEqual([e[0] for e in log], ["ryu", "match", "match", "perm", "mode"])
        self.assertEqual(log[3], ("perm", 6, 9))
        self.assertEqual((sim.rd(FIGHTER + 0x1517, 1), sim.rd(FIGHTER + 0x1518, 1)), (9, 1))
        self.assertEqual(sim.rd(FIGHTER + 0x1515, 1), 10)
        # em dois golpes casados no mesmo quadro, so o do Ground (primeiro) dispara e o Fake nem e testado
        sim, log = self.run_decide({0x1364: 0, 0x1368: 1})
        self.assertEqual(sim.rd(FIGHTER + 0x1517, 1), 4)
        self.assertEqual([e[0] for e in log].count("match"), 1)

    def test_decide_keeps_the_stack_and_saved_registers(self):
        sim = sim_for(self.rec)
        decide_world(sim, self.rec, {0x1364: 1})
        for n in (16, 31):
            sim.r[n] = 0xABC0 + n
        sp = 0x801FF000
        sim.call(self.rec.labels["decide"], [FIGHTER], sp=sp)
        self.assertEqual((sim.r[16], sim.r[29]), (0xABC0 + 16, sp))

    def shot_run(self, low, strength, ticks=60):
        rec = self.rec
        sim = sim_for(rec, {0x1518: (1, strength), 0x1519: (1, 0), 0x1517: (1, 4 if low else 0)})
        log = []
        names = {S.F_ANIM: "ANIM", S.F_ADV: "ADV", S.F_TURN: "TURN", S.F_ZERO: "ZERO", S.F_POS: "POS",
                 S.F_VOICE: "VOICE", S.F_ANIMAT: "ANIMAT", S.F_POSTURE: "POSTURE", S.F_NEWOBJ: "NEWOBJ"}
        state = {"frame": 0}

        def adv(s):
            state["frame"] += 1
            s.poke(FIGHTER + 0x1DA, 2, state["frame"])
            return 0

        def stub(name):
            def f(s):
                log.append((name, s.r[4], s.r[5], s.r[6], s.r[7], state["frame"]))
                if name == "ANIM":
                    state["frame"] = 0
                    s.poke(FIGHTER + 0x1DA, 2, 0)
                return 0
            return f
        for a, n in names.items():
            sim.stubs[a] = stub(n)
        sim.stubs[S.F_ADV] = lambda s: (log.append(("ADV", s.r[4], 0, 0, 0, state["frame"])), adv(s))[1]
        sim.stubs[S.F_SLOT] = lambda s: 0x80300000
        entry = rec.labels["thunk_lo" if low else "thunk_hi"]
        for _ in range(ticks):
            sim.call(entry, [FIGHTER])
        return sim, log

    def test_shot_creates_the_ball_with_the_own_row_height_and_sprite_fix(self):
        for low in (0, 1):
            for strength in (0, 1, 2):
                sim, log = self.shot_run(low, strength)
                obj = 0x80300000
                created = [e for e in log if e[0] == "NEWOBJ"]
                self.assertEqual(len(created), 1)
                self.assertEqual(created[0][1:5], (obj, FIGHTER, 0, strength))
                self.assertEqual(created[0][5], 6)                                # no quadro 6
                line = self.rec.base + S.OFF["LINES_SHOT"] + 8 * strength
                self.assertEqual(sim.rd(obj + 0x10B8, 4), line)                   # linha propria, nao a do Ryu
                self.assertEqual(sim.rd(S.HEIGHT_HW, 2), (59 if low else -104) & 0xFFFF)
                self.assertEqual(sim.rd(obj + 3, 1), 0)
                # esfera de choque bola x bola do EX2 (lida pelo gancho do plugin): dy = +0x20 so no alto, raio 0x30 nos dois
                self.assertEqual((sim.rb(obj + 0x10C2), sim.rb(obj + 0x10C3)), (0 if low else 0x20, 0x30))
                self.assertEqual(sim.rd(obj + 0xAE, 2), 15 if low else 41)         # o desenho vai ao punho: colisao + 0xAE
                u16 = mips_sim.s16(sim.rd(S.HEIGHT_HW, 2))
                self.assertEqual(-0x130 + u16 + mips_sim.s16(sim.rd(obj + 0xAE, 2)), -230 if low else -367)   # desenho no punho
                self.assertEqual(-0x130 + u16, -245 if low else -408)             # a colisao continua onde estava
                self.assertEqual(mips_sim.s16(sim.rd(obj + 0x16, 2)), -245 if low else -408)   # y da bola ja na criacao
                self.assertEqual(sim.rd(FIGHTER + 0x1513, 1), low)                # 1 = agachado (como o EX2)
                self.assertEqual(sim.rd(FIGHTER + 0x139C, 4), S.REL_FRAME[strength])
                self.assertEqual(sim.rd(FIGHTER + 0x13A0, 4), 1)                  # sinal de soltura ligado no quadro 0xC
                anim = IDS["ANIM_SHOT_LO" if low else "ANIM_SHOT_HI"]
                self.assertEqual([e[2] for e in log if e[0] == "ANIM"], [anim])
                self.assertIn(("ANIMAT", FIGHTER, anim, 0x1B), [e[:4] for e in log if e[0] == "ANIMAT"])

    def test_shot_without_a_free_ball_does_not_create_one(self):
        rec = self.rec
        sim = sim_for(rec, {0x1518: (1, 1)})
        for a in (S.F_ANIM, S.F_ADV, S.F_TURN, S.F_ZERO, S.F_POS, S.F_VOICE, S.F_ANIMAT, S.F_POSTURE):
            sim.stubs[a] = lambda s: 0
        calls = []
        sim.stubs[S.F_NEWOBJ] = lambda s: calls.append(1) or 0
        sim.stubs[S.F_SLOT] = lambda s: 0
        frame = [0]

        def adv(s):
            frame[0] += 1
            s.poke(FIGHTER + 0x1DA, 2, frame[0])
            return 0
        sim.stubs[S.F_ADV] = adv
        for _ in range(40):
            sim.call(rec.labels["thunk_hi"], [FIGHTER])
        self.assertEqual(calls, [])
        self.assertEqual(sim.rd(S.HEIGHT_HW, 2), 0)                               # e a altura nem foi tocada


# --- A bola do Tiger Shot, quadro a quadro, na ordem do jogo (dono primeiro, bola depois) -----------------------------------
BALL = 0x80300000
BALL_STUBS_ZERO = (S.F_TURN, S.F_ZERO, S.F_POS, S.F_VOICE, S.F_ANIMAT, S.F_POSTURE, S.F_VEL,
                   0x80194990, 0x801948DC, 0x801945F8, 0x801946C8, 0x8014F218, 0x8014FD54, 0x8014F518, 0x8014FE30,
                   0x80150318, 0x80159FD8, 0x8019CA30, 0x8019EFD0)
BALL_DRAW = 0x8014E460                      # monta o sprite: y desenhado = +0x16 + +0xAE da bola (0x8014E4D8..0x8014E4E4)
BALL_FN = 0x8004B154                        # handler do tipo 0: 0x8004B35C (inicio) e 0x8004B528 (espera/lancamento/voo)
OWNER_Y = 0x80                              # y do dono (positivo, para pegar erro de sinal)


def ball_timeline(files, side, low, strength, legacy, bone_y, ticks=45):
    """Roda o `shot` traduzido (dono) e o handler da bola do overlay de `side`, nesta ordem a cada quadro (0x8010B75C: os
    lutadores; 0x8010B77C: 0x8012CB5C -> as bolas). `legacy` = como era antes: sem as duas trocas de `nop` e sem a escrita
    da bola ao nascer (o dono so gravava +0xAE nos subestados 3 e 4). Os ossos das maos (matrizes do dono em +0x784 e
    +0xA84, GTE) tem y = bone_y(quadro). Devolve {"born", "release", "launch", "draws": [(quadro, y, +0xAE, +5)]}."""
    rec = S.Recipe(side, IDS)
    d = rec.d
    mem = TR.stock_mem(side, files)
    rec.apply(mem)
    sim = mips_sim.SimFull()
    sim.load(S.OVL_BASE[side], mem.read(S.OVL_BASE[side], S.PAC_BASE[side] - S.OVL_BASE[side]))
    if legacy:
        sim.poke(S.HOLD_Y_STORE + d, 4, S.HOLD_Y_OLD)
        sim.poke(S.LAUNCH_AE_STORE + d, 4, S.LAUNCH_AE_OLD)
    for off, (n, v) in {0x68: (4, OTHER), 0x1513: (1, 0), 0x1514: (1, 0), 0x1515: (1, 10), 0x70: (2, side),
                        0x1518: (1, strength), 0x1519: (1, 0), 0x1517: (1, 4 if low else 0), 0x1512: (1, 0x13),
                        0x16: (2, OWNER_Y)}.items():
        sim.poke(FIGHTER + off, n, v)
    sim.poke(0x801D3518, 2, 0x2000)                                  # distancia da camera (o voo nao termina a bola)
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

    def newobj(s):                                                   # 0x8014E3C4, so os campos que a bola e o dono usam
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
    for a in BALL_STUBS_ZERO:
        sim.stubs[a] = lambda s: 0
    sim.stubs.update({S.F_ADV: adv, S.F_ANIM: anim, S.F_NEWOBJ: newobj, S.F_SLOT: lambda s: BALL, BALL_DRAW: draw})
    entry = rec.labels["thunk_lo" if low else "thunk_hi"]
    release = None
    for t in range(ticks):
        st["tick"] = t
        sim.call(entry, [FIGHTER])                                   # o dono corre primeiro
        if st["born"] is None:
            continue
        if legacy and t == st["born"]:                               # o dono antigo nao gravava nada na bola ao cria-la
            sim.poke(BALL + 0xAE, 2, 0)
            sim.poke(BALL + 0x16, 2, OWNER_Y)
        if release is None and sim.rd(FIGHTER + 0x13A0, 4):
            release = t
        for off in (0x784, 0xA84):                                   # pose do dono neste quadro: identidade + translacao
            for k, v in enumerate((0x1000, 0, 0x1000, 0, 0x1000)):
                sim.poke(FIGHTER + off + 4 * k, 4, v)
            for k, v in enumerate((5, bone_y(t) & 0xFFFFFFFF, 7)):
                sim.poke(FIGHTER + off + 0x14 + 4 * k, 4, v)
        sim.call(BALL_FN + d, [BALL])                                # depois a bola, no mesmo quadro
    launch = next((q for q, _y, _ae, state in draws if state), None)
    return {"born": st["born"], "release": release, "launch": launch, "draws": draws}


# --- Disco real ---------------------------------------------------------------------------------------------------------
EX2_CALLS = {0x8013DC94: "ANIM", 0x8013DEC8: "ANIMAT", 0x8013ECEC: "ADV", 0x801A776C: "VEL", 0x801A788C: "ZERO",
             0x801A78B0: "INTEG", 0x801A7AB0: "CLAMP", 0x801A7B18: "SCRIPT", 0x801A76B4: "POSTURE", 0x801A7C64: "TURN",
             0x801A8CF4: "POS", 0x801A80CC: "FACE", 0x801ABCB4: "LAND", 0x801B6488: "VOICE", 0x801B6B04: "SFX",
             0x8019AED4: "NEWOBJ"}
AL_CALLS = {S.F_ANIM: "ANIM", S.F_ANIMAT: "ANIMAT", S.F_ADV: "ADV", S.F_VEL: "VEL", S.F_ZERO: "ZERO", S.F_INTEG: "INTEG",
            S.F_CLAMP: "CLAMP", S.F_SCRIPT: "SCRIPT", S.F_POSTURE: "POSTURE", S.F_TURN: "TURN", S.F_POS: "POS",
            S.F_FACE: "FACE", S.F_LAND: "LAND", S.F_VOICE: "VOICE", 0x801690D4: "SFX", S.F_NEWOBJ: "NEWOBJ",
            S.F_SLOT: "SLOT"}
EX2_ID = {0x317: "SHOT_HI", 0x318: "SHOT_HI", 0x319: "SHOT_HI", 0x31A: "SHOT_LO", 0x31B: "SHOT_LO", 0x31C: "SHOT_LO",
          0x31D: "BLOW_L", 0x31E: "BLOW_M", 0x31F: "BLOW_H", 0x339: "BLOW_S", 0x320: "CRUSH", 0x321: "CRUSH",
          0x322: "CRUSH", 0x338: "FAKE"}
AL_ID = {0x345: "SHOT_HI", 0x346: "SHOT_LO", 0x347: "BLOW_L", 0x359: "BLOW_M", 0x35A: "BLOW_H", 0x35B: "BLOW_S",
         0x348: "CRUSH", 0x354: "FAKE"}
EX2_FIELDS = {5: "sub", 0x17AB: "posture", 0x70: "flags", 0x17B1: "hitgroup", 0x17B2: "inv2", 0x17B4: "inv4", 0x12: "x",
              0x1A: "z", 0x14: "y", 0x40: "vx", 0x44: "drag", 0x2C: "vy", 0x38: "grav", 0x1700: "release",
              0x1704: "release_frame"}
AL_FIELDS = {5: "sub", 0x1513: "posture", 0x70: "flags", 0x1519: "hitgroup", 0x151A: "inv2", 0x151C: "inv4", 0x12: "x",
             0x1A: "z", 0x14: "y", 0x40: "vx", 0x44: "drag", 0x2C: "vy", 0x38: "grav", 0x13A0: "release",
             0x139C: "release_frame"}
ANIM_LEN = 70


class World:
    """O motor simulado, igual nos dois lados: o bastante para as rotinas andarem por todos os subestados. Cada chamada ao
    executavel vira um evento; a posicao e a velocidade seguem um modelo simples (a subida do Blow e do Crush chega ao apice
    e ao pouso)."""

    def __init__(self, sim, frame, flags, posture, calls, ids):
        self.sim, self.frame, self.flags, self.posture, self.ids = sim, frame, flags, posture, ids
        self.stop = False
        for a, name in calls.items():
            sim.stubs[a] = (lambda n: lambda s: self.call(n))(name)

    def g(self, off, n=4):
        return {4: mips_sim.s32, 2: mips_sim.s16, 1: lambda x: x}[n](self.sim.rd(FIGHTER + off, n))

    def p(self, off, n, v):
        self.sim.poke(FIGHTER + off, n, v)

    def adv(self):
        fr = self.g(self.frame, 2) + 1
        self.p(self.frame, 2, fr)
        if fr >= ANIM_LEN:
            self.p(self.flags, 1, self.g(self.flags, 1) | 1)

    def integ(self):
        vy = self.g(0x2C)
        self.p(0x14, 4, self.g(0x14) - (vy >> 16))
        self.p(0x2C, 4, vy + self.g(0x38))

    def call(self, name):
        r, ev = self.sim.r, self.sim.events
        a1, a2, a3 = r[5], r[6], r[7]
        if name == "ANIM":
            ev.append(("call", name, self.ids.get(a1, hex(a1))))
            self.p(self.frame, 2, 0)
            self.p(self.flags, 1, self.g(self.flags, 1) & ~1)
        elif name == "ANIMAT":
            ev.append(("call", name, self.ids.get(a1, hex(a1)), a2))
            self.p(self.frame, 2, a2)
            self.p(self.flags, 1, self.g(self.flags, 1) & ~1)
        elif name == "ADV":
            ev.append(("call", name))
            self.adv()
        elif name == "SCRIPT":                                   # avanca o quadro, acha a velocidade na tabela e integra
            ev.append(("call", name))
            self.adv()
            idx = self.sim.rb(a2)
            if mips_sim.s16(self.sim.rd(a1 + 4 * idx, 2)) < self.g(self.frame, 2):
                idx += 1
                self.sim.poke(a2, 1, idx)
            self.p(0x40, 4, mips_sim.s16(self.sim.rd(a1 + 4 * idx + 2, 2)))
            self.integ()
        elif name == "INTEG":
            ev.append(("call", name))
            self.integ()
        elif name == "ZERO":
            ev.append(("call", name))
            for off in (0x40, 0x44, 0x2C, 0x38):
                self.p(off, 4, 0)
        elif name == "LAND":
            ev.append(("call", name))
            if self.g(0x2C) <= 0 and self.g(0x14) >= 0:
                for off in (0x38, 0x2C, 0x14):
                    self.p(off, 4, 0)
                self.p(self.posture, 1, 0)
                return 1
            return 0
        elif name == "POSTURE":
            ev.append(("call", name))
            self.stop = True
        elif name in ("TURN", "FACE"):
            ev.append(("call", name, a1))
        elif name == "VOICE":
            ev.append(("call", name, a1))                        # o indice de voz e o id do lutador mudam de proposito
        elif name == "NEWOBJ":
            ev.append(("call", name, a3))
        elif name == "SLOT":
            return 0x80300000
        else:                                                    # VEL, CLAMP, POS, SFX
            ev.append(("call", name))
        return 0


def normalize(events, fields):
    out = []
    for e in events:
        if e[0] == "tick":
            out.append(e)
        elif e[0] == "call":
            if e[1] not in ("SFX", "SLOT"):                      # o som 0x2A do Shot e o teste da bola (SLOT) so existem de um lado
                out.append(e)
        elif e[0] == "st":
            name = fields.get(e[1])
            if name is not None:
                v = e[3]
                out.append(("st", name, "X" if name in ("inv2", "inv4") else v & 0xFFFF if name == "flags" else v))
    return out


@unittest.skipUnless(HAVE_DISCS, "precisa de disc-a e disc-ex2")
class RealDiscs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = TR.load_files()
        cls.ids, cls.recs = S.special_inputs(cls.files["ryu_pac"], cls.files["sag_pac"])

    def test_check_passes(self):
        self.assertTrue(S.check(self.files))

    def test_throw_check_still_passes_and_its_header_is_unchanged(self):
        self.assertTrue(TR.check(self.files))
        header = (TOOLS.parent / "extra_mods" / "extra_characters" / "sagat" / "sagat_throw_recipe.h").read_text(encoding="utf-8")
        self.assertEqual(header, TR.emit_header(self.files))

    def test_ids_and_records_are_the_expected_ones(self):
        self.assertEqual(self.ids, IDS)
        self.assertEqual(self.recs, list(range(92, 101)))
        self.assertGreater(min(self.recs), max(TR.throw_inputs(self.files["ryu_pac"], self.files["sag_pac"])[1].values()))

    def test_committed_header_is_current(self):
        header = (TOOLS.parent / "extra_mods" / "extra_characters" / "sagat" / "sagat_special_recipe.h").read_text(encoding="utf-8")
        self.assertEqual(header, S.emit_header(self.files))

    def test_header_keeps_no_game_bytes_but_the_computed_words(self):
        text = S.emit_header(self.files)
        self.assertEqual(len(re.findall(r"static const uint32_t sp_block_side", text)), 2)
        for needle in ("sp_expect_anim", "sp_expect_rec", "sp_guards_side1", "sp_patches_side2"):
            self.assertIn(needle, text)

    def test_tables_are_the_ex2_numbers(self):
        for name, addr, kind, vals in S.EX2_TABLES:
            blob = S.table_blob(kind, vals)
            o = addr - S.EX2_OVL_BASE
            self.assertEqual(self.files["sag_ovl"][o:o + len(blob)], blob, name)

    def test_guard_words_are_ryus_stock_on_both_sides(self):
        for side in (0, 1):
            rec = S.Recipe(side, IDS)
            mem = TR.stock_mem(side, self.files)
            for addr, want in rec.guards:
                self.assertEqual(mem.r32(addr), want, hex(addr))
            for addr, _new, old in rec.patches:
                self.assertEqual(mem.r32(addr), old, hex(addr))

    def test_the_sempuu_kyaku_state_behaves_as_the_standing_medium_kick(self):
        """Roda o codigo do modo 0x12 (entrada 0) do overlay de cada lado, com e sem a receita: com frente apertada o
        estado 4 vira o 0x12; sem a receita toca a 0x318 e chama a rotina do Sempuu-Kyaku, com ela e igual ao chute normal."""
        class SimJ(mips_sim.Sim):                                       # com o jalr que o simulador nao tem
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

        def run(side, patched, forward, frame, sub):
            d = S.SIDE_DELTA * side
            mem = TR.stock_mem(side, self.files)
            if patched:
                S.Recipe(side, IDS).apply(mem)
            sim = SimJ()
            sim.load(S.OVL_BASE[side], mem.read(S.OVL_BASE[side], 0x95F0))
            for off, n, v in ((5, 1, sub), (0x1517, 1, 4), (0x1513, 1, 3), (0x14FA, 2, 0x2000 if forward else 0),
                              (0x1DA, 2, frame)):
                sim.poke(FIGHTER + off, n, v)
            log = []
            for name, addr in (("ground", 0x80159F18), ("anim", 0x80115574), ("animat", 0x801157A4), ("trigger", 0x801690D4),
                               ("stand", 0x8015E188), ("normal", 0x800447F8 + d), ("sempu", 0x800449B8 + d)):
                sim.stubs[addr] = (lambda n: lambda s: log.append((n, s.r[5], s.r[6])) or 0)(name)
            sim.call(0x80044664 + d, [FIGHTER])
            return log, sim.rd(FIGHTER + 0x1517, 1)

        for side in (0, 1):
            for sub, frame in [(0, 0)] + [(1, f) for f in range(0x30)]:
                normal, state = run(side, True, False, frame, sub)           # chute medio sem frente: o de sempre
                self.assertEqual(state, 4)
                stock, _ = run(side, False, False, frame, sub)
                self.assertEqual(normal, stock, (side, sub, frame))          # a receita nao mexe no chute normal
                with_dir, state = run(side, True, True, frame, sub)          # com a frente: estado 0x12 (copia do 4)
                self.assertEqual(state, 0x12 if sub == 0 else 4)
                self.assertEqual(with_dir, normal, (side, sub, frame))
            old, _ = run(side, False, True, 0, 0)                            # sem a receita: o Sempuu-Kyaku do Ryu
            self.assertEqual([e[0] for e in old if e[0] in ("anim", "sempu", "normal")], ["anim", "sempu"])
            self.assertEqual([e[1] for e in old if e[0] == "anim"], [0x318])
            new, _ = run(side, True, True, 0, 0)
            self.assertEqual([e[0] for e in new if e[0] in ("anim", "sempu", "normal")], ["anim", "normal"])
            self.assertEqual([e[1] for e in new if e[0] == "anim"], [0x31B])

    def test_the_sempuu_kyaku_swap_is_the_only_store_of_the_state_in_the_normal_handler(self):
        for side in (0, 1):
            d = S.SIDE_DELTA * side
            ovl = self.files["ryu_ovl2" if side else "ryu_ovl"]
            base = 0x80044664 + d - S.OVL_BASE[side]
            stores = [0x80044664 + d + 4 * k for k in range(0x190 // 4)
                      if (lambda w: w >> 26 == 0x28 and w & 0xFFFF == 0x1517)(S.u32(ovl, base + 4 * k))]
            self.assertEqual(stores, [0x800446B0 + d])

    def test_ryu_decision_and_handlers_stay_native_and_untouched(self):
        for side in (0, 1):
            rec = S.Recipe(side, IDS)
            mem = TR.stock_mem(side, self.files)
            before = mem.read(rec.d + 0x80043000, 0x95F0)
            rec.apply(mem)
            after = mem.read(rec.d + 0x80043000, 0x95F0)
            changed = {i for i in range(len(before)) if before[i] != after[i]}
            patched = {a - S.OVL_BASE[side] + k for a, _n, _o in rec.patches for k in range(4)}
            self.assertLessEqual(changed, patched)                                # so as palavras listadas (duas de codigo: os nop da bola)

    def test_ex2_extra_ids_have_hit_entries_and_the_blow_records(self):
        import ex2_hits as H
        pac, info = T.build(self.files["ryu_pac"], self.files["exe_a"], 0x0C, self.files["sag_pac"],
                            T.read_disc(T.DISC_E, "PLTEX/KAO_16.DP"), self.files["exe_e"], 0x16, 0)
        o6 = struct.unpack_from("<11I", pac)
        n7 = pac[o6[7]:o6[8]]
        entries = H.entry_table(n7)
        for i in (0x345, 0x346, 0x347, 0x348, 0x359, 0x35A, 0x35B):
            self.assertIn(i, entries, hex(i))
        self.assertNotIn(0x354, entries)                                          # o Tiger Fake nunca acerta
        self.assertEqual(len({entries[0x347], entries[0x359], entries[0x35A], entries[0x35B]}), 4)   # uma entrada por forca

    def test_the_ball_is_born_and_drawn_at_the_launch_height_in_every_frame_on_both_sides(self):
        """Quadro a quadro, na ordem do jogo: do primeiro tique da bola ate o voo o desenho (y + +0xAE) fica no punho
        (-367 alto, -230 baixo, relativos ao y do dono), a colisao (y) no valor de sempre (-408 / -245) e nada depende da
        pose das maos (o y delas muda a cada quadro)."""
        for side in (0, 1):
            for low in (0, 1):
                for strength in (0, 1, 2):
                    tag = (side, low, strength)
                    wave = ball_timeline(self.files, side, low, strength, False, lambda t: -100 - 9 * t)
                    other = ball_timeline(self.files, side, low, strength, False, lambda t: 300 - 17 * t)
                    self.assertEqual(wave, other, tag)                                  # sem dependencia dos ossos
                    born, release, launch, draws = wave["born"], wave["release"], wave["launch"], wave["draws"]
                    self.assertEqual(born, 5, tag)                                      # contador 6: o 5o tique do dono
                    self.assertEqual([q for q, *_ in draws], list(range(born, 45)), tag)   # um desenho por quadro, sem falha
                    self.assertEqual(launch, release, tag)                              # lanca no quadro em que o dono solta
                    self.assertGreater(release, born + 3, tag)                          # e ha espera antes
                    want_draw = OWNER_Y + (-230 if low else -367)
                    want_coll = OWNER_Y + (-245 if low else -408)
                    for q, y, ae, state in draws:
                        self.assertEqual(y + ae, want_draw, (tag, q))                   # desenho no punho, sempre
                        self.assertEqual(y, want_coll, (tag, q))                        # a colisao nao mudou
                        self.assertEqual(ae, 15 if low else 41, (tag, q))
                        self.assertEqual(state, 1 if q >= launch else 0, (tag, q))

    def test_without_the_two_nops_the_ball_jumps_up_at_launch_and_follows_the_hands_in_the_wait(self):
        """Controle negativo: o handler do Ryu como esta no disco (sem as trocas) e o dono antigo reproduzem o relato: a bola
        nasce na altura das maos (peito), acompanha a pose e so no lancamento vai ao punho, depois de um quadro no y do
        dono - 0x130 (-304)."""
        for side in (0, 1):
            for low in (0, 1):
                old = ball_timeline(self.files, side, low, 1, True, lambda t: -100 - 9 * t)
                target = OWNER_Y + (-230 if low else -367)
                heights = {q: y + ae for q, y, ae, _state in old["draws"]}
                born, launch = old["born"], old["launch"]
                self.assertNotEqual(heights[born], target)                              # nasce no peito (ossos + 0)
                self.assertEqual(heights[born], -100 - 9 * born)                         # = y das maos, +0xAE = 0
                hold = [heights[q] for q in range(born, launch)]
                self.assertGreater(len(set(hold)), 3)                                   # muda a cada quadro (segue a pose)
                self.assertTrue(all(h != target for h in hold))
                self.assertEqual(heights[launch], OWNER_Y - 0x130)                      # um quadro no y do dono - 0x130
                self.assertEqual({heights[q] for q in range(launch + 1, 45)}, {target})   # depois, o punho

    @unittest.skipUnless(have_capstone(), "precisa do capstone")
    def test_translation_keeps_the_ex2_structure_and_calls(self):
        from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
        md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
        field = {0x17AA: 0x1512, 0x17AB: 0x1513, 0x17AC: 0x1514, 0x17AD: 0x1515, 0x17AF: 0x1517, 0x17B0: 0x1518,
                 0x17B1: 0x1519, 0x17B2: 0x151A, 0x17B4: 0x151C, 0x1D9: 0x1D5, 0x1E0: 0x1DA, 0x1700: 0x13A0,
                 0x1704: 0x139C}
        scratch = {0x1634: S.SCRATCH_FIELDS["SC_A"], 0x1638: S.SCRATCH_FIELDS["SC_B"], 0x16F4: S.SCRATCH_FIELDS["SC_ANIM"],
                   0x16F8: S.SCRATCH_FIELDS["SC_FLAG"]}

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

        ex2_call = {0x8013DC94: S.F_ANIM, 0x8013DEC8: S.F_ANIMAT, 0x8013ECEC: S.F_ADV, 0x801A776C: S.F_VEL,
                    0x801A788C: S.F_ZERO, 0x801A78B0: S.F_INTEG, 0x801A7AB0: S.F_CLAMP, 0x801A7B18: S.F_SCRIPT,
                    0x801A76B4: S.F_POSTURE, 0x801A7C64: S.F_TURN, 0x801A8CF4: S.F_POS, 0x801A80CC: S.F_FACE,
                    0x801ABCB4: S.F_LAND, 0x801B6488: S.F_VOICE, 0x801B6B04: 0x801690D4, 0x8019AED4: S.F_NEWOBJ,
                    S.EX2_VSCRIPT: "vscript"}
        omitted = {"shot": {0x801690D4}, "blow": set(), "crush": set(), "fake": set()}
        added = {"shot": {S.F_SLOT, "ball_slot"}, "blow": set(), "crush": set(), "fake": set()}
        rec = S.Recipe(0, self.ids)
        local = {rec.labels["vscript"]: "vscript", rec.labels["ball_slot"]: "ball_slot"}
        minimum = {"shot": 0.65, "blow": 0.75, "crush": 0.8, "fake": 0.9}
        for name, ex2, scr in (("shot", S.EX2_SHOT, "s2"), ("blow", S.EX2_BLOW, "s1"), ("crush", S.EX2_CRUSH, "s1"),
                               ("fake", S.EX2_FAKE, None)):
            ew = list(struct.unpack_from(f"<{(S.EX2_ENDS[ex2] - ex2) // 4}I", self.files["sag_ovl"], ex2 - S.EX2_OVL_BASE))
            a, _b = rec.ranges[name]
            mw = rec.routine_words(name)
            sm = difflib.SequenceMatcher(None, [norm(t, None) for t in text(ew, ex2)], [norm(t, scr) for t in text(mw, a)],
                                         autojunk=False)
            self.assertGreater(sm.ratio(), minimum[name], name)
            ex2_calls = {ex2_call[(w & 0x03FFFFFF) << 2 | 0x80000000] for w in ew
                         if w >> 26 == 3 and ((w & 0x03FFFFFF) << 2 | 0x80000000) in ex2_call}
            my_calls = {local.get((w & 0x03FFFFFF) << 2 | 0x80000000, (w & 0x03FFFFFF) << 2 | 0x80000000)
                        for w in mw if w >> 26 == 3}
            self.assertEqual(my_calls, (ex2_calls - omitted[name]) | added[name] - ({S.F_SLOT} if name == "shot" else set()),
                             name)
        # o roteiro vertical do Crush e instrucao por instrucao o do EX2 (campo do quadro +0x1E0 -> +0x1DA)
        ew = list(struct.unpack_from("<18I", self.files["sag_ovl"], S.EX2_VSCRIPT - S.EX2_OVL_BASE))
        self.assertEqual([norm(t, None) for t in text(ew, S.EX2_VSCRIPT)],
                         [norm(t, None) for t in text(rec.routine_words("vscript"), rec.ranges["vscript"][0])])

    def diff_run(self, kind, name, state, strength, flag, flags70, ticks=140):
        files = self.files
        sim = mips_sim.Sim()
        sim.watch = (FIGHTER, FIGHTER + 0x2000)
        sim.poke(0x1F800000, 4, 0x1234)
        sim.poke(0x1F800008, 4, 0x5678)
        if kind == "ex2":
            world = World(sim, 0x1E0, 0x1D9, 0x17AB, EX2_CALLS, EX2_ID)
            fields = EX2_FIELDS
            sim.load(S.EX2_OVL_BASE, files["sag_ovl"])
            entry = {"shot": S.EX2_SHOT, "blow": S.EX2_BLOW, "crush": S.EX2_CRUSH, "fake": S.EX2_FAKE}[name]
            base_id = {"shot": 0x31A if flag else 0x317, "blow": 0x31D, "crush": 0x320, "fake": 0x338}[name]
            world.p(0x17AF, 1, state)
            world.p(0x17B0, 1, strength)
            world.p(0x16F8, 4, flag)
            world.p(0x16F4, 4, base_id + (strength if name in ("blow", "crush") else 0))
            world.p(2, 1, 0x16)
        else:
            world = World(sim, 0x1DA, 0x1D5, 0x1513, AL_CALLS, AL_ID)
            fields = AL_FIELDS
            rec = S.Recipe(0, self.ids)
            sim.load(rec.base, struct.pack(f"<{len(rec.words)}I", *rec.words))
            entry = {"shot": rec.labels["thunk_lo" if flag else "thunk_hi"], "blow": rec.labels["blow"],
                     "crush": rec.labels["crush"], "fake": rec.labels["fake"]}[name]
            world.p(0x1517, 1, state)
            world.p(0x1518, 1, strength)
            world.p(2, 1, 0x0C)
        world.p(0x70, 4, flags70)
        for t in range(ticks):
            sim.events.append(("tick", t))
            sim.call(entry, [FIGHTER])
            if world.stop:
                break
        return normalize(sim.events, fields)

    def test_ex2_routines_and_the_translation_agree_in_the_simulator(self):
        cases = [("shot", 0, 0), ("shot", 4, 1), ("blow", 1, 0), ("crush", 3, 0), ("fake", 9, 0)]
        for name, state, flag in cases:
            for strength in (0, 1, 2):
                for flags70 in (0x0000, 0x0081):
                    a = self.diff_run("ex2", name, state, strength, flag, flags70)
                    b = self.diff_run("alpha", name, state, strength, flag, flags70)
                    label = f"{name} forca {strength} flags {flags70:#x}"
                    self.assertGreater(len(a), 100, label)                       # a rotina andou por todos os subestados
                    self.assertEqual(a, b, label)
                    self.assertIn(("call", "POSTURE"), a, label)                   # e voltou a postura no fim

    def test_the_blow_changes_to_the_somersault_only_for_the_strong_variant(self):
        for strength, switches in ((0, False), (1, False), (2, True)):
            ev = self.diff_run("alpha", "blow", 1, strength, 0, 0)
            animat = [e[2:] for e in ev if e[0] == "call" and e[1] == "ANIMAT"]
            own = "BLOW_S" if switches else ("BLOW_L", "BLOW_M", "BLOW_H")[strength]
            want = ([("BLOW_S", 0x10)] if switches else []) + [(own, 0x26), (own, 0x40)]      # (troca,) apice e pouso
            self.assertEqual(animat, want, strength)
            self.assertEqual(next(e for e in ev if e[0] == "call" and e[1] == "ANIM")[2],
                             ("BLOW_L", "BLOW_M", "BLOW_H")[strength])

    def test_the_pause_of_the_crush_holds_the_frame_0x18_for_as_many_ticks_as_the_strength(self):
        ticks = []
        for strength in (0, 1, 2):
            ev = self.diff_run("alpha", "crush", 3, strength, 0, 0)
            ticks.append(sum(1 for e in ev if e[0] == "tick"))
            self.assertEqual(sum(1 for e in ev if e[:2] == ("call", "ADV")) % 1, 0)
        self.assertEqual([t - ticks[0] for t in ticks], [0, 1, 2])


if __name__ == "__main__":
    unittest.main()
