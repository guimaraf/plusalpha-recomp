"""Bola do Kiko-Sho-Goku (tools/chunli_goku_ball.py): diferencial no simulador entre o codigo do EX2 (overlay da Chun-Li,
rodando do disco) e a traducao para o alpha. Compara as primitivas e fases do init, a animacao do tick, a sequencia de
comandos do GTE com as entradas de cada um, os XY/cores gravados e as chamadas de AddPrim do desenho. O GTE e o daqui
(deterministico, o mesmo nos dois lados; nao pretende ser exato como o hardware). Precisa dos dois discos."""
import random
import struct
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE), str(HERE.parent / "model_view"), str(HERE.parent / "model_view2")]

import chunli_goku_ball as G  # noqa: E402
import ex2_to_alpha as C  # noqa: E402
from mips_sim import END, SimFull, s16, s32  # noqa: E402

OVL_E, EXE_LOAD_E, EXE_LOAD_A = 0x8002C000, 0x80130000, 0x80101000
CODE_A = 0x80080000                     # onde o codigo traduzido roda no teste
AREA_AT, OT_AT, SP_AT = 0x80090000, 0x800A0000, 0x801FF000
OBJ_E, OBJ_A = AREA_AT - 0xD8, AREA_AT - G.AREA     # a area de desenho no mesmo endereco: os tags saem iguais
AREA_SIZE = 0xE0C
SIDES = {
    "e": {"obj": OBJ_E, "billboard": 0x801E5F74, "camera": 0x801E5F24, "buffer": 0x801EB0EC, "ot_ptr": 0x801EB0D0,
          "seed": 0x801F59F0, "addprim": 0x8013576C, "rsin": 0x801DE2D4, "rcossin": 0x801DEE34, "radius": 0xC2},
    "a": {"obj": OBJ_A, "billboard": 0x801D1A04, "camera": 0x801D19B4, "buffer": 0x801D7974, "ot_ptr": 0x801D78F8,
          "seed": 0x801C05D8, "addprim": G.SYMS["ADDPRIM"], "rsin": 0x801B87A8, "rcossin": 0x801B9604,
          "radius": G.AREA_RADIUS},
}
IDMATRIX_E = 0x801F73C8


def read_sources():
    try:
        return {"exe_e": C.read_disc(C.DISC_E, C.EXE_E), "exe_a": C.read_disc(C.DISC_A, C.EXE_A),
                "ovl_e": C.read_disc(C.DISC_E, "OVL/PL0E_1.OVL")}
    except Exception:
        return None


FILES = read_sources()


