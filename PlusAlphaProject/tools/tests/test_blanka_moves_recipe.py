"""Receita dos golpes do Blanka: cada rotina do EX2 e a traduzida rodam no simulador MIPS com o mesmo estado sorteado; as
chamadas, os campos dos dois lutadores e os objetos tem de sair iguais, descontados o mapa de campos e as trocas manuais
(OVERRIDES). Tambem confere a decisao dos comandos e o cabecalho em dia. Precisa dos discos."""
import random
import struct
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent / "model_view2")]

import test_hayate_moves_recipe as HT  # noqa: E402  (simulador com as cargas desalinhadas e constantes)

try:
    import blanka_moves_recipe as R
    import ex2_translate as T
    HAVE = R.C.DISC_A.is_file() and R.C.DISC_E.is_file()
except Exception:                                            # pragma: no cover
    HAVE = False

EX2_F, EX2_STEP, ALPHA_F, ALPHA_STEP, OBJ = HT.EX2_F, HT.EX2_STEP, HT.ALPHA_F, HT.ALPHA_STEP, HT.OBJ
FIELDS = ((5, 1), (6, 1), (8, 2), (0x10, 4), (0x14, 4), (0x18, 4), (0x2C, 4), (0x38, 4), (0x40, 4), (0x44, 4), (0x4A, 2),
          (0x52, 2), (0x74, 1), (0x75, 1), (0x76, 1), (0x77, 1), (0x1C0, 2), (0x1C2, 2), (0x1C4, 2), (0x1C8, 4), (0x1CC, 4),
          (0x1D0, 4), (0x1D9, 1), (0x1DA, 2), (0x1E0, 2), (0x4E8, 2), (0x4EC, 2), (0x4F0, 2), (0x6C4, 4), (0x6C8, 4), (0x6CC, 4),
          (0x6EA, 2), (0xA24, 4), (0xA28, 4), (0xA2C, 4), (0xA4A, 2), (0x15C2, 2), (0x162C, 2), (0x162E, 2), (0x1630, 2),
          (0x1634, 4), (0x1638, 4), (0x163C, 4), (0x1640, 4), (0x1644, 4), (0x1648, 4), (0x164C, 4), (0x1650, 4), (0x16D4, 2),
          (0x16D6, 2), (0x16D8, 2), (0x16E4, 2), (0x16E6, 2), (0x16E8, 2), (0x16F4, 4), (0x16F8, 4), (0x16FC, 4), (0x1700, 4),
          (0x1760, 4), (0x1792, 2), (0x1796, 2), (0x1798, 2), (0x17AA, 1), (0x17AB, 1), (0x17AC, 1), (0x17AD, 1), (0x17AE, 1),
          (0x17AF, 1), (0x17B0, 1), (0x17B1, 1), (0x17B2, 1), (0x17B3, 1), (0x17B4, 1), (0x17B9, 1))
SMALL = {0x1634, 0x1638, 0x163C, 0x1640, 0x1644, 0x1648, 0x1650, 0x16F4, 0x16FC, 0x1760}
GLOBAL = ((0x801E6671, 1), (0x801E667C, 2), (0x801E66E4, 1), (0x801E5FBA, 2))
NARGS = {**HT.NARGS, "F_PIVOT": 2, "F_SPIN": 4, "F_HANDS": 3, "F_BEHIND": 1, "F_MASH": 3, "F_RAND": 0, "setanim": 2, "setanim2": 2,
         "anim": 2, "animat": 3, "light": 3, "spin_start": 2, "rebound_start": 2}
LOCALS = ("adv", "integ", "script", "sfx", "damage", "gb_pay", "gb_ball", "super_fx", "effect", "spark", "setanim", "setanim2", "anim", "animat", "light")
CALLED = ("spin_start", "spin_step", "rebound_start")
BY_TABLE = ("normal_common", "normal_river", "normal_clp", "normal_ahp", "normal_hp", "normal_ap", "normal_clk", "normal_rush")


