"""Testes de tools/sagat_super_recipe.py: a receita do Guard Break e dos Tiger Cannons do Sagat no overlay do Ryu.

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
SUPER_IDS = {"ANIM_GB": 0x340}
RECS = [101]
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

    def test_routines_are_contiguous_and_cover_the_code(self):
        rec = U.Recipe(0, IDS, SUPER_IDS, RECS)
        pos = rec.base + U.DATA_BYTES
        for name in U.ROUTINES:
            a, b = rec.ranges[name]
            self.assertEqual(a, pos, name)
            self.assertGreater(b, a)
            pos = b
        self.assertEqual(pos, rec.end)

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
        for (xa, na, oa), (xb, nb, ob) in list(zip(a.patches, b.patches))[:-2]:       # despacho: ponteiros de overlay
            self.assertEqual((xb, nb, ob), (xa + U.SIDE_DELTA, na + U.SIDE_DELTA, oa + U.SIDE_DELTA))
        (xa, na, oa), (xb, nb, ob) = a.patches[-2], b.patches[-2]                      # `jal`: so o campo do alvo muda
        self.assertEqual((xb, nb - na, ob - oa), (xa + U.SIDE_DELTA, U.SIDE_DELTA >> 2, U.SIDE_DELTA >> 2))
        (xa, na, oa), (xb, nb, ob) = a.patches[-1], b.patches[-1]                      # gate: `j` (alvo) e `beqz` relativo (igual)
        self.assertEqual((xb, nb - na, ob), (xa + U.SIDE_DELTA, U.SIDE_DELTA >> 2, oa))

    def test_patch_list_order_and_content(self):
        rec = U.Recipe(0, IDS, SUPER_IDS, RECS)
        addrs = [a for a, _n, _o in rec.patches]
        self.assertEqual(addrs[:2], [U.DISPATCH + 4 * 2, U.DISPATCH + 4 * 5])   # despacho primeiro
        self.assertEqual(addrs[-2:], [rec.decide_call, U.GATE_SITE])                # a chamada da decisao e o gate por ultimo
        by = {a: (n, o) for a, n, o in rec.patches}
        self.assertEqual(by[U.DISPATCH + 8], (rec.labels["gb"], 0x80045A14))
        self.assertEqual(by[U.DISPATCH + 20], (rec.labels["thunk_hi"], 0x80046394))
        self.assertNotIn(U.DISPATCH + 28, by)                                       # o estado 7 (Cyclone) fica para o marco 2
        # a palavra trocada e o `jal RYU_DECIDE` dos especiais (decide + 0xC), que passa a ser `jal sdecide`
        self.assertEqual(rec.decide_call, rec.sp.labels["decide"] + 12)
        new, old = by[rec.decide_call]
        self.assertEqual(old, 0x0C000000 | (U.RYU_DECIDE >> 2 & 0x03FFFFFF))
        self.assertEqual(new, 0x0C000000 | (rec.labels["sdecide"] >> 2 & 0x03FFFFFF))
        self.assertEqual(rec.sp.words[(rec.decide_call - rec.sp.base) // 4], old)    # e e mesmo o que o bloco dos especiais tem
        # nenhuma troca nas palavras do Ryu fora do despacho (a decisao do Ryu e a bola ficam intactas)
        for a, _n, _o in rec.patches[:-2]:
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
            ok |= {a - U.OVL_BASE[side] + k for a, _n, _o in rec.patches for k in range(4)}
            self.assertLessEqual(changed, ok)
            self.assertTrue(any(i < rec.base - U.OVL_BASE[side] for i in changed))   # (as trocas existem)

    def test_guard_refuses_a_foreign_word_and_a_missing_specials_block(self):
        for index in (0, 2):                                                        # um despacho e a decisao
            rec, mem, _span = stock_image(0)
            addr = rec.patches[index][0]
            mem.w32(addr, 0x80012345)
            with self.assertRaises(ValueError):
                rec.apply(mem)
            self.assertEqual(mem.r32(rec.base), 0xA5A5A5A5)                         # nada foi gravado
        rec = U.Recipe(0, IDS, SUPER_IDS, RECS)                                       # sem os especiais gravados
        mem = S.ES.Mem()
        mem.map(U.OVL_BASE[0], bytes(U.PAC_BASE[0] - U.OVL_BASE[0]))
        for addr, _new, old in rec.patches[:-1]:
            mem.w32(addr, old)
        with self.assertRaises(ValueError):
            rec.apply(mem)
        self.assertEqual(mem.r32(rec.base), 0)

    def test_ids_and_records_are_in_the_code_and_the_data(self):
        rec = U.Recipe(0, IDS, SUPER_IDS, RECS)
        code = rec.words[U.DATA_BYTES // 4:]
        for name in ("ANIM_GB", "ANIM_SHOT_HI"):
            want = (SUPER_IDS | IDS)[name]
            self.assertTrue(any(w >> 26 == 9 and (w & 0xFFFF) == want and (w >> 21 & 31) == 0 for w in code), name)
        lines = struct.unpack("<IHBB", struct.pack("<2I", *rec.words[:2]))
        self.assertEqual(lines, (U.CANNON_SPEED, U.CANNON_LIFE, 101, U.CANNON_FLAGS))
        other = U.Recipe(0, IDS, SUPER_IDS, [7])
        self.assertNotEqual(rec.words, other.words)
        self.assertEqual(rec.ranges, other.ranges)
        other = U.Recipe(0, IDS, {"ANIM_GB": 0x350}, RECS)
        self.assertNotEqual(rec.words, other.words)

    def test_data_layout_does_not_overlap_and_fits(self):
        sizes = {"LINES_CANNON": 8, "CMD_236236K": 20, "SCRATCH": U.SCRATCH_BYTES}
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
        for name in U.ROUTINES:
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
        j = (rec.ranges["sdecide"][0] - rec.base) // 4 + 4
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
        self.assertEqual(len(U.pack_cannon_lines(RECS)), 8)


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

    def test_the_ryu_decision_runs_first_and_nothing_fires_without_a_match(self):
        sim, log = self.run_sdecide({})
        self.assertEqual(log[0], ("ryu", FIGHTER))
        self.assertEqual([e[0] for e in log], ["ryu", "match"])
        self.assertEqual(log[1][1:], (0x136C, self.cmd, 7))                           # contador +0x136C, tabela, prioridade 7
        self.assertEqual(sim.rd(FIGHTER + 0x1517, 1), 0)
        self.assertEqual([e for e in sim.events if e[0] == "st"], [])

    def test_236236k_fires_state_7_with_the_strength_and_clears_both_counters(self):
        for strength in (0, 1, 2):
            sim, log = self.run_sdecide({0x136C: strength})
            self.assertEqual([e[0] for e in log], ["ryu", "match", "perm", "slot", "mode"])
            self.assertEqual(log[2][1:], (0xF, 7))                                    # permissao com o limiar 0xF para o estado 7
            self.assertEqual(log[4], ("mode", 0x13))
            self.assertEqual(sim.rd(FIGHTER + 0x1517, 1), 7)
            self.assertEqual(sim.rd(FIGHTER + 0x1518, 1), strength)
            self.assertEqual(sim.rd(FIGHTER + 0x136C, 4), 0)
            self.assertEqual(sim.rd(FIGHTER + 0x1364, 4), 0)                          # o 236+K (Ground Tiger Shot) e engolido

    def test_it_does_not_fire_in_the_air_or_without_permission_ball_or_bar(self):
        for fields, perm, slot in (({0x1513: (1, 3)}, True, 0x80300000), ({}, False, 0x80300000), ({}, True, 0),
                                   ({0x1515: (1, 49)}, True, 0x80300000)):
            sim, log = self.run_sdecide({0x136C: 1}, fields, perm, slot)
            self.assertNotIn(("mode", 0x13), log)
            self.assertEqual(sim.rd(FIGHTER + 0x1517, 1), 0)
            self.assertEqual(sim.rd(FIGHTER + 0x136C, 4), 0)                          # (nunca gravado: o contador e do motor)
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


# --- A bola do Cannon na rotina do Ryu (handler 0x8004B154), na ordem do jogo -----------------------------------------------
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
EX2_CALLS2.update({0x801AB804: "PAY", 0x8017122C: "TRAIL", 0x80144470: "ALLOC"})
AL_CALLS2 = dict(TS.AL_CALLS)
AL_CALLS2.update({U.F_POOL2: "TRAIL", U.F_PART: "PART", U.F_FLASH: "ALLOC"})
EX2_ID2 = dict(TS.EX2_ID)
EX2_ID2.update({0x30A: "GB", 0x32B: "SHOT_HI", 0x32C: "SHOT_LO"})
AL_ID2 = dict(TS.AL_ID)
AL_ID2.update({0x340: "GB"})
EX2_FIELDS2 = {5: "sub", 0x17AB: "posture", 0x17AD: "bar", 0x70: "flags", 0x17B1: "hitgroup", 0x17B2: "inv2", 0x17B4: "inv4",
               0x12: "x", 0x1A: "z", 0x14: "y"}
AL_FIELDS2 = {5: "sub", 0x1513: "posture", 0x1515: "bar", 0x70: "flags", 0x1519: "hitgroup", 0x151A: "inv2", 0x151C: "inv4",
              0x12: "x", 0x1A: "z", 0x14: "y"}
EFFECT_OBJ = 0x80310000


class SuperWorld(TS.World):
    def call(self, name):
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
        self.assertEqual((TOOLS.parent / "sagat_throw_recipe.h").read_text(encoding="utf-8"), TR.emit_header(self.files))
        self.assertEqual((TOOLS.parent / "sagat_special_recipe.h").read_text(encoding="utf-8"), S.emit_header(self.files))

    def test_ids_and_records_are_the_expected_ones_and_nothing_already_given_moved(self):
        self.assertEqual(self.sp_ids, IDS)
        self.assertEqual(self.sp_recs, list(range(92, 101)))
        self.assertEqual(self.super_ids, SUPER_IDS)
        self.assertEqual(self.recs, RECS)
        throw = TR.throw_inputs(self.files["ryu_pac"], self.files["sag_pac"])
        self.assertEqual(throw[1], {0: 87, 1: 88, 2: 89, 0x11: 90})
        self.assertGreater(min(self.recs), max(self.sp_recs))

    def test_committed_header_is_current(self):
        header = (TOOLS.parent / "sagat_super_recipe.h").read_text(encoding="utf-8")
        self.assertEqual(header, U.emit_header(self.files))

    def test_header_keeps_no_game_bytes_but_the_computed_words(self):
        text = U.emit_header(self.files)
        self.assertEqual(len(re.findall(r"static const uint32_t su_block_side", text)), 2)
        for needle in ("su_expect_anim", "su_expect_rec", "su_expect_shot_anim", "su_patches_side1", "su_patches_side2"):
            self.assertIn(needle, text)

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
            fields = EX2_FIELDS2
            sim.load(U.EX2_OVL_BASE, files["sag_ovl"])
            entry = {"gb": U.EX2_GB, "cannon": U.EX2_CANNON}[name]
            world.p(0x17AF, 1, 0 if name == "gb" else 6 if flag else 5)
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
            fields = AL_FIELDS2
            rec = U.Recipe(0, self.sp_ids, self.super_ids, self.recs)
            sim.load(rec.sp.base, struct.pack(f"<{len(rec.sp.words)}I", *rec.sp.words))
            sim.load(rec.base, struct.pack(f"<{len(rec.words)}I", *rec.words))
            entry = {"gb": rec.labels["gb"], "cannon": rec.labels["thunk_hi"]}[name]
            world.p(0x1517, 1, 2 if name == "gb" else 7 if flag else 5)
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
        if name == "gb":
            ev = [e for e in ev if e not in (("call", "ALLOC"), ("call", "PART"))]     # so de um lado (efeito 0x19 / particulas)
        if kind == "ex2":
            ev = [e for e in ev if e != ("call", "PAY")]                                # o pagamento aparece como a loja da barra
        return ev, obj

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