def sat(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


class GteSim(SimFull):
    """SimFull com lwl/swl (o EX2 copia XY com elas), o GTE usado aqui (MVMVA, RTPS, RTPT) e o registro de chamadas."""

    def __init__(self):
        super().__init__()
        self.mem = {}
        self.gte = []                   # (comando, entradas)
        self.prims = []                 # (entrada da OT, primitiva)
        self.addprim = None
        self.stores = []

    def st(self, a, n, v):
        self.stores.append((a & 0xFFFFFFFF, n))
        super().st(a, n, v)

    def alu(self, pc):
        w = self.fetch(pc)
        op, rs, rt = w >> 26, (w >> 21) & 31, (w >> 16) & 31
        if op in (0x22, 0x26, 0x2A, 0x2E):          # lwl/lwr/swl/swr
            a = (self.r[rs] + s16(w)) & 0xFFFFFFFF
            base, k = a & ~3, a & 3
            word = self.rd(base, 4)
            r = self.r[rt]
            if op == 0x22:
                self.r[rt] = ((word << (8 * (3 - k))) | (r & ((1 << (8 * (3 - k))) - 1))) & 0xFFFFFFFF
            elif op == 0x26:
                keep = (0xFFFFFFFF << (8 * (4 - k))) & 0xFFFFFFFF if k else 0
                self.r[rt] = (word >> (8 * k)) | (r & keep)
            elif op == 0x2A:
                for i in range(k + 1):
                    self.st(base + i, 1, (r >> (8 * (3 - k + i))) & 0xFF)
            else:
                for i in range(4 - k):
                    self.st(a + i, 1, (r >> (8 * i)) & 0xFF)
            return
        if op == 0x3A and rt == 19:                  # SZ3 e sem sinal
            self.st((self.r[rs] + s16(w)) & 0xFFFFFFFF, 4, self.dr[19])
            return
        super().alu(pc)

    def step(self, pc):
        if pc == self.addprim:
            self.prims.append((self.r[4], self.r[5]))
        return super().step(pc)

    # GTE
    def matrix(self):
        c = self.cr
        return (s16(c[0]), s16(c[0] >> 16), s16(c[1]), s16(c[1] >> 16), s16(c[2]), s16(c[2] >> 16), s16(c[3]),
                s16(c[3] >> 16), s16(c[4]))

    def vector(self, n):
        return (s16(self.dr[2 * n]), s16(self.dr[2 * n] >> 16), s16(self.dr[2 * n + 1]))

    def transform(self, vec, tr):
        m = self.matrix()
        mac = [((s32(tr[i]) << 12) + sum(m[3 * i + k] * vec[k] for k in range(3))) >> 12 for i in range(3)]
        for i in range(3):
            self.dr[25 + i] = mac[i] & 0xFFFFFFFF
            self.dr[9 + i] = sat(mac[i], -0x8000, 0x7FFF) & 0xFFFFFFFF
        return mac

    def rtps(self, n):
        mac = self.transform(self.vector(n), self.cr[5:8])
        z = sat(mac[2], 0, 0xFFFF)
        h = self.cr[26] & 0xFFFF
        q = min((h << 16) // z if z else 0x1FFFF, 0x1FFFF)
        x = sat((s32(self.cr[24]) + s32(self.dr[9]) * q) >> 16, -1024, 1023)
        y = sat((s32(self.cr[25]) + s32(self.dr[10]) * q) >> 16, -1024, 1023)
        self.dr[12], self.dr[13] = self.dr[13], self.dr[14]
        self.dr[14] = (x & 0xFFFF) | ((y & 0xFFFF) << 16)
        self.dr[19] = z

    def cop2(self, w):
        if not w & (1 << 25):
            rs, rt, rd = (w >> 21) & 31, (w >> 16) & 31, (w >> 11) & 31
            if rs == 0 and rd in (1, 3, 5, 8, 9, 10, 11):
                if rt:
                    self.r[rt] = s16(self.dr[rd]) & 0xFFFFFFFF
                return
            return super().cop2(w)
        cmd = w & 0x1FFFFFF
        tr = tuple(self.cr[5:8])
        if cmd == 0x0180001:
            self.gte.append(("rtps", self.matrix(), tr, self.vector(0)))
            self.rtps(0)
        elif cmd == 0x0280030:
            self.gte.append(("rtpt", self.matrix(), tr, self.vector(0), self.vector(1), self.vector(2)))
            for n in range(3):
                self.rtps(n)
        elif cmd & 0x3F == 0x12:
            sf, mx, v, cv = (w >> 19) & 1, (w >> 17) & 3, (w >> 15) & 3, (w >> 13) & 3
            if sf != 1 or mx != 0 or w & 0x400 or cv not in (0, 3) or v not in (0, 3):
                raise RuntimeError(f"MVMVA inesperado 0x{w:08X}")
            vec = self.vector(0) if v == 0 else tuple(s16(self.dr[9 + i]) for i in range(3))
            t = tr if cv == 0 else (0, 0, 0)
            self.gte.append(("mvmva", v, self.matrix(), t, vec))
            self.transform(vec, t)
        else:
            raise RuntimeError(f"comando do GTE 0x{w:08X}")

    def run(self, entry, stop=END, args=()):
        self.r[29], self.r[31] = SP_AT, END
        for i, a in enumerate(args):
            self.r[4 + i] = a
        pc, self.steps = entry, 0
        while pc != stop and pc != END:
            pc = self.step(pc)


def rot(yaw, pitch):
    import math
    cy, sy, cx, sx = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
    m = [[cy, 0, sy], [sx * sy, cx, -sx * cy], [-cx * sy, sx, cx * cy]]
    return [int(round(4096 * v)) for row in m for v in row]


def put_matrix(sim, at, m, t):
    for i, v in enumerate(m):
        sim.poke(at + 2 * i, 2, v & 0xFFFF)
    sim.poke(at + 0x12, 2, 0)
    for i, v in enumerate(t):
        sim.poke(at + 0x14 + 4 * i, 4, v & 0xFFFFFFFF)


def build(side, seed, native_tables=False):
    s = SIDES[side]
    sim = GteSim()
    exe = FILES["exe_" + ("e" if side == "e" else "a")]
    sim.load(EXE_LOAD_E if side == "e" else EXE_LOAD_A, exe[0x800:])
    if side == "e":
        sim.load(OVL_E, FILES["ovl_e"])
    else:
        words, labels = G.goku_ball(CODE_A, G.EX2_TEX)
        sim.load(CODE_A, struct.pack(f"<{len(words)}I", *words))
        sim.labels = labels
        if not native_tables:               # as tabelas de seno do EX2, para comparar bit a bit
            e = FILES["exe_e"]
            for name, size in (("rsin", 0x1002), ("rcossin", 0x4000)):
                at = SIDES["e"][name] - EXE_LOAD_E + 0x800
                sim.load(s[name], e[at:at + size])
    sim.addprim = s["addprim"]
    sim.poke(s["seed"], 4, seed)
    sim.poke(s["ot_ptr"], 4, OT_AT)
    sim.load(OT_AT, bytes(0x2000))
    if side == "e":
        put_matrix(sim, IDMATRIX_E, [4096, 0, 0, 0, 4096, 0, 0, 0, 4096], (0, 0, 0))
    obj = s["obj"]
    sim.load(AREA_AT, bytes(AREA_SIZE + 0x40))
    for reg, v in ((24, 320 << 16), (25, 240 << 16), (26, 0x200)):
        sim.cr[reg] = v
    if side == "e":
        sim.poke(obj + 0xBF, 1, 1)
    return sim


def set_world(sim, side, w):
    s = SIDES[side]
    obj = s["obj"]
    for off, v in zip((0x12, 0x16, 0x1A), w["pos"]):
        sim.poke(obj + off, 2, v & 0xFFFF)
    sim.poke(obj + s["radius"], 2, w["radius"])
    sim.poke(s["buffer"], 4, w["buffer"])
    put_matrix(sim, s["billboard"], w["billboard"], (0, 0, 0))
    put_matrix(sim, s["camera"], w["camera"], w["camera_t"])


def init(sim, side):
    s = SIDES[side]
    if side == "e":
        sim.poke(s["obj"] + s["radius"], 2, G.RADIUS)
        sim.r[20], sim.r[22] = s["obj"], s["obj"] + 0xD8
        sim.run(0x80032CF0, stop=0x80033034)
    else:
        sim.run(sim.labels["ball_init"], args=(s["obj"],))


def tick(sim, side):
    s = SIDES[side]
    if side == "e":
        sim.r[16], sim.r[19] = s["obj"] + 0xD8, s["obj"]
        sim.run(0x800329D4, stop=0x80032B60)
    else:
        sim.run(sim.labels["ball_tick"], args=(s["obj"],))


def draw(sim, side):
    sim.run(0x800332D0 if side == "e" else sim.labels["ball_draw"], args=(SIDES[side]["obj"],))


def area(sim):
    return bytes(sim.rb(AREA_AT + i) for i in range(AREA_SIZE))


def world(rng, radius=0x200, z=None):
    return {"pos": (rng.randint(-300, 300), rng.randint(-250, 0), rng.randint(-100, 100)), "radius": radius,
            "buffer": rng.randint(0, 1), "billboard": rot(rng.uniform(-3, 3), 0), "camera": rot(rng.uniform(-.4, .4), .15),
            "camera_t": (rng.randint(-100, 100), rng.randint(0, 200), z if z is not None else rng.randint(700, 2400))}


def view_z(prim_log):
    """SZ3 do primeiro RTPS (o centro), a partir das entradas registradas."""
    _, m, tr, v = next(c for c in prim_log if c[0] == "rtps")
    return sat(((s32(tr[2]) << 12) + m[6] * v[0] + m[7] * v[1] + m[8] * v[2]) >> 12, 0, 0xFFFF)


@unittest.skipUnless(FILES, "precisa dos dois discos")
class GokuBall(unittest.TestCase):
    def pair(self, seed):
        sims = {k: build(k, seed) for k in ("e", "a")}
        for k, sim in sims.items():
            init(sim, k)
        return sims

    def seed(self, sim, side):
        return sim.rd(SIDES[side]["seed"], 4)

    def test_size(self):
        self.assertLessEqual(4 * len(G.goku_ball(CODE_A)[0]), 4200)

    def test_init(self):
        for seed in (1, 0x12345678, 0xDEADBEEF):
            sims = self.pair(seed)
            self.assertEqual(area(sims["e"]).hex(), area(sims["a"]).hex())
            self.assertEqual(self.seed(sims["e"], "e"), self.seed(sims["a"], "a"))
            self.assertEqual(sims["a"].rd(OBJ_A + G.AREA_RADIUS, 2), G.RADIUS)

    def test_init_alpha_textures(self):
        sim = build("a", 7)
        words, labels = G.goku_ball(CODE_A)
        sim.load(CODE_A, struct.pack(f"<{len(words)}I", *words))
        sim.run(labels["ball_init"], args=(OBJ_A,))
        for buf in (0, 1):
            gt3, ft4 = AREA_AT + 0x28 + 0x280 * buf + 0x28 * 15, AREA_AT + 0x8AC + 0x280 * buf + 0x28 * 15
            self.assertEqual((sim.rd(gt3 + 0x1A, 2), sim.rd(gt3 + 0xE, 2), sim.rd(gt3 + 7, 1)), (0x2B, 0x7F10, 0x36))
            for off in (0xC, 0x18, 0x24):
                self.assertEqual((sim.rb(gt3 + off), sim.rb(gt3 + off + 1)), (0xEF, 0xCF))
            self.assertEqual((sim.rd(ft4 + 0x16, 2), sim.rd(ft4 + 0xE, 2), sim.rd(ft4 + 7, 1)), (0x2B, 0x7C50, 0x2E))
            self.assertEqual([(sim.rb(ft4 + o), sim.rb(ft4 + o + 1)) for o in (0xC, 0x14, 0x1C, 0x24)],
                             [(228, 196), (251, 196), (228, 219), (251, 219)])

    def test_tick_and_draw(self):
        """Varios quadros seguidos: fases, faiscas, comandos do GTE, primitivas, semente e ordem de desenho."""
        drawn = 0
        for n, seed in enumerate((3, 0x0BADF00D, 0x7FFFFFFF, 99991)):
            rng = random.Random(seed)
            sims = self.pair(seed)
            for frame in range(24):
                w = world(rng, radius=0x200 - 0x14 * frame)
                for k, sim in sims.items():
                    set_world(sim, k, w)
                    sim.gte.clear()
                    sim.prims.clear()
                    tick(sim, k)
                self.assertEqual(area(sims["e"]).hex(), area(sims["a"]).hex(), f"tick {n}/{frame}")
                for k, sim in sims.items():
                    sim.load(OT_AT, bytes(0x2000))
                    sim.stores.clear()
                    draw(sim, k)
                e, a = sims["e"], sims["a"]
                self.assertEqual(self.seed(e, "e"), self.seed(a, "a"), f"rand {n}/{frame}")
                sz = view_z(a.gte)
                in_e, in_a = 0x4F <= sz >> 2 < 0x59E, 0x31 <= sz >> 3 < 0x400
                self.assertEqual(bool(e.prims), in_e)
                self.assertEqual(bool(a.prims), in_a)
                if not (in_e and in_a):
                    continue
                drawn += 1
                self.assertEqual(e.gte, a.gte, f"GTE {n}/{frame}")
                self.assertEqual(area(e).hex(), area(a).hex(), f"desenho {n}/{frame}")
                self.assertEqual([p for _, p in e.prims], [p for _, p in a.prims])
                self.assertEqual(len(a.prims), 48)
                oe, oa = OT_AT + 0x80 + 4 * ((sz >> 2) - 0x1E), OT_AT + 0x80 + 4 * (sz >> 3)
                self.assertEqual([o for o, _ in e.prims], [oe] * 32 + [oe - 4] * 16)
                self.assertEqual([o for o, _ in a.prims], [oa] * 32 + [oa - 4] * 16)
                self.check_stores(a)
        self.assertGreater(drawn, 60)

    def check_stores(self, sim):
        for a, n in sim.stores:
            ok = (0x1F800000 <= a and a + n <= 0x1F800108) or (SP_AT - 0x200 <= a < SP_AT + 0x10) or \
                 (AREA_AT <= a < OBJ_A + G.AREA_RADIUS + 2) or (OT_AT <= a < OT_AT + 0x2000) or a == SIDES["a"]["seed"]
            self.assertTrue(ok, f"loja fora: 0x{a:08X}")

    def test_cull(self):
        for z, visible in ((100, False), (20000, False), (1000, True)):
            rng = random.Random(z)
            sim = build("a", 5)
            init(sim, "a")
            w = world(rng, z=z)
            w["camera"], w["pos"] = [4096, 0, 0, 0, 4096, 0, 0, 0, 4096], (0, 0, 0)
            set_world(sim, "a", w)
            draw(sim, "a")
            self.assertEqual(bool(sim.prims), visible, z)

    def test_spawn_and_small_radius(self):
        """Faisca que renasce (raio < 0x1F) com raio grande, zero e 1 (no EX2 o raio 1 dividiria por zero)."""
        for radius in (0x200, 3, 0, 1):
            sims = self.pair(11)
            for k, sim in sims.items():
                for i in range(16):
                    sim.poke(AREA_AT + 0xDCC + 2 * i, 2, i * 4 - 8 & 0xFFFF)
                sim.poke(SIDES[k]["obj"] + SIDES[k]["radius"], 2, radius)
            tick(sims["a"], "a")
            if radius != 1:
                tick(sims["e"], "e")
                self.assertEqual(area(sims["e"]).hex(), area(sims["a"]).hex(), radius)
                self.assertEqual(self.seed(sims["e"], "e"), self.seed(sims["a"], "a"))

    def test_native_tables_close(self):
        """Com a tabela de seno do proprio alpha, os XY das primitivas ficam a no maximo 1 ponto dos do EX2."""
        rng = random.Random(4)
        w = world(rng, z=900)
        e, a = build("e", 21), build("a", 21, native_tables=True)
        for k, sim in (("e", e), ("a", a)):
            init(sim, k)
            set_world(sim, k, w)
            tick(sim, k)
            draw(sim, k)
        offs = [0x8AC + 0x280 * w["buffer"] + 0x28 * i + o for i in range(16) for o in (8, 0x10, 0x18, 0x20)]
        offs += [0x28 + 0x280 * w["buffer"] + 0x28 * i + o for i in range(16) for o in (8, 0x14, 0x20)]
        offs += [0x528 + 0x1C0 * w["buffer"] + 0x1C * i + o for i in range(16) for o in (8, 0x10, 0x18)]
        for off in offs + [off + 2 for off in offs]:
            self.assertLessEqual(abs(s16(e.rd(AREA_AT + off, 2)) - s16(a.rd(AREA_AT + off, 2))), 1)

    def test_registers_preserved(self):
        for name in ("ball_init", "ball_tick", "ball_draw"):
            sim = build("a", 2)
            init(sim, "a")
            set_world(sim, "a", world(random.Random(1), z=1000))
            keep = list(range(16, 24)) + [30]
            for i in keep:
                sim.r[i] = 0x1000 + i
            sim.run(sim.labels[name], args=(OBJ_A,))
            self.assertEqual([sim.r[i] for i in keep], [0x1000 + i for i in keep], name)
            self.assertEqual((sim.r[29], sim.r[31]), (SP_AT, END), name)

    def test_hazards(self):
        """R3000A: o registrador de uma carga (ou mfc2) nao e lido pela instrucao seguinte; mflo/mfhi nao sao seguidos de
        mult/div em menos de duas instrucoes; um comando do GTE vem 2 instrucoes depois de mtc2/lwc2/ctc2."""
        words, labels = G.goku_ball(CODE_A)
        n = len(words)

        def reads(w):
            op, rs, rt, fn = w >> 26, (w >> 21) & 31, (w >> 16) & 31, w & 63
            if op == 0:
                if fn in (0, 2, 3):
                    return {rt}
                if fn in (8, 0x11, 0x13):
                    return {rs}
                if fn in (0x10, 0x12):
                    return set()
                return {rs, rt}
            if op in (2, 3, 15):
                return set()
            if op in (4, 5) or op in (0x28, 0x29, 0x2B):
                return {rs, rt}
            if op == 0x12:
                return {rt} if not w & (1 << 25) and rs in (4, 6) else set()
            return {rs}

        def successors(i):
            """Indices que podem executar logo depois de words[i] (considerando i no atraso de um desvio)."""
            out = [i + 1]
            if i:
                p = words[i - 1]
                op = p >> 26
                if op in (1, 4, 5, 6, 7):
                    out.append(i + s16(p))
                elif op in (2, 3):
                    out = [((p & 0x3FFFFFF) << 2 | 0x80000000) - CODE_A >> 2]
                elif op == 0 and p & 63 == 8:
                    out = []
            return [j for j in out if 0 <= j < n]

        for i, w in enumerate(words):
            op = w >> 26
            if op in (0x20, 0x21, 0x23, 0x24, 0x25) or (op == 0x12 and not w & (1 << 25) and (w >> 21) & 31 == 0):
                rt = (w >> 16) & 31
                for j in successors(i):
                    self.assertNotIn(rt, reads(words[j]) - {0}, f"carga em +0x{4 * i:X}")
            if op == 0 and w & 63 in (0x10, 0x12):
                for j in successors(i):
                    for k in [j] + successors(j):
                        self.assertFalse(words[k] >> 26 == 0 and words[k] & 63 in (0x18, 0x19, 0x1A, 0x1B),
                                         f"mflo/mfhi em +0x{4 * i:X}")
            if op == 0x12 and w & (1 << 25):
                for j in (i - 1, i - 2):
                    p = words[j]
                    self.assertFalse(p >> 26 == 0x32 or (p >> 26 == 0x12 and (p >> 21) & 31 in (4, 6)),
                                     f"comando do GTE em +0x{4 * i:X}")


if __name__ == "__main__":
    unittest.main()
