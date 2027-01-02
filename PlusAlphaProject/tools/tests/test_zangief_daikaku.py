"""O que a Daikaku do Zangief defende (extra_mods/character_patches/zangief_daikaku.h): um acerto so. Roda o C com os golpes de verdade
do disco. Precisa do disco do jogo e do gcc do PATH."""
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
sys.path[:0] = [str(HERE.parent), str(HERE)]
import ex2_patch as P  # noqa: E402
import zangief_patch_recipe as Z  # noqa: E402

FIGHTERS, STEP, BALLS, RECORDS, OTHER_PAC = 0x1D4EA0, 0x1528, 0x1DF158, 0x1D1FC8, 0x100000
TAKEN = [0x80123BA8, 0x80123A94, 0x801690D4]


@unittest.skipUnless(shutil.which("gcc"), "sem gcc")
class Daikaku(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.exe = P.C.read_disc(P.C.DISC_A, P.C.EXE_A)
            cls.pacs = {i: P.C.read_disc(P.C.DISC_A, f"PL/P{i:02X}.PAC") for i in (0x00, 0x07, 0x0C, 0x0D, 0x10, 0x19)}
        except Exception as error:
            raise unittest.SkipTest(f"precisa do disco: {error}")
        root = PROJECT.parent / ".tmp" / "claude"
        cls.tmp = tempfile.TemporaryDirectory(dir=str(root) if root.is_dir() else None)
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.bin = Path(cls.tmp.name) / "t.exe"
        subprocess.run(["gcc", "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror", "-I", str(PROJECT.parent / "psxrecomp/runtime/include"),
                        str(HERE / "test_zangief_daikaku.c"), "-o", str(cls.bin)], check=True)

    def hit(self, fighter=0x0C, anim=0x306, at=None, side=0, ball=None, wait=None, **z):
        """O golpe `anim` encosta no Zangief do lado `side`; `at`: quadro do golpe (None: o primeiro acerto); `ball`: o registro de
        uma magia; `wait`: (vaga, estado, passo, espera) de uma magia dele que ja acertou. Devolve (chamadas, antes, depois, atacante, zangief)."""
        ram, pac = bytearray(0x200000), self.pacs[fighter]
        ram[0x101000:0x101000 + len(self.exe) - 0x800] = self.exe[0x800:]
        ram[OTHER_PAC:OTHER_PAC + len(pac)] = pac
        so = P.F.sections(pac)
        me, foe = FIGHTERS + STEP * side, FIGHTERS + STEP * (1 - side)
        records = OTHER_PAC + so[6] + P.H.REC_OFF
        struct.pack_into("<I", ram, RECORDS + 4 * (1 - side), 0x80000000 | records)
        struct.pack_into("<H", ram, foe + 0x70, 1 - side)
        struct.pack_into("<H", ram, me + 0x70, side)
        attacker = foe
        if ball is None:
            entry = OTHER_PAC + so[7] + P.u32(pac, so[7] + 4 * anim)
            p = entry + 13
            while at is not None and ram[p] + ram[p + 1] <= at:          # o motor anda a lista com o quadro
                p += 3
            struct.pack_into("<II", ram, foe + 0x58, 0x80000000 | entry, 0x80000000 | p if ram[p] != 0xFF else 0)
            struct.pack_into("<H", ram, foe + 0x1DA, ram[p] if at is None else at)
            while at is not None and ram[p + 3] != 0xFF and ram[p + 3] <= at:          # no quadro comum a dois acertos, o que comeca
                p += 3
            ram[foe + 0x72] = ram[entry + (ram[p + 2] >> 6)]
        else:
            attacker = BALLS + 0x2188 * (1 - side)
            struct.pack_into("<H", ram, attacker + 0x70, 1 - side)
            ram[attacker + 0x72] = ball
        if wait is not None:
            there = BALLS + 0x2188 * (1 - side) + 0x10C4 * wait[0]
            ram[there], ram[there + 4], ram[there + 5], ram[there + 0xC] = 2, *wait[1:]
            struct.pack_into("<3I", ram, there + 0x10, 0x10000, 0x20000, 0x30000)
            struct.pack_into("<6I", ram, there + 0x28, 0x300, 0x200, 0x100, 0x10, 0x20, 0x30)
        for name, (offset, size, value) in {"mode": (0x1512, 1, 0x13), "state": (0x1517, 1, Z.STATE), "step": (5, 1, 1),
                                            "used": (Z.USED, 1, 0), "parry": (Z.PARRY, 1, 0), "caught": (Z.BALL, 1, 0), "frame": (0x1DA, 2, 5), "list": (0x5C, 4, 0x80001234),
                                            "attacker": (0x6C, 4, 0x80000000 | attacker), "pause": (0x73, 1, 0), "row": (0x75, 1, 0)}.items():
            ram[me + offset:me + offset + size] = z.get(name, value).to_bytes(size, "little")
        for k, v in enumerate((0x111, 0x222, 0x333)):
            struct.pack_into("<H", ram, me + 0x1394 + 2 * k, v)
        a, b = Path(self.tmp.name) / "a", Path(self.tmp.name) / "b"
        a.write_bytes(ram)
        out = subprocess.run([str(self.bin), str(a), str(b), f"{0x80000000 | me:X}"], capture_output=True, text=True, check=True).stdout
        return [int(c.split(":")[0], 16) for c in out.split()], bytes(ram), b.read_bytes(), attacker, me

    def used(self, **k):
        calls, before, after, _a, me = self.hit(**k)
        if not after[me + Z.USED]:
            self.assertEqual((calls, before), ([], after))              # nao defendeu: nada muda
        return after[me + Z.USED]

    def test_each_press_takes_one_hit_of_any_attack(self):
        for side in (0, 1):
            for fighter, anim, at in ((0x0C, 0x306, None), (0x0D, 0x306, 3), (0x0D, 0x306, 7), (0x0D, 0x306, 20), (0x19, 0x31D, None), (0x0C, 0x32E, None)):
                self.assertEqual(self.used(fighter=fighter, anim=anim, at=at, side=side), 1, (fighter, anim))
            self.assertEqual(self.used(ball=26, side=side), 1)

    def test_what_a_taken_hit_writes(self):
        for side in (0, 1):
            for ball in (None, 26):
                calls, before, after, foe, me = self.hit(side=side, ball=ball)
                self.assertEqual(calls, TAKEN)
                self.assertEqual((P.u32(after, me + 0x6C), P.u32(after, me + 0x5C)), (0, 0x80001234))
                self.assertEqual((after[me + Z.USED], after[me + Z.PARRY]), (1, 1))
                self.assertEqual(struct.unpack_from("<H", after, foe + 0x70)[0], (1 - side) | 0x4018)
                self.assertEqual(tuple(after[me + 0x73:me + 0x76]), (10, 0, 15))
                record = P.u32(before, RECORDS + 4 * (1 - side)) + 32 * before[foe + 0x72] & 0x1FFFFF
                row = 15 if ball is None else before[record + 8] >> 4
                first = before[P.u32(before, 0x1B2AF4 + 4 * row) & 0x1FFFFF] if ball is not None else 10
                self.assertEqual(tuple(after[foe + 0x73:foe + 0x76]), (first, 0, row))
                self.assertEqual((after[0x1000], after[0x1002], after[0x1003], after[0x1100], after[0x1102]), (1, 10, 2 + side, 1, 5))
                self.assertEqual(struct.unpack_from("<HxxHxxH", after, 0x103A), (0x111, 0x222, 0x333))
                self.assertEqual(struct.unpack_from("<HxxHxxH", after, 0x11AA), (0x111, 0x222, 0x333))

    def test_only_one_hit_and_only_while_it_is_active(self):
        self.assertEqual([self.used(frame=f) for f in (0, 10, 11, 29)], [1, 1, 0, 0])
        self.assertEqual(self.used(step=0, frame=40), 1)                                    # aceito, mas ainda preso numa pausa
        for off in ({"mode": 0x12}, {"state": 4}, {"attacker": 0}):
            self.assertEqual(self.used(**off), 0, off)
        calls, before, after, _a, _me = self.hit(used=1)
        self.assertEqual((calls, before), ([], after))

    def test_throws_go_through(self):
        pac = self.pacs[0x0C]
        so = P.F.sections(pac)
        grabs = [k for k in range(256) if struct.unpack_from("<H", pac, so[6] + P.H.REC_OFF + 32 * k + 12)[0] & 0x20]
        self.assertTrue(grabs)
        self.assertEqual({self.used(ball=k) for k in grabs}, {0})

    def test_a_parried_fireball_waits_for_the_pause_and_stays_where_it_is(self):
        """(estado, passo, espera, pausa) -> (espera, desfaz o passo?, continua marcada?)"""
        for side in (0, 1):
            for slot in (0, 1):
                for state, step, left, pause, want in ((3, 1, 3, 9, (8, 0, 1)), (3, 1, 7, 8, (8, 1, 1)), (2, 1, 7, 2, (8, 1, 1)), (3, 1, 6, 0, (6, 1, 1)), (3, 1, 3, 0, (3, 1, 1)),
                                                       (1, 1, 2, 9, (2, 0, 1)), (3, 0, 2, 9, (2, 0, 1)), (3, 1, 40, 9, (40, 0, 1)), (6, 1, 3, 9, (3, 0, 0))):
                    _c, before, after, _a, me = self.hit(side=side, attacker=0, used=1, parry=1, caught=1, pause=pause, wait=(slot, state, step, left))
                    there = BALLS + 0x2188 * (1 - side) + 0x10C4 * slot
                    moved = [(P.u32(after, there + 0x10 + k) - P.u32(before, there + 0x10 + k)) for k in (0, 4, 8)]
                    self.assertEqual((struct.unpack_from("<H", after, there + 0xC)[0], after[me + Z.BALL]), want[::2], (state, step, left, pause))
                    self.assertEqual(moved, [0x300 - 0x10, 0x200 - 0x20, 0x100 - 0x30] if want[1] else [0, 0, 0], (state, step, left, pause))

    def test_a_fireball_that_was_not_parried_moves_as_always(self):
        for z in ({"caught": 0}, {"caught": 1, "mode": 0x1C}):
            _c, before, after, _a, me = self.hit(attacker=0, pause=0, wait=(0, 3, 1, 3), **z)
            there = BALLS + 0x2188
            if z["caught"] == 0:
                self.assertEqual(before, after)
            self.assertEqual(after[me + Z.BALL], 0)
        _c, _b, after, ball, me = self.hit(ball=26)
        self.assertEqual(after[me + Z.BALL], 1)

    def test_the_pause_of_a_super_flash_does_not_get_in_the_way(self):
        for pause in range(11):
            self.assertEqual(self.hit(ball=26, pause=pause, row=15)[0], TAKEN, pause)

    def test_the_hook_is_declared(self):
        toml = (PROJECT / "game.toml").read_text(encoding="utf-8")
        self.assertIn("0x8015201C", re.search(r"^mod_function_entry_funcs = \[(.*?)\]", toml, re.M).group(1))
        self.assertEqual(P.u32(self.exe, 0x800 + 0x8015201C - 0x80101000), 0x27BDFFE0)     # addiu sp: o comeco da rotina


if __name__ == "__main__":
    unittest.main()
