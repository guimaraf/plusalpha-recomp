"""Magia 41236+soco da Chun-Li (tools/chunli_kikoken_ball.py): diferencial no simulador contra o handler do Hadou-Ken
do Ryu (overlay PL0C_1, 0x8004B154, lido do disco). Os dois rodam com as mesmas linhas de forca (as da receita), o mesmo
dono e o mesmo mundo; comparam-se, quadro a quadro, estagios, posicoes, velocidades, flags, o quad do sprite, o efeito
criado e as chamadas de desenho. Rodam do executavel: VEL, MOVE, seno, ratan2 e as libgpu; o desenho, o rastro, as
faiscas, o alocador de efeito, a curva e a raiz sao substitutos que registram a chamada. Precisa do disco do alpha."""
import math
import struct
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE), str(HERE.parent / "model_view"), str(HERE.parent / "model_view2")]

import chunli_kikoken_ball as K  # noqa: E402
import ex2_to_alpha as C  # noqa: E402
from mips_sim import END, SimFull, s16  # noqa: E402

RYU_FORWARD, RYU_UP = 0x1700, 0x130             # do handler do Hadou-Ken (0x8004B528)
HANDS = (108, 272)                              # maos dela no lancamento, medidas no jogo (a frente, acima da origem)

EXE_LOAD, OVL_BASE, SIDE_DELTA = 0x80101000, 0x80043000, 0x49A00
RYU_HANDLER, RYU_ROWS = 0x8004B154, 0x801B2820
CODE, ALT_ROWS, OWNER, OPP, EFF = 0x80080000, 0x80070000, 0x800B0000, 0x800C0000, 0x800D0000
OBJ, SP_AT = 0x801DF158, 0x801FF000
REC = 0x40
RECORDS = 0xA0                          # secao 6 do PAC: registros de 32 bytes
STRENGTHS = (0, 1, 2)


def read_sources():
    try:
        return {"exe": C.read_disc(C.DISC_A, C.EXE_A), "ryu": C.read_disc(C.DISC_A, "OVL/PL0C_1.OVL"),
                "chun": C.read_disc(C.DISC_A, "OVL/PL0E_1.OVL"), "pac": C.read_disc(C.DISC_A, "PL/P0C.PAC")}
    except Exception:
        return None


FILES = read_sources()
BASE_MEM = {}


def base_mem():
    if not BASE_MEM:
        BASE_MEM.update(enumerate(FILES["exe"][0x800:], EXE_LOAD))
    return dict(BASE_MEM)


