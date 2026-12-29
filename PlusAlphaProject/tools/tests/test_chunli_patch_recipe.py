"""Patch da Chun-Li (tools/chunli_patch_recipe.py e extra_mods/character_patches/chunli_patch.c): a decisao nova no simulador com a
permissao real do executavel, a rotina do Hazan Tenshokyaku comparada com a do EX2, as animacoes lidas de volta pelo formato do
alpha e o plugin em C comparado byte a byte com a receita. Precisa dos dois discos; a parte em C, de gcc."""
import random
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

import chunli_patch_recipe as R  # noqa: E402
from mips_sim import END, SimFull, s32  # noqa: E402

PLAYER, SP = 0x801D4EA0, 0x801FFF00
EXE_LOAD = 0x80101000


def sources():
    try:
        files = R.load_files()
        files["exe"] = R.C.read_disc(R.C.DISC_A, R.C.EXE_A)
        return files
    except Exception:
        return None


FILES = sources()


class ExeSim(SimFull):
    def alu(self, pc):
        w = self.fetch(pc)
        if w >> 26 == 0 and w & 63 == 7:                        # srav (a permissao do executavel)
            self.r[(w >> 11) & 31] = (s32(self.r[(w >> 16) & 31]) >> (self.r[(w >> 21) & 31] & 31)) & 0xFFFFFFFF
            return None
        return super().alu(pc)

    def run(self, pc):
        self.r[29], self.r[31] = SP, END
        while pc != END:
            pc = self.step(pc)
        return self.r[2]


def tiny_iso(path, data):
    """Imagem ISO 9660 minima (setores de 2048 bytes) com um arquivo PASTA/NOME."""
    def record(name, lba, size, folder):
        r = bytearray(33 + len(name) + (len(name) + 1) % 2)
        r[0] = len(r)
        struct.pack_into("<I", r, 2, lba)
        struct.pack_into("<I", r, 10, size)
        r[25], r[32] = 2 * folder, len(name)
        r[33:33 + len(name)] = name
        return bytes(r)
    folder, name = (p.encode() for p in path.split("/"))
    out = bytearray(19 * 2048)
    out[16 * 2048:16 * 2048 + 6] = b"\x01CD001"
    out[16 * 2048 + 156:16 * 2048 + 156 + 34] = record(b"\0", 17, 2048, 1)
    for lba, body in ((17, record(folder, 18, 2048, 1)), (18, record(name + b";1", 19, len(data), 0))):
        out[lba * 2048:lba * 2048 + len(body)] = body
    return bytes(out + data + bytes(-len(data) % 2048))


