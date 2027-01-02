"""Testes de tools/evil_sakura_recipe.py: a receita da Evil Sakura (normais, Hadouken no ar e Shakunetsu).

As partes puras usam so a ferramenta. As conferencias com o disco (`check`, o layout, a simulacao das rotinas novas
no simulador MIPS minimo) precisam de disc-a e do capstone e sao puladas sem eles."""
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOOLS), str(TOOLS / "tests")]

import evil_sakura_recipe as R  # noqa: E402
from mips_sim import Sim  # noqa: E402


def have_capstone():
    try:
        import capstone  # noqa: F401
        return True
    except ImportError:
        return False


def have_disc():
    try:
        import bloco_b_collector as BC
        return BC.build_iso() is not None
    except Exception:
        return False


HAVE = have_capstone() and have_disc()


class Pure(unittest.TestCase):
    def test_table_sizes_fit_the_handler_table(self):
        self.assertEqual(R.G_HANDLERS_N * 4, R.G_CMD - R.G_HANDLERS)           # 16 ids cabem nos 0x40 bytes
        self.assertLess(R.SHK_ID, R.G_HANDLERS_N)
        self.assertNotIn(R.SHK_SLOT, (R.AIR_SLOT, 0x1360, 0x1344, 0x134C))
        self.assertLess(R.SHK_SLOT, 0x136C)                                     # o motor reinicia 0x1370..0x1393

    def test_normal_words_swap_only_the_wanted_ids(self):
        changed = set()
        for _addr, old, new in R.NORMAL_WORDS:
            halves = [(old >> sh & 0xFFFF, new >> sh & 0xFFFF) for sh in (0, 16)]
            diff = [h for h in halves if h[0] != h[1]]
            self.assertEqual(len(diff), 1)                                       # um id por palavra; o outro fica
            changed |= set(diff)
        self.assertEqual(changed, {(0x302, 0x201), (0x303, 0x202), (0x308, 0x20B)})

    def test_defense_table_constants(self):
        self.assertEqual(R.DEFENSE_LEN % 4, 0)
        self.assertEqual(R.OVL_ENTRY_DEFENSE, R.OVL_BASE[0] + 0x34)

    def test_new_routines_are_labelled(self):
        dummy = {k: 0 for k in R.CODE_SYMS}
        dummy["GROUND_Y"] = R.GROUND_Y
        _words, labels = R.asm(R.AIR_ASM, 0, dummy)
        for name in ("air_block", "shk_block", "air_resume", "shk_disp2", "shk_stage2", "proj_release"):
            self.assertIn(name, labels)
        self.assertLess(labels["air_block"], labels["shk_block"])
        self.assertLess(labels["shk_block"], labels["air_resume"])