class World(SimFull):
    """Um lado do diferencial: `who` = "ryu" (handler do disco) ou "chun" (a rotina nova)."""

    def __init__(self, who, side=0, strength=0, base=CODE, delta=0):
        super().__init__()
        self.mem = base_mem()
        self.who, self.log, self.stores = who, [], []
        for name in ("DRAW", "TRAIL_INIT", "TRAIL_DRAW", "SPARK_INIT", "SPARK_DRAW", "NOTIFY", "HOMING"):
            self.stubs[K.SYMS[name]] = getattr(self, "_" + name.lower())
        self.stubs[K.SYMS["EFFECT"]] = self._effect
        self.stubs[K.SYMS["SQRT"]] = lambda s: math.isqrt(s.r[4] & 0xFFFFFFFF)
        self.stubs[0x80150310] = lambda s: s.r[2]           # funcao vazia que so o Ryu chama
        if who == "ryu":
            self.load(OVL_BASE, FILES["ryu"])
            self.entry = RYU_HANDLER
        else:
            self.load(OVL_BASE + delta, FILES["chun"])
            chosen = K.FORWARD, K.UP
            K.FORWARD, K.UP = RYU_FORWARD, RYU_UP       # a comparacao quadro a quadro e com o ponto de saida do Ryu
            try:
                words, self.labels = K.kikoken_ball(base, {"K_REC": REC, "KK_INIT": K.SYMS["KK_INIT"] + delta})
            finally:
                K.FORWARD, K.UP = chosen
            self.load(base, struct.pack(f"<{len(words)}I", *words))
            self.entry, self.code = self.labels["kikoken"], (base, 4 * len(words))
        self.setup(side, strength)

    # --- cenario ---
    def setup(self, side, strength):
        # as mesmas linhas de forca dos dois lados (o Ryu com as da receita, para as posicoes baterem)
        self.load(ALT_ROWS, struct.pack("<6I", *K.rows(REC)))
        # o objeto como a criacao 0x8014E3C4 o deixa
        self.load(OBJ, bytes(0x10C4))
        self.poke(OBJ, 1, 2)
        self.poke(OBJ + 2, 1, 0 if self.who == "ryu" else 4)
        self.poke(OBJ + 0x10B4, 4, OWNER)
        self.poke(OBJ + 0x10B8, 4, ALT_ROWS + 8 * strength if self.who == "ryu" else 0x801B2888 + 24)
        self.poke(OBJ + 0x10BC, 2, 7)
        self.poke(OBJ + 0x10BF, 1, 0 if self.who == "ryu" else 3)
        self.poke(OBJ + 0x68, 4, OPP)
        self.poke(OBJ + 0x70, 2, side | (0 if side == 0 else 4))
        angle = 0x400 if side == 0 else 0xC00
        self.poke(OBJ + 0x4A, 2, angle)
        self.poke(OBJ + 0x52, 2, angle)
        self.load(OWNER, bytes(0x1600))
        self.load(OPP, bytes(0x100))
        self.poke(OWNER + 2, 1, 0xC if self.who == "ryu" else 0xE)
        self.poke(OWNER + 0x1512, 1, 0x13)
        self.poke(OWNER + 0x1518, 1, strength)
        self.poke(OWNER + 0x1D6, 2, 7)
        self.poke(OWNER + 0x70, 2, side)
        for off, v in ((0x10, -150 if side == 0 else 150), (0x14, -20), (0x18, 30)):
            self.poke(OWNER + off, 4, (v << 16) & 0xFFFFFFFF)
        for n, at in enumerate((K.HAND_A, K.HAND_B)):
            m = (4096, 0, 0, 0, 4096, 0, 0, 0, 4096)
            for i, v in enumerate(m):
                self.poke(OWNER + at + 2 * i, 2, v)
            for i, v in enumerate((-101 + 7 * n, -215 - 9 * n, 33 + 4 * n)):
                self.poke(OWNER + at + 0x14 + 4 * i, 4, v & 0xFFFFFFFF)
        for off in (0x12, 0x16, 0x1A):                       # a criacao copia a posicao do dono
            self.poke(OBJ + off, 2, self.rd(OWNER + off, 2))
        # angulo 0x400 voa para -x: o adversario por padrao fica atras, sem curva
        self.opponent(2000 if side == 0 else -2000, 30)
        self.screen(0x4000)

    def opponent(self, x, z):
        self.poke(OPP + 0x12, 2, x & 0xFFFF)
        self.poke(OPP + 0x1A, 2, z & 0xFFFF)

    def screen(self, width, x=0, z=0):
        self.poke(K.SYMS["CENTER"], 2, x)
        self.poke(K.SYMS["CENTER"] + 8, 2, z)
        self.poke(K.SYMS["WIDTH"], 2, width)

    # --- substitutos ---
    def rec(self, name, *args):
        o = OBJ
        state = (self.rd(o + 0x12, 2), self.rd(o + 0x16, 2), self.rd(o + 0x1A, 2), self.rd(o + 0x10C1, 1),
                 self.rd(o + 0xB4, 2), self.rd(o + 0x70, 2) & 0x7FFF)
        if name.endswith("_INIT"):      # o comeco do Kiko-Sho ja mexeu na posicao, regravada antes do primeiro desenho
            state = ()
        self.log.append((name,) + args + state)
        return 0

    def _draw(self, s):
        return self.rec("DRAW", self.r[4] - OBJ, self.r[5] - OBJ)

    def _trail_init(self, s):
        self.rec("TRAIL_INIT", self.r[4] - OBJ, self.r[5] - OBJ)
        self.poke(OBJ + 0x70, 2, self.rd(OBJ + 0x70, 2) | 0x8000)     # o sorteio "dourado"
        for i in range(48):
            self.poke(OBJ + 0x124 + 0x28 * i + 4, 3, 0x303078)
        return 0

    def _trail_draw(self, s):
        self.rec("TRAIL_DRAW", self.r[4] - OBJ, self.r[5] - OBJ)
        buf = self.rd(K.SYMS["BUFFER"], 4)
        for i in range(24):
            self.poke(OBJ + 0x124 + 0x3C0 * buf + 0x28 * i + 0xE, 2, 0x1234)
        return 0

    def _spark_init(self, s):
        return self.rec("SPARK_INIT", self.r[4] - OBJ)

    def _spark_draw(self, s):
        return self.rec("SPARK_DRAW", self.r[4] - OBJ, self.r[5] - OBJ, self.r[6])

    def _notify(self, s):
        return self.rec("NOTIFY", self.r[4] - OBJ)

    def _homing(self, s):
        self.rec("HOMING", self.r[4] - OBJ, self.r[5])
        self.poke(OBJ + 0x4A, 2, self.rd(OBJ + 0x4A, 2) + 0x10)
        self.poke(OBJ + 0x52, 2, self.rd(OBJ + 0x4A, 2))
        return 0

    def _effect(self, s):
        self.rec("EFFECT")
        self.load(EFF, bytes(0x50))
        return EFF

    # --- quadro ---
    def st(self, a, n, v):
        self.stores.append((a & 0xFFFFFFFF, n))
        super().st(a, n, v)

    def frame(self, number):
        self.steps = 0
        self.poke(K.SYMS["FRAME"], 1, number & 0xFF)
        self.poke(K.SYMS["BUFFER"], 4, number & 1)
        self.call(self.entry, args=(OBJ,), sp=SP_AT)

    def snapshot(self):
        o = OBJ
        fields = [(off, n) for off, n in ((0, 1), (4, 1), (5, 1), (7, 1), (8, 2), (0x10, 4), (0x14, 4), (0x18, 4),
                  (0x28, 4), (0x2C, 4), (0x30, 4), (0x34, 4), (0x38, 4), (0x3C, 4), (0x40, 4), (0x44, 4), (0x4A, 2),
                  (0x52, 2), (0x72, 1), (0xAE, 2), (0x10C0, 1), (0x10C1, 1), (0x118, 2))]
        out = {off: self.rd(o + off, n) for off, n in fields}
        out["70"] = self.rd(o + 0x70, 2) & 0x7FFF
        out["sprite"] = bytes(self.rb(o + i) for i in range(0xB8, 0x110)).hex()
        out["scale"] = self.rd(o + 0xB4, 2)
        out["owner"] = (self.rd(OWNER + 0x70, 2), self.rd(OWNER + 0x1521, 1))
        out["effect"] = bytes(self.rb(EFF + i) for i in range(0x50)).hex()
        return out