@unittest.skipUnless(FILES, "precisa dos dois discos")
class ChunliPatch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.at, cls.sides = R.build(FILES)

    def test_header_is_current(self):
        self.assertEqual(R.HEADER.read_text(encoding="utf-8"), R.emit_header(FILES))

    def ram(self, side):
        """RAM de um lado com o PAC e o overlay dela, antes do patch."""
        ram = bytearray(0x200000)
        exe = FILES["exe"]
        ram[0x101000:0x101000 + len(exe) - 0x800] = exe[0x800:]
        pac, ovl = 0x4E800 + R.SIDE_DELTA * side, 0x43000 + R.SIDE_DELTA * side
        ram[pac:pac + len(FILES["pac"])] = FILES["pac"]
        ram[ovl:ovl + len(FILES["ovl"][side])] = FILES["ovl"][side]
        return ram

    def patched(self, side):
        ram = self.ram(side)
        for a, b in R.expected_ram(FILES, side, (self.at, self.sides)).items():
            ram[a & 0x1FFFFF:(a & 0x1FFFFF) + len(b)] = b
        return ram

    def test_the_animations_read_back_as_the_ex2_ones(self):
        want = {a["id"]: a for a in R.X.decode_anims(FILES["ex2_pac"])}
        for side in (0, 1):
            ram = self.patched(side)
            bank = 0x4E800 + R.SIDE_DELTA * side + self.at["bank"]
            for k in range(0x31):                                   # as dela continuam iguais; a sentinela mudou de lugar
                self.assertNotEqual(R.u32(ram, bank + 4 * k), 0x08000000)
            self.assertEqual(R.u32(ram, bank + 4 * 0x31), 0x08000000)
            got = {a["id"]: a for a in self.decode(ram, bank)}
            stock = {a["id"]: a for a in R.F.decode_anims(FILES["pac"])}
            for i in range(0x300, 0x32E):
                self.assertEqual(got[i], stock[i])
            for i in R.ANIMS:
                self.assertEqual([(f["pos"], f["rot"]) for f in got[i]["frames"]], [(f["pos"], f["rot"]) for f in want[i]["frames"]])
                self.assertEqual(got[i]["end"], want[i]["end"])

    @staticmethod
    def decode(ram, bank):
        out, seen = [], {}
        for k in range(0x31):
            off = R.u32(ram, bank + 4 * k)
            if off in seen:
                out.append({"id": 0x300 + k, "same": seen[off]})
                continue
            seen[off] = 0x300 + k
            at = off - 0x100000000 if off & 0x80000000 else off
            # o leitor do Model View para no bit 27; o jogo compara com os tres valores exatos: poses abaixo do banco viram positivas
            low = 0x43000 if bank < 0x8CA00 else 0x8CA00
            rec, n = bank + at, struct.unpack_from("<H", ram, bank + at)[0] + 1
            view = bytearray(ram)
            for q in range(n):
                p = R.u32(view, rec + 12 + 8 * q)
                struct.pack_into("<I", view, rec + 12 + 8 * q, (p + bank - low) & 0xFFFFFFFF)
            out.append({"id": 0x300 + k, "same": None, **R.F.decode_anim(bytes(view), low, bank + at - low)})
        return out

    def test_the_hit_entries_point_at_the_new_slots(self):
        ram = self.patched(0)
        sec7 = 0x4E800 + self.at["sec7"]
        for i in R.ANIMS:
            at = (sec7 + R.u32(ram, sec7 + 4 * i)) & 0xFFFFFFFF
            entry = bytes(ram[at:at + R.H.entry_length(ram, at)])
            recs, spheres, body = R.H.used_indices(entry)
            self.assertTrue(recs and recs <= set(R.REC_SLOTS))
            self.assertTrue(spheres and all(240 <= s < 248 for s in spheres))
            self.assertFalse(body)

    def test_only_the_last_hit_of_her_kikosho_changes(self):
        for side in (0, 1):
            before, after = self.ram(side), self.patched(side)
            lo = 0x4E800 + R.SIDE_DELTA * side + self.at["sec6"] + R.H.REC_OFF
            changed = {i for i in range(256 * 32) if before[lo + i] != after[lo + i]}
            self.assertEqual({i for i in changed if i < 240 * 32}, {32 * 61 + k for k in R.KIKOSHO})
            self.assertEqual({after[lo + 32 * r + 1] for r in R.REC_SLOTS}, {R.HAZAN_LEVEL})

    # --- decisao de comando
    def decide(self, side=0, match=1, **fields):
        d = R.SIDE_DELTA * side
        sim = ExeSim()
        ram = self.patched(side)
        lo = 0x43000 + d
        sim.load(0x80000000 + lo, ram[lo:lo + 0xB800])
        sim.load(0x8015D718, FILES["exe"][0x800 + 0x8015D718 - EXE_LOAD:0x800 + 0x8015D8F0 - EXE_LOAD])
        calls = []
        E = R.M.EXE
        sim.stubs[E["F_MATCH"]] = lambda s: calls.append(("match", s.r[5] - PLAYER, s.r[6], s.rd(s.r[29] + 0x10, 4))) or match
        sim.stubs[E["F_SETMODE"]] = lambda s: calls.append(("mode", s.r[5])) or 0
        sim.stubs[R.OLD_DECIDE + d] = lambda s: calls.append(("stock", s.r[4])) or 0
        for name, (offset, size) in {"flags": (0x70, 2), "mode": (0x1512, 1), "air": (0x1513, 1), "bar": (0x1515, 1),
                                     "state": (0x1517, 1), "cancel": (0x1521, 1)}.items():
            sim.poke(PLAYER + offset, size, fields.get(name, 0))
        sim.r[4], sim.r[16] = PLAYER, 0x1234
        pc = R.u32(ram, lo + 4)
        sim.r[29], sim.r[31] = SP, END
        while pc != END:                                            # a decisao dela e alcancada por salto, nao por chamada
            if pc == R.OLD_DECIDE + d:
                calls.append(("stock", sim.r[4]))
                pc = sim.r[31]
                break
            pc = sim.step(pc)
        self.assertEqual((sim.r[16], sim.r[29], pc), (0x1234, SP, END))
        self.assertEqual(calls[0], ("match", 0x1358, 0x80049800 + d, 6))
        return calls[1:], sim.rd(PLAYER + 0x1517, 1)

    def test_the_command_starts_the_move_only_on_the_ground_and_with_a_bar(self):
        stock = ([("stock", PLAYER)], 0)
        for side in (0, 1):
            self.assertEqual(self.decide(side, bar=0x32), ([("mode", 0x13)], 6))
            self.assertEqual(self.decide(side, bar=0x31), stock)
            self.assertEqual(self.decide(side, bar=0x96, air=3), stock)
            self.assertEqual(self.decide(side, bar=0x96, match=0), stock)

    def test_it_cancels_what_her_own_supers_cancel(self):
        def fires(**f):
            return self.decide(bar=0x96, **f)[0] == [("mode", 0x13)]
        self.assertTrue(fires(mode=0x12, cancel=0xF))               # normal
        self.assertTrue(fires(mode=0x13, state=3, flags=0x4000, cancel=0x10))        # especial que acertou
        self.assertTrue(fires(mode=0x13, state=4, flags=0x4000, cancel=0x10))        # super que acertou
        self.assertFalse(fires(mode=0x13, state=3, flags=0, cancel=0x10))            # especial no vazio
        self.assertFalse(fires(mode=0x13, state=6, flags=0x4000, cancel=0x10))       # nele mesmo
        self.assertFalse(fires(mode=0x1C))                          # apanhando

    # --- leitor do comando: EX2 x traducao, com o combinador real de cada executavel
    def reader(self, ex2, side, frames):
        """Quadros em que o comando sai, para uma lista de leituras do controle (direcao | botoes, olhando para a direita)."""
        sim = ExeSim()
        if ex2:
            sim.load(R.M.EX2_BASE, FILES["ex2_ovl"])
            lo, hi, load, exe = 0x801A4E60, 0x801A6900, R.EX2_EXE_LOAD, FILES["ex2_exe"]
            match, table, ctr, pad, tables, mode = 0x801A4EF4, 0x8002C0B0, 0x15E0, 0x1798, 0x801D54EC, 0x801E6671
        else:
            lo, hi, load, exe = 0x801582E4, 0x80159400, EXE_LOAD, FILES["exe"]
            match, table, ctr, pad, tables, mode = R.M.EXE["F_MATCH"], self.sides[side]["base"], 0x1358, 0x1500, R.READERS, 0x801D39B9
            words = self.sides[side]["words"]
            sim.load(self.sides[side]["base"], struct.pack(f"<{len(words)}I", *words))
        sim.load(lo, exe[0x800 + lo - load:0x800 + hi - load])
        sim.load(tables, exe[0x800 + tables - load:0x800 + tables - load + 0x40])
        who = PLAYER + R.PLAYER_STEP * side
        if not ex2:
            sim.poke(who + R.READER_FIELD, 4, self.sides[side]["labels"]["reader"])
        sim.poke(mode, 1, 5)
        old, out = 0, []
        for k, now in enumerate(frames):
            sim.poke(who + pad + 2, 2, old)
            sim.poke(who + pad, 2, now)
            old = now
            sim.r[4], sim.r[5], sim.r[6], sim.r[7] = who, who + ctr, table, SP + 0x80
            sim.poke(SP + 0x10, 4, 6)
            if sim.run(match) & 0xFFFF:
                out.append((k, sim.rb(SP + 0x80)))
                sim.poke(who + ctr, 4, 0)
        return out

    def test_the_command_is_read_like_in_the_ex2(self):
        rnd, down, back, down_back, forward = random.Random(214), 0x4000, 0x8000, 0xC000, 0x2000
        self.assertEqual(R.COMMAND[1:], struct.unpack_from("<4I", FILES["ex2_ovl"], 0xB4))
        fired = 0
        for _ in range(50):
            frames = [0] * 3
            for d in (down, down_back, back, down, down_back, back):
                frames += [d] * rnd.choice((2, 3, 4, 5, 7, 9, 10, 11, 12)) if rnd.random() < 0.97 else [rnd.choice((0, forward))] * 3
            at, held = len(frames) - rnd.randrange(-6, 6), rnd.choice((2, 4, 9))
            frames += [rnd.choice((0, back, down_back))] * 14
            button = rnd.choice((0x400, 0x200, 0x40))
            frames = [f | (button if at <= k < at + held else 0) for k, f in enumerate(frames)]
            want = self.reader(True, 0, frames)
            fired += bool(want)
            for side in (0, 1):
                self.assertEqual(self.reader(False, side, frames), want, frames)
        self.assertTrue(10 < fired < 45, fired)

    # --- rotina do golpe: EX2 x traducao
    def steps(self, ex2, side, sub, frame, ended, loops, landed):
        sim = ExeSim()
        if ex2:
            sim.load(R.M.EX2_BASE, FILES["ex2_ovl"])
            pc, f = R.UNIT.start, {"frame": 0x1E0, "end": 0x1D9, "loops": 0x1634, "air": 0x17AB}
            names = {k: v for k, v in R.CALLS.items()}
            names.update({0x801B6488: "F_VOICE"})
        else:
            lo = 0x43000 + R.SIDE_DELTA * side
            sim.load(0x80000000 + lo, self.patched(side)[lo:lo + 0xB800])
            pc, f = self.sides[side]["labels"]["hazan"], {"frame": 0x1DA, "end": 0x1D5, "loops": 0x139C, "air": 0x1513}
            names = {v: k for k, v in R.M.EXE.items()}
        log = []

        def stub(name, answer=0):
            count = {"F_ZERO": 0, "F_EFFECT": 0, "F_ADV": 0, "F_INTEG": 0, "F_CLAMP": 0, "F_VEL": 0, "F_POS": 1}.get(name, 1)

            def call(s):
                args = tuple(s.r[5:5 + count])
                name_ = {"setanim": "F_SETANIM"}.get(name, name)
                if name_ == "F_LANDBONE":
                    args = tuple(s.r[5:7])
                if name_ != "F_VOICE":
                    log.append((name_, args))
                return {"F_EFFECT": 0x80100000, "F_LANDBONE": landed}.get(name_, 0)
            return call
        for a, n in names.items():
            if isinstance(n, str) and (ex2 or n.startswith("F_")):
                sim.stubs[a] = stub(n)
        sim.poke(PLAYER + 5, 1, sub)
        sim.poke(PLAYER + 0x70, 2, 0x18)
        sim.poke(PLAYER + f["frame"], 2, frame)
        sim.poke(PLAYER + f["end"], 1, ended)
        sim.poke(PLAYER + f["loops"], 4, loops)
        sim.r[4] = PLAYER
        # setanim da traducao termina com salto para o executavel
        real = R.M.EXE["F_SETANIM"]
        sim.r[29], sim.r[31] = SP, END
        while pc != END:
            if pc == real and not ex2:
                sim.stubs[real](sim)
                pc = sim.r[31]
                continue
            pc = sim.step(pc)
        state = [sim.rd(PLAYER + o, n) for o, n in ((5, 1), (0x2C, 4), (0x38, 4), (0x40, 4), (0x44, 4), (0x70, 2))]
        return log, state, sim.rd(PLAYER + f["loops"], 4), sim.rd(PLAYER + f["air"], 1), bytes(sim.rb(0x80100000 + k) for k in range(0x40))

    def test_the_routine_does_what_the_ex2_one_does(self):
        cases = [(s, fr, e, lp, ln) for s in range(6) for fr in (0, 4, 9, 10, 12) for e in (0, 1) for lp in (0, 1) for ln in (0, 1)]
        for case in cases:
            want = self.steps(True, 0, *case)
            for side in (0, 1):
                self.assertEqual(self.steps(False, side, *case), want, case)

    # --- plugin em C
    @unittest.skipUnless(shutil.which("gcc"), "sem gcc")
    def test_plugin_writes_what_the_recipe_says(self):
        root = PROJECT.parent / ".tmp" / "claude"
        with tempfile.TemporaryDirectory(dir=str(root) if root.is_dir() else None) as tmp:
            tmp = Path(tmp)
            subprocess.run(["gcc", "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror", "-I", str(PROJECT.parent / "psxrecomp/runtime/include"),
                            str(HERE / "test_chunli_patch.c"), str(PROJECT / "extra_mods/extra_characters/ex2/ex2_fighter.c"),
                            "-o", str(tmp / "t.exe"), "-lm"], check=True)
            (tmp / "iso").write_bytes(tiny_iso("PL/P0EX.PAC", FILES["ex2_pac"]))
            bad = bytearray(FILES["ex2_pac"])
            bank = R.X.split_sections(FILES["ex2_pac"])[3][0]
            bad[bank + R.u32(bad, bank + 4 * 0x2E) + 8] ^= 1        # duracao do primeiro quadro da 0x32E
            (tmp / "bad").write_bytes(tiny_iso("PL/P0EX.PAC", bytes(bad)))

            def run(image, side, mode=1, fighter=0x0E, times=1, disc="iso", extra=()):
                (tmp / "a").write_bytes(image)
                out = subprocess.run([str(tmp / "t.exe"), str(tmp / "a"), str(tmp / "b"), str(side), str(mode), str(fighter), str(times),
                                      "-" if disc is None else str(tmp / disc), *extra], capture_output=True, text=True, check=True).stdout.split()
                after = bytearray((tmp / "b").read_bytes())
                after[0x1DC9D0] = after[0x1D4EA2 + side * 0x1528] = 0
                return bytes(after), tuple(map(int, out))

            for side in (0, 1):
                stock, want = bytes(self.ram(side)), bytes(self.patched(side))
                stock, want = (bytes(b[:0x1DC9D0] + b"\0" + b[0x1DC9D1:]) for b in (stock, want))
                got = run(stock, side)
                self.assertEqual(got[1][:4], (1, 0, 0, 0))
                self.assertEqual([hex(i) for i in range(len(want)) if got[0][i] != want[i]][:8], [])
                self.assertEqual(run(stock, side, times=2)[0], want)              # carregar de novo nao estraga
                self.assertEqual(run(want, side)[0], want)
                self.assertEqual(run(stock, side, mode=0), (stock, (0, 0, 0, 0, 0, 0)))
                self.assertEqual(run(stock, side, fighter=5), (stock, (0, 0, 0, 0, 0, 0)))
                self.assertEqual(run(stock, side, disc=None), (stock, (0, 0, 1, 0, 0, 0)))
                self.assertEqual(run(stock, side, disc="bad", times=2), (stock, (0, 0, 0, 1, 0, 0)))
                pac = 0x4E800 + R.SIDE_DELTA * side
                for at in (pac + self.at["rec0"] + 40, pac + self.at["sec6"] + 0xA0 + 32 * 241 + 4, 0x43004 + R.SIDE_DELTA * side,
                           pac + self.at["sec7"] + 4 * 0x32F):
                    other = bytearray(stock)
                    other[at] ^= 0x55
                    self.assertEqual(run(bytes(other), side), (bytes(other), (0, 1, 0, 0, 0, 0)))
                # folha de golpes: as linhas dela e a nova, so quando o golpe esta no lado
                after, counts = run(stock, side, extra=("list",))
                self.assertEqual(counts[4], 1)
                rows = self.read_list(after, counts[5])
                before = self.read_list(stock, R.u32(stock, (0x801B7CCC + 4 * 0x0E) & 0x1FFFFF))
                self.assertEqual(rows[:-1], before)
                self.assertEqual(rows[-1], (1, [6, 6, 5, 1], "Hazan-Tensho-Kyaku"))
                self.assertEqual(run(stock, side, disc=None, extra=("list",))[1][4], 0)

    @staticmethod
    def read_list(ram, p):
        rows, p = [], p & 0x1FFFFF
        while ram[p] != 0xFF:
            icons = list(ram[p + 1:p + 12])
            name = R.u32(ram, p + 12) & 0x1FFFFF
            rows.append((ram[p], icons[:icons.index(0xFF)], bytes(ram[name:ram.index(0, name)]).decode()))
            p += 16
        return rows


if __name__ == "__main__":
    unittest.main()
