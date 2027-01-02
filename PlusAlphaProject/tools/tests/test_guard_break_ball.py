"""A bola e as particulas do Guard Break dos lutadores que usam ex2_moves_recipe.py (Kairi X2, Blanka e Hayate)."""
import importlib
import struct
import sys
import unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
import ex2_moves_recipe as M  # noqa: E402
from mips_sim import SimFull  # noqa: E402

FIGHTER, STEP, OBJ = 0x801D4EA0, 0x1528, 0x80300000
EX2_BONES = 0x801D43F4                      # executavel do EX2: 8 bytes por lutador, o osso no ultimo campo


class Sim(SimFull):
    def step(self, pc):                     # F_PART e chamada pela cauda (`j`): as rotinas simuladas valem tambem ai
        if pc in self.stubs:
            self.r[2] = self.stubs[pc](self) & 0xFFFFFFFF
            return self.r[31]
        return super().step(pc)


class GuardBreakBall(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.exe_a, cls.exe_e = M.C.read_disc(M.C.DISC_A, M.C.EXE_A), M.C.read_disc(M.C.DISC_E, M.C.EXE_E)
        except (OSError, ValueError, KeyError) as e:
            raise unittest.SkipTest(f"sem os discos: {e}")
        cls.recipes = [importlib.import_module(f"{n}_moves_recipe") for n in ("kairi", "blanka", "hayate")]

    def routine(self, S, name, **fields):
        """Roda `name` das rotinas comuns. Devolve (simulador, chamadas a F_PART)."""
        at = 0x80040000
        syms = {**M.EXE, **{k: at for k in ("REC_MAP", "ANIM_MAP", "COMMAND_ROWS", "SPECIALS", "THROWS", "normals")}, **S.ASM_CONSTS, "F_ADV_LO": 1}
        words, labels = M.SP.asm(M.ASM_COMMON, at, syms)
        sim, parts = Sim(), []
        sim.load(at, struct.pack(f"<{len(words)}I", *words))
        sim.stubs[M.EXE["F_POOL2"]] = lambda s: fields.get("slot", OBJ)
        sim.stubs[M.EXE["F_PART"]] = lambda s: parts.append((s.r[4], s.r[5])) or 0
        for off, size, v in ((0x68, 4, FIGHTER + STEP), (0x1515, 1, fields.get("bar", 150))):
            sim.poke(FIGHTER + off, size, v)
        sim.poke(FIGHTER + STEP + 0x1514, 1, 200)
        sim.poke(0x801D39C4, 2, 1)
        sim.call(labels[name], (FIGHTER,))
        return sim, parts

    def test_the_bone_is_the_ex2_one(self):
        load_e, load_a = struct.unpack_from("<I", self.exe_e, 0x18)[0], struct.unpack_from("<I", self.exe_a, 0x18)[0]
        for S in self.recipes:
            bone = struct.unpack_from("<4h", self.exe_e, EX2_BONES + 8 * S.EX2_ID - load_e + 0x800)[3]
            owner = S.ASM_CONSTS["GB_OWNER"]
            self.assertEqual(S.ASM_CONSTS["GB_BONE"], bone, S.NAME)
            self.assertEqual(self.exe_a[M.GB_BALL_BONES + owner - load_a + 0x800], bone, S.NAME)

    def test_the_ball_is_the_object_of_the_alpha(self):
        for S in self.recipes:
            sim, _ = self.routine(S, "gb_ball")
            self.assertEqual((sim.rb(OBJ), sim.rb(OBJ + 2), sim.rb(OBJ + 3)), (1, 0x10, S.ASM_CONSTS["GB_OWNER"]), S.NAME)
            self.assertEqual(sim.rd(OBJ + 0xB8, 4), FIGHTER, S.NAME)
            sim, _ = self.routine(S, "gb_ball", slot=0)                     # sem vaga: nada e gravado
            self.assertFalse([a for a in sim.mem if a < 0x100], S.NAME)

    def test_paying_the_bar_starts_the_particles_on_the_bone(self):
        for S in self.recipes:
            for bar, left in ((150, 100), (50, 0), (30, 0)):
                sim, parts = self.routine(S, "gb_pay", bar=bar)
                self.assertEqual(sim.rb(FIGHTER + 0x1515), left, S.NAME)
                self.assertEqual(parts, [(FIGHTER + 0x1FC + 0xC0 * S.ASM_CONSTS["GB_BONE"], 0x1C)], S.NAME)


if __name__ == "__main__":
    unittest.main()