@unittest.skipUnless(FILES, "precisa do disco do alpha")
class Kikoken(unittest.TestCase):
    def run_pair(self, side, strength, frames, event=None, **kw):
        """Roda os dois quadro a quadro; `event(world, n)` prepara o quadro n nos dois. Devolve (chun, estagios)."""
        ryu, chun = World("ryu", side, strength, **kw), World("chun", side, strength, **kw)
        stages = []
        for n in range(frames):
            for w in (ryu, chun):
                if event:
                    event(w, n)
                w.log.clear()
                w.frame(n)
            a, b = ryu.snapshot(), chun.snapshot()
            self.assertEqual(a, b, f"lado {side} forca {strength} quadro {n}")
            self.assertEqual(ryu.log, chun.log, f"chamadas: lado {side} forca {strength} quadro {n}")
            stages.append(chun.rd(OBJ + 4, 1))
            if not chun.rd(OBJ, 1):
                break
        return chun, stages

    @staticmethod
    def release_at(frame, also=None):
        def event(w, n):
            if n == frame:
                w.poke(OWNER + 0x13A0, 4, 1)
            if also:
                also(w, n)
        return event

    def test_free_flight_and_life(self):
        for side in (0, 1):
            for strength in STRENGTHS:
                chun, stages = self.run_pair(side, strength, max(K.LIVES) + 30, self.release_at(5))
                self.assertFalse(chun.rd(OBJ, 1), "o objeto nao foi liberado")
                self.assertEqual(stages.count(1), 5 + K.LIVES[strength])
                self.assertEqual(stages[-10:], [5] * 8 + [6, 6])
                self.assertEqual(chun.rd(OBJ + 0x72, 1), REC + strength)

    def test_off_screen(self):
        for side in (0, 1):
            def narrow(w, n):
                w.screen(0x800)
            chun, stages = self.run_pair(side, 1, 200, self.release_at(3, narrow))
            self.assertFalse(chun.rd(OBJ, 1))
            self.assertLess(stages.count(1), 3 + K.LIVES[1])

    def test_hit_clash_burst(self):
        for side in (0, 1):
            for value, kind, flag in ((2, 0xA, 0), (3, 0xA, 0), (4, 0xE, 8)):
                def hit(w, n):
                    if n == 12:
                        w.poke(OBJ + 4, 1, value)
                chun, stages = self.run_pair(side, 2, 30, self.release_at(4, hit))
                self.assertEqual(stages[12:14], [6, 6])
                self.assertEqual((chun.rd(EFF, 1), chun.rd(EFF + 2, 1), chun.rd(EFF + 3, 1)), (1, kind, side))
                self.assertEqual(chun.rd(EFF + 0x3A, 2), chun.rd(OBJ + 0x12, 2))
                self.assertEqual(chun.rd(OBJ + 0x10C1, 1) & 9, flag)
                if value == 2:
                    self.assertEqual(chun.rd(OWNER + 0x1521, 1) & 0x80, 0x80)

    def test_owner_interrupted_while_held(self):
        def hurt(w, n):
            if n == 3:
                w.poke(OWNER + 0x1512, 1, 0x1C)
        chun, stages = self.run_pair(0, 0, 20, hurt)
        self.assertEqual(stages[3:5], [6, 6])
        self.assertFalse(chun.rd(OBJ, 1))

    def test_pause_and_flash(self):
        for name, value in (("PAUSE", 1), ("FLASH", 0x20)):
            seen = []

            def freeze(w, n):
                w.poke(K.SYMS[name], 1, value if 8 <= n < 14 else 0)
                if w.who == "chun" and 8 <= n <= 14:
                    seen.append((w.rd(OBJ + 0x10, 4), w.rd(OBJ + 8, 2), w.rd(OBJ + 0x118, 2)))
            self.run_pair(1, 1, 20, self.release_at(3, freeze))
            self.assertEqual(len(set(seen)), 1, name)

    def test_homing(self):
        for side in (0, 1):
            calls = []

            def ahead(w, n):
                w.opponent(-2000 if side == 0 else 2000, 30)
                calls.extend(c for c in w.log if c[0] == "HOMING" and w.who == "chun")
            self.run_pair(side, 0, 40, self.release_at(3, ahead))
            self.assertTrue(calls)
            behind = World("chun", side)
            for n in range(12):
                behind.poke(OWNER + 0x13A0, 4, int(n >= 3))
                behind.frame(n)
            self.assertNotIn("HOMING", [c[0] for c in behind.log])

    def test_blue_and_no_golden(self):
        chun, _ = self.run_pair(0, 0, 9, self.release_at(3))
        buf = 8 & 1
        for i in range(24):
            self.assertEqual(chun.rd(OBJ + 0x124 + 0x3C0 * buf + 0x28 * i + 0xE, 2), K.TRAIL_CLUT)
        for i in range(48):
            at = OBJ + 0x124 + 0x28 * i
            self.assertEqual(chun.rd(at + 4, 1), chun.rd(at + 5, 1))
        self.assertFalse(chun.rd(OBJ + 0x70, 2) & 0x8000)
        self.assertEqual((chun.rd(OBJ + 0xD6, 2), chun.rd(OBJ + 0xCE, 2), chun.rd(OBJ + 0xBC, 2)),
                         (0x2D, K.SPRITE_CLUT or 0x7C11, 0))
        chun, _ = self.run_pair(1, 0, 2)
        self.assertEqual((chun.rd(OBJ + 0xCE, 2), chun.rd(OBJ + 0xBC, 2)), (K.SPRITE_CLUT or 0x7C12, 0x80))

    def test_animation_frames(self):
        chun = World("chun")
        seen = []
        for n in range(2 * K.FRAMES * K.ANIM_PERIOD):
            chun.frame(n)
            seen.append(chun.rd(OBJ + 0xB6, 2))
        self.assertEqual(set(seen), set(range(K.FRAMES)))

    def test_second_side_address(self):
        chun, _ = self.run_pair(1, 2, max(K.LIVES) + 30, self.release_at(5), base=CODE + SIDE_DELTA, delta=SIDE_DELTA)
        self.assertFalse(chun.rd(OBJ, 1))

    def test_stores_and_registers(self):
        chun = World("chun")
        keep = list(range(16, 24)) + [30]
        for n in range(8):
            if n == 4:
                chun.poke(OWNER + 0x13A0, 4, 1)
            for i in keep:
                chun.r[i] = 0x1000 + i
            chun.stores.clear()
            chun.frame(n)
            self.assertEqual([chun.r[i] for i in keep], [0x1000 + i for i in keep])
            self.assertEqual((chun.r[29], chun.r[31]), (SP_AT, END))
            for a, size in chun.stores:
                self.assertTrue(OBJ <= a and a + size <= OBJ + 0x10C4 or SP_AT - 0x100 <= a < SP_AT + 0x10,
                                f"loja fora: 0x{a:08X}")

    def test_strength_rows_against_ryu(self):
        exe, pac = FILES["exe"], FILES["pac"]
        sec6 = struct.unpack_from("<I", pac, 24)[0]
        records = []
        for s in STRENGTHS:
            speed, life, rec, radius = struct.unpack_from("<IHBB", exe, RYU_ROWS + 8 * s - EXE_LOAD + 0x800)
            self.assertEqual((speed, life, rec, radius), (K.RYU_SPEEDS[s], K.RYU_LIFE, K.RYU_RECORDS[s], K.RADIUS))
            self.assertEqual(K.SPEEDS[s], 16 * (11, 13, 15)[s])
            self.assertAlmostEqual(K.SPEEDS[s] * K.LIVES[s], speed * life, delta=speed)
            records.append(pac[sec6 + RECORDS + 32 * rec:sec6 + RECORDS + 32 * rec + 32])
        self.assertEqual(len(set(records)), 1)

    def test_size(self):
        reach = K.RADIUS + K.SCALE_ADD                  # meia largura da bola: ela nasce encostada nas maos
        self.assertLess(abs(K.FORWARD / 16 - HANDS[0]), reach)
        self.assertGreater(K.FORWARD / 16, HANDS[0])
        self.assertLess(abs(K.UP - HANDS[1]), 24)
        self.assertLessEqual(4 * len(K.kikoken_ball(CODE, {"K_REC": REC})[0]), 1500)

    def test_hazards(self):
        """R3000A: registrador de carga/mfc2 nao e lido pela instrucao seguinte; mflo/mfhi nao sao seguidos de mult/div em
        menos de duas instrucoes; o comando do GTE vem 2 instrucoes depois de mtc2/ctc2; nao ha desvio em atraso."""
        words, labels = K.kikoken_ball(CODE, {"K_REC": REC})
        n = (labels["rows"] - CODE) // 4
        words = words[:n]

        def reads(w):
            op, rs, rt, fn = w >> 26, (w >> 21) & 31, (w >> 16) & 31, w & 63
            if op == 0:
                if fn in (0, 2, 3):
                    return {rt}
                if fn in (8, 9):
                    return {rs}
                return set() if fn in (0x10, 0x12) else {rs, rt}
            if op in (2, 3, 15):
                return set()
            if op in (4, 5) or op in (0x28, 0x29, 0x2B):
                return {rs, rt}
            if op == 0x12:
                return {rt} if not w & (1 << 25) and rs in (4, 6) else set()
            return {rs}

        def branch(w):
            return w >> 26 in (1, 2, 3, 4, 5, 6, 7) or (w >> 26 == 0 and w & 63 in (8, 9))

        def successors(i):
            out = [i + 1]
            if i and branch(words[i - 1]):
                p = words[i - 1]
                op = p >> 26
                if op in (2, 3):
                    target = (((p & 0x3FFFFFF) << 2 | 0x80000000) - CODE) >> 2
                    out = [target]
                elif op == 0:
                    out = []
                else:
                    out = [i + 1, i + s16(p)]
            return [j for j in out if 0 <= j < n]

        for i, w in enumerate(words):
            op = w >> 26
            if branch(w):
                self.assertFalse(branch(words[i + 1]), f"desvio no atraso em +0x{4 * i:X}")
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
                    self.assertFalse(p >> 26 == 0x12 and (p >> 21) & 31 in (4, 6), f"GTE em +0x{4 * i:X}")


if __name__ == "__main__":
    unittest.main()
