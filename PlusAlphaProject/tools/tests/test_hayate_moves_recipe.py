"""Receita dos golpes do Hayate: cada rotina do EX2 e a traduzida rodam no simulador MIPS com o mesmo estado sorteado; as
chamadas (funcao e argumentos), as gravacoes nos dois lutadores e nos objetos e a memoria final tem de ser as mesmas,
descontado o mapa de campos. Tambem confere a decisao de comandos, a escala de tempo e o cabecalho em dia. Precisa dos
discos."""
import random
import struct
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent / "model_view2")]

try:
    import ex2_translate as T
    import hayate_moves_recipe as R
    HAVE = R.C.DISC_A.is_file() and R.C.DISC_E.is_file()
except Exception:                                            # pragma: no cover
    HAVE = False
from mips_sim import SimFull, s16  # noqa: E402

EX2_F, EX2_STEP = 0x801E7FD0, 0x187C
ALPHA_F, ALPHA_STEP = 0x801D4EA0, 0x1528
OBJ = 0x80300000                                             # objetos de efeito, no mesmo lugar nos dois
# campos que as rotinas leem ou gravam (EX2) e o tamanho
FIELDS = ((5, 1), (6, 1), (8, 2), (0xA, 2), (0xC, 2), (0x10, 4), (0x14, 4), (0x18, 4), (0x28, 4), (0x2C, 4), (0x30, 4),
          (0x38, 4), (0x40, 4), (0x44, 4), (0x48, 4), (0x4C, 4), (0x52, 2), (0x74, 1), (0x75, 1), (0x11A, 2), (0x1C0, 2),
          (0x1C2, 2), (0x1C4, 2), (0x1CA, 2), (0x1CE, 2), (0x1D2, 2), (0x1D9, 1), (0x1DA, 2), (0x1E0, 2), (0x1E2, 1), (0x260, 4),
          (0x264, 4), (0x268, 4), (0x2A6, 2), (0x2AA, 2), (0x2AE, 2), (0xF0C, 4), (0x1194, 4), (0x15C2, 2), (0x1634, 4),
          (0x1638, 4), (0x163C, 4), (0x164C, 4), (0x16F4, 4), (0x16F8, 4), (0x1700, 4), (0x1704, 4), (0x1708, 4), (0x1760, 4),
          (0x1792, 2), (0x1796, 2), (0x17AA, 1), (0x17AB, 1), (0x17AC, 1), (0x17AD, 1), (0x17AE, 1), (0x17AF, 1), (0x17B0, 1),
          (0x17B1, 1), (0x17B2, 1), (0x17B3, 1), (0x17B4, 1))
GLOBAL = ((0x801E6670, 1), (0x801E6671, 1), (0x801E667C, 2), (0x801E66E4, 1), (0x801E5FBA, 2))
NARGS = {"F_ANIM": 2, "F_SETANIM": 2, "F_SETANIM2": 2, "F_ANIMAT": 3, "F_TURN": 2, "F_FACE": 2, "F_POS": 2, "F_VOICE": 4,
         "F_SETMODE": 2, "F_RECOVER": 2, "F_CHAIN": 2, "F_REACH": 4, "F_LANDBONE": 3, "F_SHAKE": 2, "sfx": 2, "script": 3,
         "effect": 3, "spark": 2, "super_fx": 1, "F_SIN": 1, "F_COS": 1, "F_EFFECT": 0}
ANIM_ARG = ("F_ANIM", "F_SETANIM", "F_SETANIM2", "F_ANIMAT")


class Sim(SimFull):
    """Mais as cargas e gravacoes desalinhadas (lwl, lwr, swl, swr), que copiam a orientacao para o efeito."""

    def alu(self, pc):
        w = self.fetch(pc)
        op, rs, rt = w >> 26, w >> 21 & 31, w >> 16 & 31
        if op == 0 and w & 63 == 7:                          # srav (a permissao do executavel)
            v = self.r[rt] & 0xFFFFFFFF
            self.r[w >> 11 & 31] = ((v - (v >> 31 << 32)) >> (self.r[rs] & 31)) & 0xFFFFFFFF
            return None
        if op not in (0x22, 0x26, 0x2A, 0x2E):
            return super().alu(pc)
        a = (self.r[rs] + s16(w & 0xFFFF)) & 0xFFFFFFFF
        base, k, v = a & ~3, a & 3, self.r[rt]
        if op == 0x22:
            keep = (1 << (24 - 8 * k)) - 1
            self.r[rt] = (self.rd(base, 4) << (24 - 8 * k)) & 0xFFFFFFFF | v & keep
        elif op == 0x26:
            keep = 0xFFFFFFFF ^ (0xFFFFFFFF >> 8 * k)
            self.r[rt] = self.rd(base, 4) >> 8 * k | v & keep
        elif op == 0x2A:
            for i in range(k + 1):
                self.st(base + i, 1, v >> (24 - 8 * k + 8 * i))
        else:
            for i in range(4 - k):
                self.st(a + i, 1, v >> 8 * i)