@unittest.skipUnless(HAVE, "precisa dos discos")
class Moves(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = R.load_files()
        (cls.r1, cls.r2), cls.ids, cls.recs = R.build(cls.files)
        cls.ex2_image = {R.EX2_BASE + k: b for k, b in enumerate(cls.files["ex2_ovl"])}

    @staticmethod
    def image(rec):
        img = {}
        for at, words in rec.blocks.values():
            for k, b in enumerate(struct.pack(f"<{len(words)}I", *words)):
                img[at + k] = b
        return img

    def state(self, rnd):
        out = {}
        for who in (0, 1):
            for off, size in FIELDS:
                v = rnd.getrandbits(8 * size)
                if off in (5, 6):
                    v = rnd.randrange(8)
                elif off == 0x1E0:
                    v = rnd.choice([rnd.randrange(0, 0x70), rnd.randrange(0, 0x20), 5, 0xF, 0x18, 0x1E])
                elif off == 0x1DA:
                    v = rnd.choice(sorted(self.ids))
                elif off in SMALL:
                    v = rnd.choice([0, 1, 2, 3, 5, 7, 0x10, 0x20, 0x40, 0xFFFFFFFF])
                elif off == 0x17AF:
                    v = rnd.randrange(20)
                elif off == 0x17B0:
                    v = rnd.randrange(3)
                elif off in (0x76, 0x77):
                    v = rnd.randrange(4)
                elif off == 0x17AB:
                    v = rnd.choice([0, 1, 3])
                elif off == 8:
                    v = rnd.choice([0, 1, 2, 3, 0x10])
                elif off == 0x2C:
                    v = rnd.randrange(-0x400, 0x80) * 0x1000 & 0xFFFFFFFF
                elif off == 0x14:
                    v = rnd.choice([rnd.randrange(-0x100, 0) << 16, rnd.getrandbits(32)]) & 0xFFFFFFFF
                out[who, off] = v
            out[who, 0x70] = rnd.getrandbits(8)
        return out

    def pair(self, unit, rnd, rec, image):
        logs, side, state = [], rec.side, self.state(rnd)
        if unit.name == "ground_shave":                                   # carga 0..20 ate soltar; depois o nivel 0..3
            state[0, 0x1634] = rnd.randrange(21) if state[0, 5] == 2 else rnd.randrange(4)
        globals_ = {a: rnd.choice([0, 1, 3, 4, 6, rnd.getrandbits(8 * n)]) for a, n in GLOBAL}
        scratch = [rnd.getrandbits(16) for _ in range(4)]
        push = [rnd.choice([0, 0, 1]) for _ in range(4)]                 # tabela de reacao: [f77][f76 + 1]
        answers = [rnd.choice([0, 1, rnd.getrandbits(16)]) for _ in range(64)]
        table = rnd.choice([0x8002C070, 0x8002C0A0, 0x8002C0D0, 0x8002C100])
        mine = rnd.random() < 0.5
        for alpha in (False, True):
            sim = HT.Sim()
            base, step = (ALPHA_F, ALPHA_STEP) if alpha else (EX2_F, EX2_STEP)
            me, opp = base + step * side, base + step * (1 - side)
            fld = (lambda o: T.field(o, R.EXTRA_FIELDS)) if alpha else (lambda o: o)
            sim.mem.update(image if alpha else self.ex2_image)
            for (who, off), v in state.items():
                if alpha and off == 0x1DA:
                    v = self.ids[v]
                sim.poke((me, opp)[who] + fld(off), 2 if off == 0x70 else dict(FIELDS)[off], v)
            for a, b in ((me, opp), (opp, me)):
                sim.poke(a + 0x68, 4, b)
                sim.poke(a + 2, 1, 8 if alpha else 0x10)
            if mine:
                sim.poke(me + fld(0x16F8), 4, me)
            for a, n in GLOBAL:
                sim.poke(R.GLOBALS[a] if alpha else a, n, globals_[a])
            for k in range(4):
                sim.poke((0x801B2AF4 if alpha else 0x801D4EA4) + 4 * k, 4, 0x80310000 + 0x10 * k)
                sim.poke(0x80310000 + 0x10 * k, 4, 0)
                for j in range(4):
                    sim.poke(0x80310000 + 0x10 * k + j + 1, 1, push[(k + j) & 3])
                sim.poke(0x1F800000 + 4 * k, 4, scratch[k])
            if not alpha:
                sim.poke(0x801F4F03, 1, 1)                                # sem a camera do EX2
            log, count = [], [0]

            def name_of(p):
                return ("eu", p - me) if me <= p < me + step else ("outro", p - opp) if opp <= p < opp + step else p

            def stub(name):
                def run(s):
                    out = []
                    for k in range(NARGS.get(name, 1)):
                        a = (s.r[4 + k] if k < 4 else 0) & 0xFFFFFFFF
                        q = name_of(a)
                        if isinstance(q, tuple):
                            q = (q[0], q[1] if alpha or q[1] == 0 else T.field(q[1], R.EXTRA_FIELDS))
                        elif 0x8002C000 <= a < 0x80036000 or (alpha and a in image):
                            q = "tabela", bytes(s.rb(a + i) for i in range(4)).hex()
                        out.append(0 if name == "F_VOICE" and k == 0 else q)
                    log.append((name, tuple(out)))
                    k = count[0]
                    count[0] += 1
                    if name in ("effect", "F_EFFECT"):
                        return OBJ + 0x100 * k if answers[k % 64] else 0
                    return answers[k % 64] * 0x111 if name in ("F_SIN", "F_COS") else answers[k % 64]
                return run

            if alpha:
                targets = {**R.EXE, **{k: rec.labels[k] for k in LOCALS}, **{k: rec.where[k] for k in CALLED}}
                for n, a in targets.items():
                    if n != unit.name:
                        sim.stubs[a] = stub(n)
                entry = rec.where[unit.name]
            else:
                for a, n in R.CALLS.items():
                    if n != unit.name:
                        sim.stubs[a] = (lambda s: s.r[2]) if n is None else (lambda s: 0) if n == T.ZERO else stub(n)
                entry = unit.start
            sim.r[16:24] = [0x55AA0000 + k for k in range(8)]
            args = (me,)
            if unit.name == "spin_start":
                args = (me, 0x240)
            elif unit.name == "rebound_start":
                args = (me, rec.where["tab_8002C070"] + table - 0x8002C070 if alpha else table)
            sim.call(entry, args)
            self.assertEqual(sim.r[16:24], [0x55AA0000 + k for k in range(8)], f"{unit.name}: registradores salvos")
            self.assertEqual(sim.r[29], 0x801FF000, f"{unit.name}: pilha")
            final = {}
            for who, b in (("eu", me), ("outro", opp)):
                for off, size in FIELDS + ((0x70, 2),):
                    v = sim.rd(b + fld(off), size)
                    if off == 0x1DA and not alpha:
                        v = self.ids.get(v, v)
                    if off == 0x70:
                        v &= 0xFEFF                                      # bit 0x100: camera do EX2 no fim do Jungle Beat
                    p = name_of(v)
                    final[who, hex(off)] = p if size == 4 and isinstance(p, tuple) else v
            objects = {a: v for a, v in sim.mem.items() if OBJ <= a < OBJ + 0x10000}
            logs.append((log, final, objects, sim.r[2] if unit.name == "spin_step" else 0))
        return logs

    def compare(self, names, rounds1, rounds2, seed):
        rnd = random.Random(seed)
        for rec, rounds in ((self.r1, rounds1), (self.r2, rounds2)):
            image = self.image(rec)
            for unit in R.UNITS:
                if unit.name not in names:
                    continue
                seen = set()
                for k in range(rounds):
                    a, b = self.pair(unit, rnd, rec, image)
                    self.assertEqual(a[0], b[0], f"{unit.name} #{k}: chamadas")
                    self.assertEqual(a[1], b[1], f"{unit.name} #{k}: campos")
                    self.assertEqual(a[2:], b[2:], f"{unit.name} #{k}: objetos e resposta")
                    seen.update(n for n, _ in a[0])
                self.assertTrue(seen, unit.name)

    def test_normals_and_small_routines(self):
        self.compare({"normals", *CALLED, "guard_break", "rebound", "surprise_fwd", "surprise_back"}, 150, 15, 1)

    def test_rolls(self):
        self.compare({"rolling", "back_step", "vertical", "electricity"}, 200, 15, 2)

    def test_supers(self):
        self.compare({"ground_shave", "hurricane", "jungle_beat", "jungle_end", "super_elec"}, 200, 15, 3)

    def test_throws(self):
        self.compare({"throw_bite", "throw_jungle"}, 200, 15, 4)

    def test_every_unit_is_compared(self):
        named = {"normals", *CALLED, "guard_break", "rebound", "surprise_fwd", "surprise_back", "rolling", "back_step", "vertical",
                 "electricity", "ground_shave", "hurricane", "jungle_beat", "jungle_end", "super_elec", "throw_bite", "throw_jungle"}
        self.assertEqual({u.name for u in R.UNITS}, named | set(BY_TABLE))

    def test_the_animations_asked_by_ex2_id(self):
        sim = HT.Sim()
        sim.mem.update(self.image(self.r1))
        for name, exe in (("setanim", "F_SETANIM"), ("setanim2", "F_SETANIM2"), ("anim", "F_ANIM"), ("animat", "F_ANIMAT")):
            for k, w in enumerate((0x03E00008, 0x24020000 | len(name))):        # jr ra; v0 = marca de quem respondeu
                sim.poke(R.EXE[exe] + 4 * k, 4, w)
            for i in (0xD, 0x300, 0x31F, 0x36D):
                sim.call(self.r1.labels[name], (7, i, 9))
                self.assertEqual((sim.r[2], sim.r[4:7]), (len(name), [7, self.ids.get(i, i), 9]))

    # ------------------------------------------------------------------------------------------------- decisao
    def decide(self, match, **fields):
        sim = HT.Sim()
        sim.mem.update(self.image(self.r1))
        f, opp = ALPHA_F, ALPHA_F + ALPHA_STEP
        sim.poke(f + 0x68, 4, opp)
        sim.poke(0x801D39C4, 2, fields.pop("enche", 1))
        only = fields.pop("so", None)                                     # responde so ao comando deste estado
        for off, v in fields.items():
            sim.poke(f + int(off[1:], 16), 2 if off in ("x1500", "x1502", "x1504", "x1506", "x70") else 1, v)
        out, order = {}, []

        def matcher(s):
            order.append((s.r[5] - f, s.rb(s.r[29] + 0x10)))
            if s.r[6] == self.r1.where[match] and only in (None, s.rb(s.r[29] + 0x10)):
                s.poke(s.r[7], 1, 2)
                out["entrada"] = s.rd(f + 0x1500, 2)
                return 1
            return 0

        sim.stubs[R.EXE["F_MATCH"]] = matcher
        sim.stubs[R.EXE["F_PERM"]] = lambda s: out.update(limite=s.r[5], pedido=s.r[6], de=s.rb(f + 0x1517)) or 1
        sim.stubs[R.EXE["F_SETMODE"]] = lambda s: out.update(modo=s.r[5]) or 0
        sim.call(self.r1.labels["decide"], (f,))
        out.update(estado=sim.rb(f + 0x1517), forca=sim.rb(f + 0x1518), barra=sim.rb(f + 0x1515), depois=sim.rd(f + 0x1500, 2),
                   seguinte=sim.rd(f + R.ELEC_NEXT, 4), recuo=sim.rd(f + R.BACK_PUNCH, 4), ordem=order)
        return out

    def test_the_decision_follows_the_ex2_rules(self):
        for tab, state, gain in (("TAB_BFP", 1, 3), ("TAB_DUK", 4, 4), ("TAB_MASH", 2, 3)):
            got = self.decide(tab)
            self.assertEqual((got["modo"], got["estado"], got["forca"], got["barra"], got["limite"]), (0x13, state, 2, gain, 6), tab)
            self.assertNotIn("modo", self.decide(tab, x1513=3), "no ar")
            self.assertEqual(self.decide(tab, enche=0)["barra"], 0)
        self.assertNotIn("modo", self.decide("TAB_BFK"))                                      # ao soltar o chute
        self.assertEqual(self.decide("TAB_BFK", x1506=0x40)["estado"], 3)
        for tab, state, air in (("TAB_BFBFP", 5, 0), ("TAB_BFBFK", 8, 0), ("TAB_236236P", 7, 3)):
            self.assertNotIn("modo", self.decide(tab, x1515=49, x1513=air))
            self.assertNotIn("modo", self.decide(tab, x1515=50, x1513=3 - air))
            self.assertEqual(self.decide(tab, x1515=50, x1513=air)["estado"], state)
        self.assertNotIn("modo", self.decide("TAB_236236K", x1515=150))
        self.assertNotIn("modo", self.decide("TAB_236236K", x1515=149, x1500=0x640))
        self.assertEqual(self.decide("TAB_236236K", x1515=150, x1500=0x640)["estado"], 14)
        self.assertEqual(self.decide("TAB_KKK")["estado"], 9)
        self.assertEqual(self.decide("TAB_KKK", x1500=0x8000)["estado"], 10)
        self.assertEqual(self.decide("TAB_PK", x1515=50)["estado"], 0)

    def test_the_electricity_goes_on_while_he_mashes(self):
        got = self.decide("TAB_MASH", x1512=0x13, x1517=2)
        self.assertNotIn("modo", got)
        self.assertEqual((got["estado"], got["seguinte"]), (2, 2))

    def test_a_rebound_counts_as_the_move_that_hit(self):
        """No EX2 a volta de um golpe (estado 13) entra na permissao como o golpe que bateu: um super cancela, ele mesmo nao."""
        got = self.decide("TAB_BFBFP", x1512=0x13, x1517=13, x13A4=1, x1515=50)
        self.assertEqual((got["de"], got["estado"], got["limite"]), (1, 5, R.SUPER_FROM_SPECIAL))
        self.assertEqual(self.decide("TAB_MASH", x1512=0x12, x1517=13, x13A4=1)["de"], 13)
        self.assertEqual(self.decide("TAB_PK", x1512=0x13, x1517=13, x13A4=1)["estado"], 13)  # sem barra: segue voltando

    def test_a_punch_during_the_back_step_turns_it_back(self):
        """EX2 0x8002E9CC: qualquer soco apertado grava +0x16FC, que o pulo do Back Step le ao sair do chao."""
        self.assertEqual(self.decide("TAB_BFP", so=99, x1506=0x100)["recuo"], 0x80)
        self.assertEqual(self.decide("TAB_BFP", so=99, x1506=0x40)["recuo"], 0)

    def test_the_state_each_command_cannot_leave(self):
        want = {14: 6, 8: 12}
        for state, _ctr, tab, _lim, bar, _gain, bits, _no in R.COMMANDS:
            air = 3 if bits & R.B_AIR else 0
            got = self.decide(tab, so=state, x1515=bar, x1513=air, x1506=0x40, x1500=0x640 | (0x8000 if bits & R.B_BACK else 0))
            self.assertEqual((got["estado"], got["pedido"]), (state, want.get(state, state)))

    def test_only_the_hurricane_is_mirrored(self):
        self.assertEqual(self.decide("TAB_236236P", x1515=50, x1513=3, x1500=0x2000, x70=4)["entrada"], 0x8000)
        self.assertEqual(self.decide("TAB_BFBFK", x1515=50, x1500=0x2000, x70=4)["entrada"], 0x2000)

    def test_every_command_is_read_every_frame(self):
        want = [(row[1], row[0]) for row in R.COMMANDS]
        for air in (0, 3):
            self.assertEqual(self.decide("TAB_BFP", x1513=air, so=99)["ordem"], want)

    # --- comandos na mao de uma pessoa: o combinador e a permissao sao os do executavel do alpha ---------------------------
    DIRS = {5: 0, 6: 0x2000, 4: 0x8000, 2: 0x4000, 8: 0x1000, 3: 0x6000, 1: 0xC000, 9: 0x3000, 7: 0x9000}
    BUTTONS = {"LP": 0x800, "MP": 0x100, "HP": 0x80, "LK": 0x400, "MK": 0x200, "HK": 0x40}

    def play(self, steps, bar=150, air_from=None, normal=None, land=None, pause=(), hit=True):
        """[(quadro, golpe)] que a decisao soltou; steps = [(direcao, botoes, quadros)]. Um botao que nao vira golpe comeca um
        normal (modo 0x12, contador de +0x1521), como no jogo. `normal` = (contador, acertou) de um normal em curso quando o primeiro botao desce;
        `land` = quadro em que ele pousa, na volta de um Rolling que acertou (modo 0x13, golpe 13);
        `pause` = quadros de pausa do acerto; `hit` = False: o especial ainda nao acertou."""
        exe = self.files["exe_a"]
        base = R.u32(exe, 0x18)
        sim, f = HT.Sim(), ALPHA_F
        for lo, hi in ((0x80158194, 0x80159330), (0x8015D718, 0x8015D8E4), (0x801B2AF4, 0x801B3140), (0x801B2000, 0x801B2AF4)):
            sim.load(lo, exe[0x800 + lo - base:0x800 + hi - base])
        sim.mem.update(self.image(self.r1))
        sim.poke(f + 0x68, 4, f + ALPHA_STEP)
        sim.poke(f + 0x1515, 1, bar)
        sim.poke(0x801D39B9, 1, 4)
        got, frame, before = [], 0, [0, 0]
        sim.stubs[R.EXE["F_SETMODE"]] = lambda s: (got.append((frame, s.rb(f + 0x1517))), s.poke(f + 0x1512, 1, s.r[5]))[0] or 0
        sim.poke(f + 0x1517, 1, 99)
        if land is not None:
            for off, size, v in ((0x1512, 1, 0x13), (0x1517, 1, 13), (R.REBOUND_FROM, 1, 1), (0x1521, 1, 20), (0x70, 2, 0x4000 * hit)):
                sim.poke(f + off, size, v)
        for d, buttons, n in [*steps, (5, (), 12)]:
            for _ in range(n):
                now = self.DIRS[d] | sum(self.BUTTONS[b] for b in buttons)
                for off, v in ((0x1500, now), (0x1502, before[0]), (0x1504, before[1]), (0x1506, now & ~before[0])):
                    sim.poke(f + off, 2, v)
                if normal and buttons:
                    sim.poke(f + 0x1512, 1, 0x12)
                    sim.poke(f + 0x1521, 1, normal[0])
                    sim.poke(f + ALPHA_STEP + 0x1512, 1, 0x1C if normal[1] else 0)
                    normal = None
                air = frame < land if land is not None else air_from is not None and frame >= air_from
                sim.poke(f + 0x1513, 1, 3 if air else 0)
                sim.poke(f + 0x73, 1, max(0, pause[-1] + 1 - frame) if frame in pause else 0)
                sim.poke(f + 0x74, 1, 2)                              # fim da lista da classe 0 de pausas
                sim.call(self.r1.labels["decide"], (f,))
                if got:
                    return got[0]
                mode, count = sim.rb(f + 0x1512), sim.rb(f + 0x1521)
                if mode == 0x12:
                    sim.poke(f + 0x1521, 1, count + 1)
                    if count > 32:
                        sim.poke(f + 0x1512, 1, 0)
                elif not mode and now & ~before[0] & 0xFC0:
                    sim.poke(f + 0x1512, 1, 0x12)
                    sim.poke(f + 0x1521, 1, 0)
                before, frame = [now, before[0]], frame + 1
        return None

    @staticmethod
    def bfbf(button, charge=58, step=4, early=0, late=0, gap=0, back=4):
        out = [(back, (), charge), (5, (), gap), (6, (), step), (5, (), gap), (4, (), step - early), (4, (button,), early), (5, (), gap)]
        return [*out, (6, (), late), (6, (button,) if early <= 3 else (), 5)]

    def test_the_charge_supers_come_out_by_hand(self):
        for button, state, cases in (("HP", 5, ({"back": 1}, {"step": 9}, {"step": 14}, {"late": 13}, {"early": 2}, {"early": 5, "step": 8})),
                                     ("LK", 8, ({"charge": 33}, {"gap": 4, "step": 6}, {"late": 5}, {"early": 1, "step": 6}))):
            for kw in cases:
                got = self.play(self.bfbf(button, **kw))
                self.assertIsNotNone(got, (button, kw))
                self.assertEqual(got[1], state, (button, kw))

    def test_the_charge_specials_stay_as_they_were(self):
        for button, state in (("HP", 1), ("HK", 3)):
            self.assertEqual(self.play([(4, (), 60), (6, (), 2), (6, (button,), 4)])[1], state)
            self.assertIsNone(self.play([(4, (), 35), (6, (), 2), (6, (button,), 4)]), "carga curta")
            self.assertEqual(self.play(self.bfbf(button), bar=49)[1], state, "sem barra")
        self.assertIsNone(self.play(self.bfbf("HP", charge=20)))
        self.assertIsNone(self.play([(4, (), 60), (6, (), 4), (4, (), 6), (4, ("HP",), 4), (5, (), 30), (6, (), 4)]), "frente tarde demais")

    def test_the_hurricane_may_start_on_the_ground(self):
        q = [(2, (), 4), (3, (), 4), (6, (), 4), (2, (), 4), (3, (), 4)]
        self.assertEqual(self.play([(9, (), 6), *q, (6, ("HP",), 4)], air_from=4)[1], 7)
        self.assertEqual(self.play([*q, (6, (), 3), (9, (), 8), (9, ("HP",), 4)], air_from=27)[1], 7)
        self.assertEqual(self.play([*q, (9, (), 12), (9, ("LP",), 4)], air_from=24)[1], 7)
        self.assertIsNone(self.play([*q, (6, ("HP",), 4)]), "no chao nao sai")
        self.assertIsNone(self.play([(2, (), 4), (3, (), 4), (6, (), 4), (9, (), 8), (9, ("HP",), 4)], air_from=16), "um giro so")

    def test_holding_down_does_not_spend_the_level_three(self):
        """No motor o contador recomeca a cada 10 quadros de "baixo", e a diagonal que vinha nesse quadro se perdia."""
        kicks = ("LK", "MK", "HK")
        for hold in range(9, 21):
            got = self.play([(2, (), hold), (3, (), 3), (6, (), 3), (2, (), 3), (3, (), 3), (6, kicks, 5)])
            self.assertEqual(got and got[1], 14, hold)

    def test_a_ground_super_waits_for_the_landing(self):
        """Pedido na volta de um especial que acertou, sai no quadro em que ele pousa; tarde demais, nao."""
        steps = self.bfbf("HP", charge=34)
        for land, out in ((53, (53, 5)), (90, (90, 5)), (100, None)):
            self.assertEqual(self.play([*steps, (5, (), 40)], land=land), out)
        self.assertIsNone(self.play([*steps, (5, (), 20)], land=62, hit=False), "o especial nao acertou")
        q = [(2, (), 3), (3, (), 3), (6, (), 3), (2, (), 3), (3, (), 3)]
        self.assertEqual(self.play([*q, (6, ("HP",), 4)], land=40)[1], 7)
        self.assertEqual(self.play([*q, (6, ("LK",), 1), (6, ("LK", "MK", "HK"), 4), (5, (), 30)], land=30), (30, 14))
        self.assertIsNone(self.play([*q, (6, ("LK", "HK"), 4), (5, (), 30)], land=30), "faltou um chute")

    def test_the_level_three_survives_the_pause_of_a_hit(self):
        q = [(2, (), 3), (3, (), 3), (6, (), 3), (2, (), 3), (3, (), 3)]
        for kicks in ([(6, ("LK", "MK", "HK"), 5)], [(6, ("MK",), 1), (6, ("MK", "HK"), 1), (6, ("LK", "MK", "HK"), 4)]):
            self.assertEqual(self.play([*q, *kicks, (5, (), 10)], pause=range(12, 26)), (25, 14))
        self.assertIsNone(self.play([*q, (6, ("LK", "HK"), 5), (5, (), 10)], pause=range(12, 26)))

    def test_back_held_after_a_rolling_is_a_charge(self):
        """Depois do Rolling o "tras" conta como terceiro passo do super; se o quarto nao vem, os quadros valem como carga."""
        self.assertEqual(self.play([(4, (), 58), (6, (), 4), (4, (), 33), *self.bfbf("HP", charge=0)[1:]])[1], 5)
        self.assertEqual(self.play([(1, (), 58), (8, (), 4), (1, (), 33), *self.bfbf("HK", charge=0)[1:]])[1], 8)

    def test_a_normal_that_hit_gives_more_time_to_the_super(self):
        for count, hit, out in ((17, 0, 5), (18, 0, None), (R.SUPER_LIMIT_HIT, 1, 5), (R.SUPER_LIMIT_HIT + 1, 1, None)):
            got = self.play(self.bfbf("HP")[:-1] + [(6, ("HP",), 1)], normal=(count, hit))
            self.assertEqual(got and got[1], out, (count, hit))

    def test_the_kick_throw_turns_the_two_around(self):
        """O chute e a mesma mordida, precedida de meia volta em torno do meio da dupla."""
        self.assertEqual([R.u32(struct.pack("<3I", *self.r1.blocks["tab_8002C54C"][1]), 4 * k) for k in range(3)],
                         [self.r1.where["throw_bite"], self.r1.labels["kick_bite"], self.r1.where["throw_jungle"]])
        sim, f, o = HT.Sim(), ALPHA_F, ALPHA_F + ALPHA_STEP
        sim.mem.update(self.image(self.r1))
        sim.poke(f + 0x68, 4, o)
        pos = {f: (-114 << 16, 30 << 16), o: (126 << 16, -20 << 16)}
        for who, (x, z) in pos.items():
            sim.poke(who + 0x10, 4, x)
            sim.poke(who + 0x18, 4, z)
        sim.poke(f + 0x4A, 2, 0xC00)
        sim.poke(o + 0x4A, 2, 0x400)
        sim.poke(f + 5, 1, 1)
        bites = []
        sim.stubs[self.r1.where["throw_bite"]] = lambda s: bites.append(s.r[4]) or 0
        entry = self.r1.labels["kick_bite"]
        jump = 0x08000000 | (self.r1.where["throw_bite"] & 0x0FFFFFFF) >> 2
        self.assertIn(jump, [sim.rd(entry + 4 * k, 4) for k in range(120)])
        sim.poke(self.r1.where["throw_bite"], 4, 0x03E00008)                     # jr ra; nop
        sim.poke(self.r1.where["throw_bite"] + 4, 4, 0)
        for q in range(30):
            sim.poke(f + 0x1DA, 2, q)
            sim.call(entry, (f,))
        for who, other in ((f, o), (o, f)):
            for off, want in zip((0x10, 0x18), pos[other]):
                got = sim.rd(who + off, 4)
                self.assertLess(abs((got - (got >> 31 << 32)) - want) >> 16, 2)
        self.assertEqual((sim.rd(f + 0x4A, 2), sim.rd(f + 0x52, 2), sim.rd(o + 0x4A, 2)), (0x400, 0x400, 0xC00))

    def test_the_header_is_up_to_date(self):
        self.assertEqual(R.check(self.files), [])
        self.assertEqual(R.HEADER_PATH.read_text(encoding="utf-8"), R.emit_header(self.files))


if __name__ == "__main__":
    unittest.main()