@unittest.skipUnless(HAVE, "precisa de disc-a e do capstone")
class WithDisc(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = R.load_files()

    def test_check_passes_for_both_sides(self):
        self.assertTrue(R.check(self.files))

    def test_layout_keeps_inside_free_space(self):
        code, end = R.code_layout(self.files)
        self.assertLessEqual(end, R.OVL_WINDOW - R.SAKURA_OVL_SIZE)
        lay, alloc = R.data_layout(self.files, end)
        self.assertEqual(sorted(a["slot"] for a in lay), [4] + list(range(R.NEW_FIRST, R.NEW_TOTAL)))
        self.assertTrue(all(r[2] >= 0 for r in alloc.room()))
        by_id = {a["id"]: a for a in lay}
        self.assertEqual(by_id[R.SHK_ANIM]["n"], 80)
        self.assertEqual(by_id[0x304]["old"], 0x5AC)

    def test_replaced_index_does_not_touch_the_shared_record(self):
        # o indice 4 e o 0x22 dividem o registro 0x5AC da Sakura: so o ponteiro do 4 muda
        sak = self.files["sak_pac"]
        self.assertEqual(R.bank_offsets(sak)[4], R.bank_offsets(sak)[0x22])
        rec = R.Recipe(0, self.files)
        mem = R.stock_mem(0, self.files)
        rec.apply(mem)
        self.assertEqual(mem.r32(rec.bank + 4 * 0x22), 0x5AC)
        self.assertNotEqual(mem.r32(rec.bank + 4 * 4), 0x5AC)

    def test_apply_is_idempotent(self):
        for side in (0, 1):
            rec = R.Recipe(side, self.files)
            once = R.stock_mem(side, self.files)
            rec.apply(once)
            twice = R.stock_mem(side, self.files)
            rec.apply(twice)
            rec.apply(twice)
            self.assertEqual([bytes(b) for _a, b in once.regions], [bytes(b) for _a, b in twice.regions])

    def test_a_changed_disc_byte_stops_the_box_patch(self):
        rec = R.Recipe(0, self.files)
        mem = R.stock_mem(0, self.files)
        pt = R.box_plan(self.files)["patches"][0]
        mem.write(rec.pac + pt["dst"], b"\x7e")                            # um byte que nao e o do disco
        with self.assertRaises(ValueError):
            rec.apply(mem)


class Machine(Sim):
    """Sim com ganchos por endereco (para `j` a rotinas do jogo, que o Sim base so segue)."""

    def __init__(self):
        super().__init__()
        self.hooks = {}

    def step(self, pc):
        if pc in self.hooks:
            return self.hooks[pc](self)
        return super().step(pc)


END = 0xFFFFFFF0


@unittest.skipUnless(HAVE, "precisa de disc-a e do capstone")
class Behavior(unittest.TestCase):
    """Roda as rotinas novas no simulador MIPS com a memoria de uma luta simulada."""

    PLAYER = 0x801D4EA0
    OPP = PLAYER + 0x1528
    PROJ = 0x801DF158

    @classmethod
    def setUpClass(cls):
        cls.files = R.load_files()

    def machine(self, side=0):
        rec = R.Recipe(side, self.files)
        mem = R.stock_mem(side, self.files)
        rec.apply(mem)
        sim = Machine()
        for base, buf in mem.regions:
            sim.load(base, bytes(buf))
        d = rec.d
        sim.calls = []

        def jal_stub(name):
            def f(s):
                sim.calls.append((name, s.r[4]))
                return 0
            return f

        def end_hook(name):
            def f(s):
                sim.calls.append((name, s.r[2]))
                return END
            return f
        for name, addr in (("hit", R.F_HIT_CONFIRM), ("move", R.F_MOVE), ("vel", R.F_VEL),
                           ("explode", R.S_EXPLODE + d)):
            sim.stubs[addr] = jal_stub(name)
        sim.hooks[R.F_VEL] = end_hook("vel")                                    # `j F_VEL` (rotina que soltou a magia)
        sim.hooks[R.S_ORIG_STAGE2 + d] = end_hook("orig")
        sim.hooks[R.S_HOOK_RESUME + d] = end_hook("resume")
        sim.hooks[R.S_BAR_GAIN + d] = end_hook("bar")
        sim.hooks[R.S_EXIT + d] = end_hook("exit")
        return rec, sim

    def chain(self, side, handler, frame, buttons, stick=0, patched=True):
        """Roda o handler de um soco fraco com a F_CHAIN real do executavel; devolve (animacao, id, postura) do golpe
        em que ele virou, ou None se ele seguiu."""
        rec, sim = self.machine(side)
        if not patched:
            for base, buf in R.stock_mem(side, self.files).regions:
                sim.load(base, bytes(buf))
        lo, hi = 0x8015D474, 0x8015D718
        sim.load(lo, self.files["exe"][0x800 + lo - R.EXE_BASE:0x800 + hi - R.EXE_BASE])
        sim.anims, ends = [], []
        for addr in (R.F_ANIM_STEP, 0x8015AC38, 0x8015A180):
            sim.stubs[addr] = lambda s: 0
        sim.stubs[R.F_MOVE_END] = lambda s: ends.append(s.r[4]) or 0
        sim.stubs[0x801157A4] = lambda s: sim.anims.append(s.r[5]) or 0
        p = self.PLAYER
        sim.poke(p + 0x1DA, 2, frame)
        sim.poke(p + 0x14FE, 2, buttons)
        sim.poke(p + 0x14FA, 2, stick)
        sim.poke(p + 0x1517, 1, 0x63)
        sim.poke(p + 0x1D5, 1, 2)                       # animacao no fim: sem cadeia, o golpe termina
        saved = {16: 0x111, 17: 0x222, 18: 0x333}
        sim.r[29], sim.r[31], sim.r[4] = 0x801FFF00, END, p
        for reg, v in saved.items():
            sim.r[reg] = v
        pc = handler + rec.d
        while pc != END:
            pc = sim.step(pc)
        self.assertEqual({reg: sim.r[reg] for reg in saved}, saved)
        self.assertEqual(sim.r[29], 0x801FFF00)
        self.assertEqual(len(sim.anims) + len(ends), 1)     # ou encadeia ou termina, uma vez so
        if not sim.anims:
            self.assertEqual(ends, [p])
            return None
        return sim.anims[0], sim.rd(p + 0x1517, 1), sim.rd(p + 0x1513, 1)

    def test_standing_light_punch_chains_into_standing_light_kick(self):
        for side in (0, 1):
            def lp(*a, **k):
                return self.chain(side, R.LINK_LABELS["lp"], *a, **k)               # noqa: B023
            self.assertEqual(lp(R.CHAIN_LK_FRAME, 0x0400), (0x201, 3, 0))
            self.assertIsNone(lp(R.CHAIN_LK_FRAME - 1, 0x0400))
            self.assertIsNone(lp(12, 0x0400, stick=0x4000))                         # para baixo: nao
            self.assertIsNone(lp(12, 0x0400, patched=False))                        # a Sakura normal nao tem
            for other in (0x0100, 0x0200, 0x0080, 0x0040):
                self.assertIsNone(lp(12, other))

    def test_original_light_chains_stay_as_on_the_disc(self):
        lp, crouch_lp, crouch_lk = (R.LINK_LABELS[k] for k in ("lp", "crouch_lp", "crouch_lk"))
        for side in (0, 1):
            for handler in (lp, crouch_lp, crouch_lk):
                for frame in (6, 7, 8, 9, 12):
                    for stick in (0, 0x4000, 0x1000, 0x2000):
                        for button in (0x0800, 0x0400):
                            if (handler, button, stick & 0x5000) == (lp, 0x0400, 0):
                                continue                                            # a cadeia nova
                            args = (side, handler, frame, button, stick)
                            self.assertEqual(self.chain(*args), self.chain(*args, patched=False), args)
            self.assertEqual(self.chain(side, lp, 7, 0x0800), (0x200, 0, 0))
            self.assertEqual(self.chain(side, crouch_lp, 7, 0x0800, 0x4000), (0x204, 6, 1))
            self.assertEqual(self.chain(side, crouch_lk, 9, 0x0400, 0x4000), (0x208, 9, 1))

    def haru(self, side=0, mode=0x13, move=2, strength=2, frame=12, bar=0x32, perm=1, cmd=1, posture=0):
        """Roda o teste do atalho a partir da falha do Shakunetsu; devolve ("haru", estado gravado) ou "original"."""
        rec, sim = self.machine(side)
        o, seen = self.PLAYER, []

        def f_cmd(s):
            seen.append((s.r[5] - o, s.r[6]))
            if s.r[5] - o == R.HARU_SLOT:
                sim.poke(s.r[7], 1, 1)                                              # forca do chute
                return cmd
            return 0
        sim.stubs[R.F_CMD] = f_cmd
        sim.stubs[R.F_CAN_SPECIAL] = lambda s: (seen.append(("perm", s.r[5], s.r[6])), perm)[1]
        sim.hooks[R.HARU_START + rec.d] = lambda s: (sim.calls.append(("haru", s.r[4])), END)[1]
        for off, n, v in ((0x1512, 1, mode), (0x1513, 1, posture), (0x1517, 1, move), (0x1518, 1, strength), (0x1DA, 2, frame), (0x1515, 1, bar)):
            sim.poke(o + off, n, v)
        sim.r[16] = o
        sim.call(rec.code["shk_block"], ())
        self.assertIn((R.HARU_SLOT, R.HARU_CMD + rec.d), seen)                      # o comando e lido sempre
        if sim.calls[-1][0] == "haru":
            self.assertIn(("perm", 0xF, R.HARU_ID), seen)
            self.assertEqual(sim.calls[-1][1], o)
            return "haru"
        self.assertEqual(sim.calls[-1][0], "resume")
        self.assertEqual((sim.r[4], sim.rd(0x801FF000 + 0x10, 4)), (o, 2))
        return "original"

    def test_haru_shortcut_only_during_a_shouoken_that_can_still_combo(self):
        for side in (0, 1):
            self.assertEqual(self.haru(side), "haru")
            self.assertEqual(self.haru(side, frame=19), "haru")
            self.assertEqual(self.haru(side, frame=20), "original")                 # ultimo acerto do forte
            self.assertEqual(self.haru(side, strength=1, frame=17), "haru")
            self.assertEqual(self.haru(side, strength=1, frame=18), "original")     # ultimo acerto do medio
            self.assertEqual(self.haru(side, strength=0, frame=17), "original")     # o fraco so tem um acerto
            for miss in ({"mode": 0x12}, {"mode": 0}, {"move": 3}, {"move": 5}, {"bar": 0x31}, {"perm": 0}, {"cmd": 0}):
                self.assertEqual(self.haru(side, **miss), "original", miss)

    def midare(self, rec, sim, steps, per, patched=True):
        """Roda o teste do Midare-Sakura com a F_CMD real: `per` quadros por direcao e o chute no ultimo quadro dela.
        Devolve se o golpe foi aceito no quadro do chute."""
        p, sp = self.PLAYER, 0x801FF000
        for slot in (0x1358, R.MIDARE_SLOT, 0x1500):
            sim.poke(p + slot, 4, 0)
        frames = [stick for stick in steps for _ in range(per)]
        out = None
        for k, stick in enumerate(frames):
            sim.poke(p + 0x1502, 2, sim.rd(p + 0x1500, 2) & 0x0640)
            sim.poke(p + 0x1500, 2, stick | (0x0040 if k == len(frames) - 1 else 0))
            sim.r[16], sim.r[29] = p, sp
            sim.poke(sp + 0x10, 4, 6)
            args = (p, p + 0x1358, 0x800430B0 + rec.d, sp + 0x18)
            sim.call(rec.code["midare_cmd"] if patched else R.F_CMD, args)
            out = sim.r[2]
            self.assertEqual((sim.r[16], sim.r[29]), (p, sp))
            if k < len(frames) - 1:
                self.assertEqual(out & 0xFFFF, 0)
        return bool(out & 0xFFFF)

    def test_midare_takes_the_full_motion_at_normal_speed(self):
        down, df, fwd, back = 0x4000, 0x6000, 0x2000, 0x8000
        disc, full = (down, df, fwd, down, df), (down, df, fwd, down, df, fwd)
        def jalr(s):                                         # jalr v0 ; move a2,s1 (leitor por tipo de comando)
            s.r[6], s.r[31] = s.r[17], 0x80158558
            return s.r[2]
        for side in (0, 1):
            m = rec, sim = self.machine(side)
            for a, b in ((0x801582E4, 0x80159360), (0x801B2AF4, 0x801B3120)):
                sim.load(a, self.files["exe"][0x800 + a - R.EXE_BASE:0x800 + b - R.EXE_BASE])
            sim.stubs.pop(R.F_CMD, None)
            sim.hooks[0x80158550] = jalr
            sim.poke(0x801D39B9, 1, 4)                          # em luta
            for per in (2, 3, 5, 7, 9):
                self.assertTrue(self.midare(*m, disc, per), per)
                self.assertTrue(self.midare(*m, full, per), per)
                self.assertFalse(self.midare(*m, (down, df, fwd), per))            # 236 + chute nao e o super
                self.assertFalse(self.midare(*m, (down, 0xC000, back) * 2, per))   # 214214 e o Haru-Ichiban
            self.assertFalse(self.midare(*m, full, 7, patched=False))              # o motivo da mudanca
            # completo na pausa do acerto (+0x73): sai quando a pausa acaba, uma vez so, e nada fica no contador novo
            p, args = self.PLAYER, (self.PLAYER, self.PLAYER + 0x1358, 0x800430B0 + rec.d, 0x801FF018)
            for reset in (False, True):
                sim.poke(p + 0x73, 1, 5)
                self.assertFalse(self.midare(*m, full, 5))
                self.assertEqual((sim.rd(p + R.MIDARE_SLOT, 4), sim.rd(p + 0x1358, 1)), (0, 0xFF))
                if reset:
                    sim.poke(p + 0x1358, 4, 0)                  # virada de round: o jogo zera +0x1340..+0x136F
                sim.poke(p + 0x73, 1, 0)
                sim.poke(p + 0x1500, 4, 0)
                got = []
                for _ in range(3):
                    sim.r[16] = p
                    sim.call(rec.code["midare_cmd"], args)
                    got.append(bool(sim.r[2] & 0xFFFF))
                self.assertEqual(got, [not reset, False, False])

    def test_haru_shortcut_never_starts_in_the_air(self):
        for side in (0, 1):
            for strength in (1, 2):
                for frame in range(30):             # no alto do pulo a animacao troca e o quadro volta a 0
                    self.assertEqual(self.haru(side, strength=strength, frame=frame, posture=3), "original")

    def test_secret_costs_three_bars_and_takes_sixty_percent(self):
        for side in (0, 1):
            rec, sim = self.machine(side)
            p, opp, d = self.PLAYER, self.OPP, rec.d
            zeroed, damage = [], []
            sim.hooks[R.F_ZERO_VEL] = lambda s: (zeroed.append(s.r[4]), END)[1]                # noqa: B023
            sim.poke(p + 0x68, 4, opp)
            for bar, mode, life, left in ((0x96, 4, 200, 50), (0x96, 5, 200, 0x96), (0x96, 4, 0xFF, 0x96)):
                sim.poke(p + 0x1515, 1, bar)
                sim.poke(0x801D39B9, 1, mode)
                sim.poke(opp + 0x1514, 1, life)
                sim.poke(p + 0x1516, 1, 0)
                sim.r[16] = p
                sim.call(R.SECRET_CODE + d, (p,))
                self.assertEqual(sim.rd(p + 0x1515, 1), left)       # o clarao debita as outras 50, com as mesmas condicoes
                self.assertEqual(sim.rd(p + 0x1516, 1), 3)          # e a cor dele: vermelho, a do nivel 3
            self.assertEqual(zeroed, [p] * 3)
            sim.hooks[R.F_DAMAGE] = lambda s: (damage.append((s.r[4], s.r[29])), s.r[31])[1]   # noqa: B023
            sim.r[17], sim.r[29] = opp, 0x801FF000
            sim.call(rec_hit2 := 0x800469EC + d, (opp,))
            self.assertEqual([a for a, _sp in damage], [opp, opp])
            self.assertEqual(damage[1][1], 0x801FF000)
            self.assertEqual(sim.rd(0x800473A4 + d, 4), R.j_word(rec_hit2, link=True))
            self.assertEqual(sim.rd(0x80044B94 + d, 4) & 0xFFFF, 150)
        sec6 = R.u32(self.files["sak_pac"], R.PAC_W_REC)
        self.assertEqual(self.files["sak_pac"][sec6 + R.REC_OFF + R.REC_SIZE * R.SECRET_REC + 1], R.SECRET_LEVEL_OLD)

    def test_only_the_air_hadouken_is_held_in_the_front_hand(self):
        for side in (0, 1):
            rec, sim = self.machine(side)
            o = self.PLAYER
            for move, hand in ((R.AIR_ID, R.HAND_FRONT), (1, R.HAND_BACK), (4, R.HAND_BACK), (R.SHK_ID, R.HAND_BACK)):
                sim.poke(o + 0x1517, 1, move)
                before = [0x1000 + k for k in range(32)]
                before[0], before[16], before[29] = 0, o, 0x801FF000
                sim.r[:] = before
                sim.call(R.LINK_LABELS["air_hand"] + rec.d, ())
                self.assertEqual(sim.r[2], o + hand)
                changed = {k for k in range(32) if sim.r[k] != before[k]} - {2, 13, 14, 31}
                self.assertEqual(changed, set())

    def test_haru_start_is_the_end_of_the_original_test(self):
        ovl = self.files["sak_ovl"][0]
        at = lambda a: R.u32(ovl, a - R.OVL_BASE[0])                                # noqa: E731
        self.assertEqual(at(R.HARU_START), R.j_word(R.F_SET_STATE, link=True))
        self.assertEqual(at(R.HARU_START + 8), R.ori(R.REGS["v0"], 0, R.HARU_ID))
        self.assertEqual(ovl[R.HARU_CMD - R.OVL_BASE[0]:][:12], bytes.fromhex("000003000040 00c0 0080 4006".replace(" ", "")))

    def test_marked_magic_takes_three_hits_and_each_next_record(self):
        for side in (0, 1):
            rec, sim = self.machine(side)
            m, o = self.PROJ, self.PLAYER
            sim.poke(m + 4, 1, 2)                       # estado 2 (acerto)
            sim.poke(m + 0xA, 2, R.SHK_HITS)
            sim.poke(m + 0x40, 4, 256)
            sim.poke(m + 0x72, 1, R.SHK_REC)
            sim.poke(m + 0x10B4, 4, o)
            sim.poke(m + 0x10BC, 2, R.SHK_ANIM)
            sim.poke(o + 0x1D6, 2, R.SHK_ANIM)
            for hit in range(1, 4):
                sim.calls.clear()
                sim.call(rec.code["shk_disp2"], (m,))
                if hit < 3:
                    self.assertEqual(sim.rd(m + 0xA, 2), R.SHK_HITS - hit)
                    self.assertEqual((sim.rd(m + 0xC, 2), sim.rd(m + 5, 1), sim.rd(m + 0x40, 4)), (3, 1, 32))
                    self.assertEqual([c[0] for c in sim.calls], ["hit", "vel"])
                    for _tick in range(3):               # pausa de 3 ticks e volta ao voo
                        sim.call(rec.code["shk_disp2"], (m,))
                    self.assertEqual((sim.rd(m + 4, 1), sim.rd(m + 5, 1), sim.rd(m + 0x40, 4)), (1, 1, 256))
                    self.assertEqual(sim.rd(m + 0x72, 1), R.SHK_REC + hit)
                    self.assertTrue(sim.rd(m + 0x10C1, 1) & 2)
                    sim.poke(m + 4, 1, 2)                # o proximo acerto
                    sim.poke(m + 5, 1, 0)
                else:
                    self.assertEqual(sim.rd(m + 0xA, 2), 0)
                    self.assertEqual([c[0] for c in sim.calls], ["hit", "explode"])
            self.assertTrue(sim.rd(o + 0x1521, 1) & 0x80)

    def test_unmarked_magic_goes_to_the_original_hit_state(self):
        rec, sim = self.machine()
        sim.poke(self.PROJ + 0xA, 2, 0)
        sim.call(rec.code["shk_disp2"], (self.PROJ,))
        self.assertEqual([c[0] for c in sim.calls], ["orig"])

    def test_release_sets_the_shakunetsu_fields_only_for_its_id(self):
        rec, sim = self.machine()
        m, o = self.PROJ, self.PLAYER
        sim.poke(m + 0x10B4, 4, o)
        sim.poke(m + 0xA, 2, 7)                     # lixo de um uso anterior da vaga
        sim.poke(o + 0x1517, 1, R.SHK_ID)
        sim.poke(o + 0x1518, 1, 2)
        sim.call(rec.code["proj_release"], (m,))
        self.assertEqual((sim.rd(m + 0x40, 4), sim.rd(m + 0xA, 2), sim.rd(m + 8, 2), sim.rd(m + 0x10C0, 1),
                          sim.rd(m + 0xB4, 2), sim.rd(m + 0x72, 1)),
                         (0x140, R.SHK_HITS, R.SHK_LIFE, R.SHK_RADIUS, R.SHK_RADIUS + 0x2C, R.SHK_REC))
        self.assertEqual([c[0] for c in sim.calls], ["vel"])
        sim.calls.clear()
        sim.poke(o + 0x1517, 1, 1)                  # Hadouken comum: limpa a marca e nao mexe no resto
        sim.poke(m + 0x40, 4, 304)
        sim.poke(m + 8, 2, 44)
        sim.call(rec.code["proj_release"], (m,))
        self.assertEqual((sim.rd(m + 0x40, 4), sim.rd(m + 0xA, 2), sim.rd(m + 8, 2)), (304, 0, 44))

    def test_command_block_starts_the_move_with_bar_gain_five(self):
        rec, sim = self.machine()
        o = self.PLAYER
        sim.poke(o + 0x1513, 1, 0)                  # no chao
        sim.poke(o + 0x1515, 1, 10)
        sim.poke(o + 0x68, 4, self.OPP)
        sim.poke(self.OPP + 0x1514, 1, 1)
        sim.poke(0x801D39C4, 2, 1)
        seen = []

        def f_cmd(s):
            seen.append(("cmd", s.r[5] - o, s.r[6]))   # (registro de comando, tabela)
            sim.poke(s.r[7], 1, 1)                     # forca 1 no byte devolvido
            return 1
        sim.stubs[R.F_CMD] = f_cmd
        sim.stubs[R.F_CAN_SPECIAL] = lambda s: (seen.append(("perm", s.r[5], s.r[6])) or 1)
        sim.stubs[R.F_PROJ_SLOT] = lambda s: self.PROJ
        sim.stubs[R.F_SET_STATE] = lambda s: (seen.append(("state", s.r[5])) or 1)
        sim.r[16] = o
        sim.call(rec.code["shk_block"], ())
        self.assertEqual(seen[0], ("cmd", R.SHK_SLOT, rec.code["shk_cmd"]))
        self.assertIn(("perm", 6, R.SHK_ID), seen)
        self.assertIn(("state", 0x13), seen)
        self.assertEqual((sim.rd(o + 0x1517, 1), sim.rd(o + 0x1518, 1)), (R.SHK_ID, 1))
        self.assertEqual(sim.calls[-1], ("bar", 10 + R.BAR_GAIN))           # entrega 0x1515 + 5 ao ganho de barra do jogo

    def test_command_block_falls_to_the_original_code_when_the_move_is_not_done(self):
        rec, sim = self.machine()
        sim.stubs[R.F_CMD] = lambda s: 0
        sim.r[16] = self.PLAYER
        sim.call(rec.code["shk_block"], ())
        self.assertEqual(sim.calls[-1][0], "resume")                       # voltou a 0x80044BE0
        self.assertEqual(sim.rd(0x801FF000 + 0x10, 4), 2)                  # com as instrucoes originais refeitas


if __name__ == "__main__":
    unittest.main()