@unittest.skipUnless(HAVE, "precisa dos discos")
class Moves(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = R.load_files()
        (cls.r1, cls.r2), cls.ids, cls.recs = R.build(cls.files)
        cls.ex2_image = {R.EX2_BASE + k: b for k, b in enumerate(cls.files["ex2_ovl"])}

    def image(self, rec):
        img = {}
        for at, words in rec.blocks.values():
            for k, b in enumerate(struct.pack(f"<{len(words)}I", *words)):
                img[at + k] = b
        return img

    def pair(self, unit, rnd, rec, image):
        """Um estado sorteado nas duas versoes; devolve os dois registros de eventos."""
        logs = []
        side = rec.side
        state = {}
        anims = sorted(self.ids)
        for who in (0, 1):
            for off, size in FIELDS:
                v = rnd.getrandbits(8 * size)
                if off in (5, 6):
                    v = rnd.randrange(16)
                elif off == 0x1E0:
                    v = rnd.choice([rnd.randrange(0, 0x90), rnd.randrange(0, 0x20)])
                elif off == 0x1DA:
                    v = rnd.choice(anims)
                elif off in (0x1634, 0x1638, 0x163C, 0x1700, 0x1704):
                    v = rnd.choice([0, 1, 2, 5, 7, 0x10]) & 0xFFFFFFFF
                elif off == 0x17AF:
                    v = rnd.randrange(19)
                elif off == 0x17B0:
                    v = rnd.randrange(3)
                elif off == 0x17AB:
                    v = rnd.choice([0, 1, 3])
                elif off in (8, 0xA, 0xC):
                    v = rnd.choice([0, 1, 2, 3, 0x10])
                elif off in (0x264, 0xF0C, 0x1194, 0x14, 0x2C):
                    v = rnd.randrange(-0x400, 0x80) * (0x10000 if off in (0x14, 0x2C) else 1) & 0xFFFFFFFF
                state[who, off] = v
            state[who, 0x70] = rnd.getrandbits(8)
        globals_ = {a: rnd.choice([0, 1, 3, 5, rnd.getrandbits(8 * n)]) for a, n in GLOBAL}
        scratch = [rnd.getrandbits(16) for _ in range(4)]
        answers = [rnd.choice([0, 1, rnd.getrandbits(16)]) for _ in range(64)]
        for alpha in (False, True):
            sim = Sim()
            base, step = (ALPHA_F, ALPHA_STEP) if alpha else (EX2_F, EX2_STEP)
            me, opp = base + step * side, base + step * (1 - side)
            fld = (lambda o: T.field(o, R.EXTRA_FIELDS)) if alpha else (lambda o: o)
            if alpha:
                sim.mem.update(image)
            else:
                sim.mem.update(self.ex2_image)
            for (who, off), v in state.items():
                size = 2 if off == 0x70 else dict(FIELDS)[off]
                if alpha and off == 0x1DA:
                    v = self.ids[v]
                sim.poke((me, opp)[who] + fld(off), size, v)
            sim.poke(me + 0x68, 4, opp)
            sim.poke(opp + 0x68, 4, me)
            sim.poke(me + 2, 1, 1 if alpha else 0x1E)
            sim.poke(opp + 2, 1, 1 if alpha else 0x1E)
            if state[0, 0x1708] & 1:                          # as vezes "acertei"
                sim.poke(me + fld(0x1708), 4, me)
            for a, n in GLOBAL:
                sim.poke(R.GLOBALS[a] if alpha else a, n, globals_[a])
            for k, v in enumerate(scratch):
                sim.poke(0x1F800000 + 4 * k, 4, v)
            log, count = [], [0]

            def name_of(p):
                if me <= p < me + step:
                    return ("eu", p - me)
                if opp <= p < opp + step:
                    return ("outro", p - opp)
                return p

            def back(p):
                n = name_of(p)
                return n if isinstance(n, tuple) else p

            def stub(name):
                def run(s):
                    n = NARGS.get(name, 1)
                    args = [s.r[4 + k] & 0xFFFFFFFF for k in range(n)]
                    if name in ANIM_ARG and args[1] >= 0x300:
                        if not alpha:                         # o id que o alpha pediria
                            args[1] = self.ids[args[1]]
                    if name == "F_VOICE":
                        self.assertEqual(args[0], 1 if alpha else 0x1E)      # o id do lutador, de +2
                        args[0] = 0
                    out = []
                    for a in args:
                        q = back(a)
                        if isinstance(q, tuple):
                            off = q[1] if alpha or q[1] == 0 else T.field(q[1], R.EXTRA_FIELDS)
                            q = (q[0], off)
                        elif 0x8002C000 <= a < 0x80036000 or (alpha and a in image):
                            q = "tabela", bytes(s.rb(a + k) for k in range(4)).hex()
                        out.append(q)
                    log.append((name, tuple(out)))
                    k = count[0]
                    count[0] += 1
                    if name in ("effect", "F_EFFECT"):
                        return OBJ + 0x100 * k if answers[k % 64] else 0
                    return answers[k % 64] * 0x111 if name in ("F_SIN", "F_COS") else answers[k % 64]
                return run

            if alpha:
                targets = {**R.EXE, **{k: rec.labels[k] for k in ("adv", "integ", "script", "sfx", "damage", "gb_pay", "super_fx",
                                                                "effect", "spark", "gb_ball")}}
                for n, a in targets.items():
                    sim.stubs[a] = stub(n)
                entry = rec.where[unit.name]
            else:
                for a, n in R.CALLS.items():
                    if n is None:
                        sim.stubs[a] = lambda s: s.r[2]
                    elif n == T.ZERO:
                        sim.stubs[a] = lambda s: 0
                    else:
                        sim.stubs[a] = stub(n)
                entry = unit.start
            sim.r[16:24] = [0x55AA0000 + k for k in range(8)]
            sim.call(entry, (me,))
            self.assertEqual(sim.r[16:24], [0x55AA0000 + k for k in range(8)], f"{unit.name}: registradores salvos")
            self.assertEqual(sim.r[29], 0x801FF000, f"{unit.name}: pilha")
            final = {}
            for who, b in (("eu", me), ("outro", opp)):
                for off, size in FIELDS + ((0x70, 2),):
                    v = sim.rd(b + fld(off), size)
                    if off == 0x1DA and not alpha:
                        v = self.ids.get(v, v)
                    if off == 0x1634 and not alpha and v in self.ids:       # animacao de resposta do contra-ataque
                        v = self.ids[v]
                    p = name_of(v)
                    final[who, off] = p if size == 4 and isinstance(p, tuple) else v
            objects = {a: v for a, v in sim.mem.items() if OBJ <= a < OBJ + 0x10000}
            logs.append((log, final, objects))
        return logs

    def test_every_routine_behaves_like_the_ex2_one(self):
        rnd = random.Random(1234)
        for rec in (self.r1, self.r2):
            image = self.image(rec)
            for unit in R.UNITS:
                if unit.name in ("normal_common", "normal_lp", "normal_clp", "normal_fhp"):
                    continue                                 # alcancadas pela tabela de `normals`
                seen = set()
                for k in range(300 if rec.side == 0 else 25):
                    a, b = self.pair(unit, rnd, rec, image)
                    self.assertEqual(a[0], b[0], f"{unit.name} #{k}: chamadas")
                    self.assertEqual(a[1], b[1], f"{unit.name} #{k}: campos")
                    self.assertEqual(a[2], b[2], f"{unit.name} #{k}: objetos")
                    seen.update(n for n, _ in a[0])
                self.assertTrue(seen, unit.name)

    def test_the_time_scale_steps_like_the_accumulator(self):
        image = self.image(self.r1)
        for scale, want in ((100, 20), (200, 40), (50, 10), (130, 26), (45, 9)):
            sim = Sim()
            sim.mem.update(image)
            calls = []
            sim.stubs[R.EXE["F_ADV"]] = lambda s, c=calls: c.append("a") or 0
            sim.stubs[R.EXE["F_INTEG"]] = lambda s, c=calls: c.append("i") or 0
            sim.poke(ALPHA_F + 0x1474, 2, scale)
            sim.poke(ALPHA_F + 0x1DA, 2, 5)
            for _ in range(20):
                sim.call(self.r1.labels["adv"], (ALPHA_F,))
                sim.call(self.r1.labels["integ"], (ALPHA_F,))
            self.assertEqual((calls.count("a"), calls.count("i")), (want, want), scale)

    def test_a_grabbed_opponent_moves_once_per_frame_and_keeps_his_fields(self):
        """O adversario no modo 0x1D nao tem os campos da escala: com zero ali a animacao dele nunca acabava e o arremesso
        nao soltava (visto no jogo em 2026-12-25)."""
        image = self.image(self.r1)
        for junk in (0, 0xFFFF, 250):
            sim = Sim()
            sim.mem.update(image)
            calls = []
            sim.stubs[R.EXE["F_ADV"]] = lambda s, c=calls: c.append("a") or 0
            sim.stubs[R.EXE["F_INTEG"]] = lambda s, c=calls: c.append("i") or 0
            sim.poke(ALPHA_F + 0x1512, 1, 0x1D)
            sim.poke(ALPHA_F + 0x1DA, 2, 5)
            sim.poke(ALPHA_F + 0x1474, 2, junk)
            sim.poke(ALPHA_F + 0x1476, 2, junk)
            for _ in range(20):
                sim.call(self.r1.labels["integ"], (ALPHA_F,))
                sim.call(self.r1.labels["adv"], (ALPHA_F,))
            self.assertEqual((calls.count("a"), calls.count("i")), (20, 20), junk)
            self.assertEqual((sim.rd(ALPHA_F + 0x1474, 2), sim.rd(ALPHA_F + 0x1476, 2)), (junk, junk))

    def perm(self, limit, state, mode, count, hit, now=5):
        """A permissao de verdade do executavel do alpha (0x8015D718)."""
        sim = Sim()
        exe, lo, hi = self.files["exe_a"], R.EXE["F_PERM"], 0x8015D8E4
        sim.mem.update({a: exe[a - 0x80101000 + 0x800] for a in range(lo, hi)})
        sim.poke(ALPHA_F + 0x68, 4, ALPHA_F + ALPHA_STEP)
        sim.poke(ALPHA_F + 0x1512, 1, mode)
        sim.poke(ALPHA_F + 0x1517, 1, now)
        sim.poke(ALPHA_F + 0x1521, 1, count)
        sim.poke(ALPHA_F + 0x70, 2, 0x4000 if hit else 0)
        sim.call(lo, (ALPHA_F, limit, state))
        return sim.r[2] & 0xFFFF

    def test_a_super_cancels_specials_and_other_supers(self):
        """O limite 0x11 do EX2 nunca libera especial -> super no alpha (visto pelo usuario em 2026-12-25)."""
        self.assertEqual(self.perm(0x11, 7, 0x13, 20, True, now=3), 0)
        for tab, fields, state in (("TAB_236236P", {"x1515": 50}, 5), ("TAB_236236K", {"x1515": 50}, 6),
                                   ("TAB_214214P", {"x1515": 50, "x1513": 3}, 7),
                                   ("TAB_214214P", {"x1515": 150, "x1500": 0x980}, 8)):
            limit = self.decide(tab, x1512=0x13, **fields)["limite"]
            self.assertEqual(limit, R.SUPER_FROM_SPECIAL)
            self.assertEqual(self.perm(limit, state, 0x13, 20, True, now=3), 1, "acertou")
            self.assertEqual(self.perm(limit, state, 0x13, 20, False, now=3), 0, "no vazio")
            self.assertEqual(self.perm(limit, state, 0x13, 10, True, now=3), 0, "cedo demais")
            self.assertEqual(self.perm(limit, state, 0x13, 20, True, now=state), 0, "nele mesmo")
            normal = self.decide(tab, x1512=0x12, **fields)["limite"]
            self.assertEqual(normal, 0x11)
            self.assertEqual([self.perm(normal, state, 0x12, n, False) for n in (0x11, 0x12)], [1, 0])
        for tab in ("TAB_236P", "TAB_236K", "TAB_623P", "TAB_421P"):
            self.assertEqual(self.decide(tab, x1512=0x13)["limite"], 6)

    def test_every_command_is_read_on_the_ground_and_in_the_air(self):
        """O combinador anda uma direcao por quadro: sem ser chamado no chao, o 214214 comecado antes de o Hisen-Zan sair do
        chao se perdia (visto em 2026-12-25)."""
        for air in (0, 3):
            sim = Sim()
            sim.mem.update(self.image(self.r1))
            sim.poke(ALPHA_F + 0x68, 4, ALPHA_F + ALPHA_STEP)
            sim.poke(ALPHA_F + 0x1513, 1, air)
            seen = []
            sim.stubs[R.EXE["F_MATCH"]] = lambda s, c=seen: c.append(s.r[5] - ALPHA_F) or 0
            sim.stubs[R.EXE["F_MASH"]] = lambda s: 0
            sim.call(self.r1.labels["decide"], (ALPHA_F,))
            self.assertEqual(seen, [row[1] for row in R.COMMANDS])

    def test_only_a_super_clears_a_half_done_super(self):
        clears = {"TAB_236236P": 0x1358, "TAB_236236K": 0x1354}
        for tab in ("TAB_236P", "TAB_236K", "TAB_623P", "TAB_421P", "TAB_236236P", "TAB_236236K"):
            got = self.decide(tab, x1515=50, x1354=4, x1358=4, x1364=4, x1478=9)
            for off in (0x1354, 0x1358, 0x1364):
                self.assertEqual(got[off], 0 if clears.get(tab) == off else 4, (tab, hex(off)))
            self.assertEqual(got[0x1478], 0)

    def decide(self, match, **fields):
        """Roda a decisao com o combinador respondendo ao comando `match`; devolve (modo pedido, campos)."""
        sim = Sim()
        sim.mem.update(self.image(self.r1))
        f, opp = ALPHA_F, ALPHA_F + ALPHA_STEP
        sim.poke(f + 0x68, 4, opp)
        for off, v in fields.items():
            sim.poke(f + int(off[1:], 16), 2 if off in ("x1500", "x1502", "x1504", "x70") else 1, v)
        out = {}

        def matcher(s):
            if s.r[6] == self.r1.where[match]:
                s.poke(s.r[7], 1, 2)
                out["entrada"] = s.rd(f + 0x1500, 2)
                return 1
            return 0

        sim.stubs[R.EXE["F_MATCH"]] = matcher
        sim.stubs[R.EXE["F_MASH"]] = lambda s: 0
        sim.stubs[R.EXE["F_PERM"]] = lambda s: out.update(limite=s.r[5]) or 1
        sim.stubs[R.EXE["F_SETMODE"]] = lambda s: out.update(modo=s.r[5]) or 0
        sim.call(self.r1.labels["decide"], (f,))
        out.update(estado=sim.rb(f + 0x1517), forca=sim.rb(f + 0x1518), barra=sim.rb(f + 0x1515), depois=sim.rd(f + 0x1500, 2))
        out.update({off: sim.rd(f + off, 2) for off in (0x1354, 0x1358, 0x1364, 0x1478)})
        return out

    def test_the_decision_follows_the_ex2_rules(self):
        for tab, state, gain in (("TAB_236P", 1, 3), ("TAB_236K", 2, 5), ("TAB_623P", 3, 6), ("TAB_421P", 4, 2)):
            got = self.decide(tab)
            self.assertEqual((got["modo"], got["estado"], got["forca"], got["barra"], got["limite"]), (0x13, state, 2, gain, 6))
            self.assertNotIn("modo", self.decide(tab, x1513=3), "no ar")
        self.assertNotIn("modo", self.decide("TAB_236236P", x1515=49))
        self.assertEqual(self.decide("TAB_236236P", x1515=50)["estado"], 5)
        self.assertEqual(self.decide("TAB_236236K", x1515=50)["estado"], 6)
        self.assertEqual(self.decide("TAB_214214P", x1515=50, x1513=3)["estado"], 7)
        self.assertNotIn("modo", self.decide("TAB_214214P", x1515=150))                    # falta os tres socos
        three = self.decide("TAB_214214P", x1515=150, x1500=0x980)
        self.assertEqual((three["modo"], three["estado"]), (0x13, 8))
        self.assertNotIn("modo", self.decide("TAB_214214P", x1515=149, x1500=0x980))
        back = self.decide("TAB_214214P", x1515=50, x1513=3, x1500=0x2000, x70=4)           # do outro lado: espelhada
        self.assertEqual((back["entrada"], back["depois"]), (0x8000, 0x2000))

    def test_the_header_is_up_to_date(self):
        self.assertEqual(R.check(self.files), [])
        self.assertEqual(R.HEADER_PATH.read_text(encoding="utf-8"), R.emit_header(self.files))


if __name__ == "__main__":
    unittest.main()
