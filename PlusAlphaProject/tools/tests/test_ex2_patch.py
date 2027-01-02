"""Golpes do EX2 em lutadores do proprio jogo pela receita comum (tools/ex2_patch.py; Pullum, Guile, Ryu, C. Jack, Zangief, e o do Allen, que nao usa o EX2): cabecalho em dia,
animacoes lidas de volta, a decisao nova no simulador com a permissao real do executavel e o plugin em C comparado byte a byte com a
receita. Precisa dos dois discos; a parte em C, de gcc. Um lutador so: python -m unittest tools.tests.test_ex2_patch.Guile"""
import math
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
import allen_patch_recipe  # noqa: E402
import cjack_patch_recipe  # noqa: E402
import guile_patch_recipe  # noqa: E402
import pullum_patch_recipe  # noqa: E402
import pullum_wind_recipe  # noqa: E402
import ryu_patch_recipe  # noqa: E402
import xc_variant_images as xc  # noqa: E402
import zangief_patch_recipe  # noqa: E402
from mips_sim import END, SimFull, s16, s32  # noqa: E402

PLAYER, OTHER, SP, EXE_LOAD = P.PLAYER, P.PLAYER + P.PLAYER_STEP, 0x801FFF00, 0x80101000
BALLS = 0x801DF158                          # duas vagas por lado, a 0x10C4 uma da outra; lados a 0x2188


def tiny_iso(files):
    """Imagem ISO 9660 minima (setores de 2048 bytes) com os arquivos {PASTA/NOME: dados}."""
    def record(name, lba, size, folder):
        r = bytearray(33 + len(name) + (len(name) + 1) % 2)
        r[0] = len(r)
        struct.pack_into("<I", r, 2, lba)
        struct.pack_into("<I", r, 10, size)
        r[25], r[32] = 2 * folder, len(name)
        r[33:33 + len(name)] = name
        return bytes(r)
    folders = sorted({p.split("/")[0] for p in files})
    lba, body, listing = 18 + len(folders), b"", {f: b"" for f in folders}
    for path, data in files.items():
        folder, name = path.split("/")
        listing[folder] += record(name.encode() + b";1", lba, len(data), 0)
        data += bytes(-len(data) % 2048)
        body += data
        lba += len(data) // 2048
    root = b"".join(record(f.encode(), 18 + k, 2048, 1) for k, f in enumerate(folders))
    head = bytearray(16 * 2048 + 2048)
    head[16 * 2048:16 * 2048 + 6] = b"\x01CD001"
    head[16 * 2048 + 156:16 * 2048 + 156 + 34] = record(b"\0", 17, 2048, 1)
    return bytes(head) + b"".join(x + bytes(2048 - len(x)) for x in (root, *(listing[f] for f in folders))) + body


class ExeSim(SimFull):
    def alu(self, pc):
        w = self.fetch(pc)
        if w >> 26 == 0 and w & 63 == 7:                    # srav (a permissao do executavel)
            self.r[(w >> 11) & 31] = (s32(self.r[(w >> 16) & 31]) >> (self.r[(w >> 21) & 31] & 31)) & 0xFFFFFFFF
            return None
        return super().alu(pc)

    def cop2(self, w):
        """RTPT e RTPS sem perspectiva: a tela recebe o x e o y do ponto (com a camera do teste, a posicao no cenario)."""
        if w & 63 not in (0x30, 1) or not w >> 25 & 1:
            return super().cop2(w)
        for k in range(3 if w & 63 == 0x30 else 1):
            self.dr[12], self.dr[13], self.dr[14], self.dr[19] = self.dr[13], self.dr[14], self.dr[2 * k], 0x1000

    def run(self, pc):
        self.r[29], self.r[31] = SP, END
        while pc != END:
            pc = self.step(pc)
        return self.r[2]


class Base:
    S = PLUGIN = None
    ROUTINES = ()                                           # rotinas de estado escritas em ASM, fora de UNITS
    RENAMED = ()                                            # linhas da folha do jogo que mudam de comando
    CHANGED = ()                                            # animacoes do lutador que o mesmo plugin muda por outra receita

    @classmethod
    def setUpClass(cls):
        try:
            cls.files = P.load_files(cls.S)
            cls.exe = P.C.read_disc(P.C.DISC_A, P.C.EXE_A)
        except Exception as error:
            raise unittest.SkipTest(f"precisa dos dois discos: {error}")
        cls.at, cls.sides = P.build(cls.S, cls.files)

    def ram(self, side):
        """RAM de um lado com o executavel, o PAC e o overlay, antes do patch."""
        ram, d = bytearray(0x200000), P.SIDE_DELTA * side
        ram[0x101000:0x101000 + len(self.exe) - 0x800] = self.exe[0x800:]
        for at, data in ((0x4E800 + d, self.files["pac"]), (0x43000 + d, self.files["ovl"][side])):
            ram[at:at + len(data)] = data
        return ram

    def also(self, ram, side):
        """O que o mesmo plugin escreve fora desta receita."""

    def patched(self, side, sheet=True):
        ram = self.ram(side)
        self.also(ram, side)
        copies = {P.PAC_BASE + P.SIDE_DELTA * side + p for p, _b in P.sheet_rows(self.S, self.files, self.at)}
        for a, b in P.expected_ram(self.S, self.files, side, (self.at, self.sides)).items():
            if sheet or a not in copies:
                ram[a & 0x1FFFFF:(a & 0x1FFFFF) + len(b)] = b
        return ram

    def test_header_is_current(self):
        self.assertEqual(self.S.HEADER.read_text(encoding="utf-8"), P.emit_header(self.S, self.files))

    def test_the_ex2_tables_stay_out_of_the_header(self):
        header = xc.parse_header(self.S.HEADER)
        for side in (0, 1):
            words = header[f"{self.S.PREFIX}_words_side{side + 1}"]
            for _file, _src, size, word in self.sides[side]["fill"]:
                self.assertEqual(words[word:word + size // 4], [0] * (size // 4))
            self.assertEqual(xc.ex2_patch_words(header, self.S.PREFIX, side + 1), self.sides[side]["words"])
        self.assertEqual({f[2] for f in self.sides[0]["fill"]},
                         {size for name, size in getattr(self.S, "DATA", {}).values() if self.S.CONSTS[name] is P.DISC})

    def test_the_animations_read_back_as_the_ex2_ones(self):
        want = {a["id"]: a for a in P.X.decode_anims(self.files["ex2_pac"])}
        if getattr(self.S, "GUEST", None):                                            # as do segundo doador
            want.update({a["id"]: a for a in P.X.decode_anims(self.files["guest_pac"]) if a["id"] in self.S.GUEST[1]})
        stock = {a["id"]: a for a in P.F.decode_anims(self.files["pac"])}
        for side in (0, 1):
            ram, low = self.patched(side), 0x43000 + P.SIDE_DELTA * side
            bank = 0x4E800 + P.SIDE_DELTA * side + self.at["bank"]
            count = self.at["first"] - 0x300 + len(P.new_ids(self.S))
            self.assertEqual(P.u32(ram, bank + 4 * count), 0x08000000)

            def read(i):
                off = P.u32(ram, bank + 4 * (i - 0x300))
                rec = bank + (off - (1 << 32) if off & 0x80000000 else off)
                view = bytearray(ram)
                for q in range(struct.unpack_from("<H", ram, rec)[0] + 1):     # o leitor do Model View nao aceita pose abaixo do banco
                    p = P.u32(view, rec + 12 + 8 * q)
                    if P.u32(ram, rec + 4) & 2:                            # poses de duracao variavel: o bit 27 seria o fim
                        self.assertFalse(p & P.LAST_POSE, hex(i))
                    struct.pack_into("<I", view, rec + 12 + 8 * q, (p + bank - low) & 0x1FFFFF)
                return P.F.decode_anim(bytes(view), low, rec - low)
            for i, anim in stock.items():
                if anim["same"] is None and i not in self.CHANGED:
                    self.assertEqual([f["rot"] for f in read(i)["frames"]], [f["rot"] for f in anim["frames"]], hex(i))
            for ex2, i in self.S.ANIMS.items():
                got = read(i)
                source = want[ex2]
                while source["same"] is not None:
                    source = want[source["same"]]
                still = ex2 in getattr(self.S, "STILL", ())                       # sem avancar nem recuar
                self.assertEqual([f["pos"] for f in got["frames"]], [[*f["pos"][:2], 0 if still else f["pos"][2]] for f in source["frames"]], hex(ex2))
                turns = [[[f["rot"][k:k + 3] for k in range(0, 57, 3)] for f in a["frames"]] for a in (got, source)]
                if source["interp"]:                                              # o mesmo giro, na forma mais perto da pose anterior
                    for have, asked in zip(*turns):
                        self.assertTrue(all(h in (w, P.other_form(w)) for h, w in zip(have, asked)), hex(ex2))
                    for was, now in zip(turns[0], turns[0][1:]):
                        self.assertTrue(all(P.turn_cost(a, b) <= P.turn_cost(a, P.other_form(b)) for a, b in zip(was, now)), hex(ex2))
                else:
                    self.assertEqual(*turns, hex(ex2))
                self.assertEqual(got["end"], source["end"])
            for i, same in getattr(self.S, "ALIASES", {}).values():
                self.assertEqual(P.u32(ram, bank + 4 * (i - 0x300)), P.u32(ram, bank + 4 * (self.S.ANIMS.get(same, same) - 0x300)))

    # --- decisao de comando
    def decide(self, side=0, match=None, balls=(0, 0), **fields):
        """`match`: o estado (ou os estados) cujo comando saiu. Devolve (chamadas que nao sao leitura, estado)."""
        d, sim, ram, calls = P.SIDE_DELTA * side, ExeSim(), self.patched(side), []
        lo, exe = 0x43000 + d, self.exe
        sim.load(0x80000000 + lo, ram[lo:lo + 0xB800])
        for a, b in ((0x8015D718, 0x8015D8F0), (0x80123CA8, 0x80123D20)):
            sim.load(a, exe[0x800 + a - EXE_LOAD:0x800 + b - EXE_LOAD])
        self.read = []

        def matched(s):
            self.read.append((s.rd(s.r[29] + 0x10, 4), s.rd(PLAYER + 0x1500, 2)))
            return int(s.rd(s.r[29] + 0x10, 4) in (match if isinstance(match, tuple) else (match,)))
        sim.stubs[P.EXE["F_MATCH"]] = matched
        sim.stubs[P.EXE["F_SETMODE"]] = lambda s: calls.append(("mode", s.r[5])) or 0
        old = next(o for _a, label, o, _k in self.S.ENTRIES if label == "decide")
        sim.stubs[old + d] = lambda s: calls.append(("stock", s.rd(PLAYER + 0x1500, 2))) or 0
        for name, (offset, size) in {"flags": (0x70, 2), "mode": (0x1512, 1), "air": (0x1513, 1), "bar": (0x1515, 1), "y": (0x16, 2),
                                     "state": (0x1517, 1), "cancel": (0x1521, 1), "now": (0x1500, 2), "before": (0x1502, 2),
                                     "older": (0x1504, 2), "used": (0x148C, 1)}.items():
            sim.poke(PLAYER + offset, size, fields.get(name, 0))
        for k, busy in enumerate(balls):
            for lado in (0, 1):
                sim.poke(BALLS + 0x10C4 * k + 0x2188 * lado, 1, busy if lado == fields.get("flags", 0) & 1 else 1 - busy)
        sim.poke(PLAYER + 0x68, 4, OTHER)
        sim.r[4], sim.r[16], sim.r[17] = PLAYER, 0x1234, 0x5678
        sim.run(P.u32(ram, lo + 4))
        self.assertEqual((sim.r[16], sim.r[17], sim.r[29]), (0x1234, 0x5678, SP))
        self.kept = sim.rd(PLAYER + 0x1490, 4) if sim.rd(PLAYER + 0x148C, 4) else 0
        return calls, sim.rd(PLAYER + 0x1517, 1)

    def test_other_states_keep_their_routine(self):
        if not any(label == "specials" for _a, label, _o, _k in self.S.ENTRIES):
            return                                          # o despacho e o do lutador: so ponteiros da tabela dele mudam
        for side in (0, 1):
            ram, d = self.patched(side), P.SIDE_DELTA * side
            old = next(o for _a, label, o, _k in self.S.ENTRIES if label == "specials") + d
            lo = 0x43000 + d
            for state in range(16):
                sim = ExeSim()
                sim.load(0x80000000 + lo, ram[lo:lo + 0xB800])
                sim.poke(PLAYER + 0x1517, 1, state)
                sim.r[4], sim.r[29], sim.r[31] = PLAYER, SP, END
                pc = P.u32(ram, lo + 8)
                targets = {old, *(self.sides[side]["labels"][n] for n in (*self.ROUTINES, *(u.name for u in self.S.UNITS)))}
                while pc not in targets:
                    pc = sim.step(pc)
                self.assertEqual(pc != old, state in self.STATES, state)
                self.assertEqual(sim.r[29], SP)

    # --- plugin em C
    def test_plugin_writes_what_the_recipe_says(self):
        if not shutil.which("gcc"):
            self.skipTest("sem gcc")
        root = PROJECT.parent / ".tmp" / "claude"
        with tempfile.TemporaryDirectory(dir=str(root) if root.is_dir() else None) as tmp:
            tmp = Path(tmp)
            subprocess.run(["gcc", "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror", "-I", str(PROJECT.parent / "psxrecomp/runtime/include"),
                            str(HERE / "test_ex2_patch.c"), str(PROJECT / "extra_mods/extra_characters/ex2/ex2_fighter.c"),
                            "-o", str(tmp / "t.exe"), "-lm"], check=True)
            pac = P.X.pac_path(self.S.EX2_ID)
            ovl = f"OVL/PL{self.S.EX2_ID:02X}_1.OVL"                      # as tabelas que o cabecalho nao leva
            sheet = {**self.files["sheet"], **({P.X.pac_path(self.S.GUEST[0]): self.files["guest_pac"]} if "guest_pac" in self.files else {})}
            (tmp / "iso").write_bytes(tiny_iso({pac: self.files["ex2_pac"], ovl: self.files["ex2_ovl"], **sheet}))
            bad = bytearray(self.files["ex2_pac"])
            bank, first = P.X.split_sections(self.files["ex2_pac"])[3][0], next(iter(self.S.ANIMS)) - 0x300
            bad[bank + P.u32(bad, bank + 4 * first) + 8] ^= 1            # duracao de um quadro
            (tmp / "bad").write_bytes(tiny_iso({pac: bytes(bad), ovl: self.files["ex2_ovl"], **sheet}))
            broken = ["bad"]
            if "guest_pac" in self.files:                                 # o segundo doador com uma pose diferente, ou sem o arquivo
                path, guest = P.X.pac_path(self.S.GUEST[0]), bytearray(self.files["guest_pac"])
                bank = P.X.split_sections(self.files["guest_pac"])[3][0]
                guest[bank + P.u32(guest, bank + 4 * (self.S.GUEST[1][0] - 0x300)) + 8] ^= 1
                host = {pac: self.files["ex2_pac"], ovl: self.files["ex2_ovl"], **self.files["sheet"]}
                (tmp / "guest").write_bytes(tiny_iso({**host, path: bytes(guest)}))
                (tmp / "alone").write_bytes(tiny_iso(host))
                broken += ["guest", "alone"]
            tables = self.sides[0]["fill"]
            if tables:                                                    # tabela diferente, ou disco sem o overlay: nada e escrito
                table = bytearray(self.files["ex2_ovl"])
                table[tables[0][1]] ^= 1
                (tmp / "table").write_bytes(tiny_iso({pac: self.files["ex2_pac"], ovl: bytes(table), **sheet}))
                (tmp / "none").write_bytes(tiny_iso({pac: self.files["ex2_pac"], **sheet}))

            def run(image, side, mode=1, fighter=self.S.FIGHTER_ID, times=1, disc="iso", extra=()):
                (tmp / "a").write_bytes(image)
                out = subprocess.run([str(tmp / "t.exe"), str(tmp / "a"), str(tmp / "b"), self.PLUGIN, str(side), str(mode), str(fighter),
                                      str(times), "-" if disc is None else str(tmp / disc), *extra], capture_output=True, text=True, check=True)
                after = bytearray((tmp / "b").read_bytes())
                after[0x1DC9D0] = after[0x1D4EA2 + side * 0x1528] = 0
                return bytes(after), tuple(map(int, out.stdout.split()))

            sheet = int(bool(self.S.SHEET))
            for side in (0, 1):
                def clean(b):
                    b = bytearray(b)
                    b[0x1DC9D0] = b[0x1D4EA2 + side * 0x1528] = 0
                    return bytes(b)
                stock, want = clean(self.ram(side)), clean(self.patched(side))
                alone = self.ram(side)
                self.also(alone, side)
                alone = clean(alone)                                    # sem os golpes do EX2
                got = run(stock, side)
                self.assertEqual(got[1][:6], (1, 0, 0, 0, sheet, 0))
                self.assertEqual([hex(i) for i in range(len(want)) if got[0][i] != want[i]][:8], [])
                self.assertEqual(run(stock, side, times=2)[0], want)              # carregar de novo nao estraga
                self.assertEqual(run(want, side)[0], want)
                self.assertEqual(run(stock, side, mode=0), (stock, (0,) * 7))
                self.assertEqual(run(stock, side, fighter=5), (stock, (0,) * 7))
                self.assertEqual(run(stock, side, disc=None), (alone, (0, 0, 1, 0, 0, 0, 0)))
                for image in broken:
                    self.assertEqual(run(stock, side, disc=image, times=2)[1][:4], (0, 0, 0, 1), image)
                for image in ("table", "none") if tables else ():
                    self.assertEqual(run(stock, side, disc=image, times=2), (alone, (0, 0, 0, 1, 0, 0, 0)), image)
                base = 0x4E800 + P.SIDE_DELTA * side
                for at in (base + self.at["rec0"] + 40, base + self.at["sec6"] + 0xA0 + 32 * self.S.REC_FIRST + 4,
                           0x43004 + P.SIDE_DELTA * side, base + self.at["sec7"] + 4 * self.at["first"]):
                    other = bytearray(stock)
                    other[at] ^= 0x55
                    after, counts = run(bytes(other), side)
                    self.assertEqual(counts[:4], (0, 1, 0, 0))
                    self.assertEqual(after[0x43000 + P.SIDE_DELTA * side + 0x10], stock[0x43000 + P.SIDE_DELTA * side + 0x10])
                    self.assertFalse(any(after[(self.S.FREE & 0x1FFFFF) + P.SIDE_DELTA * side:][:64]))
                # folha de golpes
                after, counts = run(stock, side, extra=("list",))
                self.assertEqual(counts[5], 1)
                rows = self.read_list(after, counts[6])
                before = self.read_list(stock, P.u32(stock, (0x801B7CCC + 4 * self.S.FIGHTER_ID) & 0x1FFFFF))
                new = [r for r in self.LIST if r[0] == 0]                 # os especiais entram antes dos supers
                cut = next(k for k, r in enumerate(before) if r[0] == 1) if new else len(before)
                before = [next((r for r in self.RENAMED if r[2] == b[2]), b) for b in before]       # comando trocado, no mesmo lugar
                self.assertEqual(rows, before[:cut] + new + before[cut:] + self.LIST[len(new):])
                self.assertEqual(run(stock, side, disc=None, extra=("list",))[1][5], 0)

    @staticmethod
    def read_list(ram, p):
        rows, p = [], p & 0x1FFFFF
        while ram[p] != 0xFF:
            icons = list(ram[p + 1:p + 12])
            name = P.u32(ram, p + 12) & 0x1FFFFF
            rows.append((ram[p], icons[:icons.index(0xFF)], bytes(ram[name:ram.index(0, name)]).decode()))
            p += 16
        return rows

    def check_dead_rooms(self, tail, recs, section=9):
        """O fim do PAC (textura da terceira roupa) e as vagas da tabela de golpes que recebem poses."""
        pac, so = self.files["pac"], P.F.sections(self.files["pac"])
        self.assertEqual((tail[0] - P.PAC_BASE, tail[0] + tail[1] - P.PAC_BASE), (so[section], 0x3E200))
        used = set().union(*(P.H.used_indices(e)[0] for e in P.H.entry_table(pac[so[7]:so[8]]).values()))
        first = (recs[0] - P.PAC_BASE - so[6] - P.H.REC_OFF) // 32
        self.assertFalse(used & set(range(first, first + recs[1] // 32)))
        self.assertLessEqual(first + recs[1] // 32, self.S.REC_FIRST)

    # --- nivel 3: tres barras e os tres botoes juntos; senao o comando segue para o do lutador
    def check_level_3(self, state, mask, one, **free):
        go = ([("mode", 0x13)], state)
        for side in (0, 1):
            def stock(now):
                return ([("stock", now)], 0)
            self.assertEqual(self.decide(side, state, bar=0x96, now=mask, **free), go)
            self.assertEqual(self.decide(side, state, bar=0x96, now=mask, before=one, **free), go)       # um deles um quadro antes
            self.assertEqual(self.decide(side, state, bar=0x95, now=mask, **free), stock(mask))
            self.assertEqual(self.decide(side, state, bar=0x96, now=mask, air=3, **free), stock(mask))
            self.assertEqual(self.decide(side, None, bar=0x96, now=mask, **free), stock(mask))
            for some in (one, mask & ~one):
                self.assertEqual(self.decide(side, state, bar=0x96, now=some, **free), stock(some))
        self.check_cancels(state, bar=0x96, now=mask, **free)

    def check_cancels(self, state, **ready):
        def fires(**f):
            return self.decide(match=state, **{**ready, **f})[0] == [("mode", 0x13)]
        self.assertTrue(fires(mode=0x12, cancel=0xF))                                                # normal
        self.assertTrue(fires(mode=0x13, state=1 if state != 1 else 2, flags=0x4000 | ready.get("flags", 0), cancel=0x10))   # especial que acertou
        self.assertFalse(fires(mode=0x13, state=1 if state != 1 else 2, cancel=0x10))                # no vazio
        self.assertFalse(fires(mode=0x13, state=state, flags=0x4000 | ready.get("flags", 0), cancel=0x10))                   # nele mesmo
        self.assertFalse(fires(mode=0x1C))                                                           # apanhando


class PullumWind(Base, unittest.TestCase):
    S, PLUGIN, STATES = pullum_wind_recipe, "explusalpha.patch.pullum", {10}
    LIST = [(1, [0x13, 7, 7, 5, 0], "Kind Wind")]
    CHANGED = (0x335,)                                      # Drill Purrus

    def also(self, ram, side):
        R = pullum_patch_recipe
        files = {"ovl": self.files["ovl"], "pac": self.files["pac"]}
        files["ovl"] = [o + bytes(R.OVL_SIZE - len(o)) for o in files["ovl"]]
        sides, _at, _regions, pac = R.build(files)
        block, labels, rows = sides[side]
        ram[0x4E800 + P.SIDE_DELTA * side:0x4E800 + P.SIDE_DELTA * side + len(pac)] = pac
        for a, w in [(labels["phase"] + 4 * k, w) for k, w in enumerate(block)] + [(a, w) for a, w, _old in rows]:
            struct.pack_into("<I", ram, a & 0x1FFFFF, w)

    def test_the_super_needs_the_air_a_bar_and_a_free_ball(self):
        up, go = 0x10000 - 0x40, ([("mode", 0x13)], 10)
        for side in (0, 1):
            self.assertEqual(self.decide(side, 10, bar=0x32, air=3, y=up), go)
            for bad in ({"bar": 0x31}, {"air": 0}, {"y": up + 1}, {"y": 0}, {"balls": (1, 1)}):
                self.assertEqual(self.decide(side, 10, **{**dict(bar=0x32, air=3, y=up), **bad}), ([("stock", 0)], 0), bad)
        self.check_cancels(10, bar=0x32, air=3, y=up)

    def test_the_command_follows_the_side_she_is_really_on(self):
        for flags, now, seen in ((0, 0x2000, 0x2000), (4, 0x2000, 0x8000), (0x80, 0x8000, 0x2000), (0x84, 0x8000, 0x8000), (4, 0x4000, 0x4000)):
            calls, _state = self.decide(flags=flags, now=now)
            self.assertEqual(self.read, [(10, seen)])
            self.assertEqual(calls, [("stock", now)])               # os comandos dela veem a direcao de sempre

    def test_it_waits_for_the_wall_jump(self):
        up = 0x10000 - 0x80
        calls, _state = self.decide(match=10, bar=0x32, air=3, y=up, mode=0x13, state=6)
        self.assertEqual((calls, self.kept), ([("stock", 0)], 10))
        for side in (0, 1):
            d = P.SIDE_DELTA * side
            for kept in (10, 7):
                sim, log = ExeSim(), []
                lo = 0x43000 + d
                sim.load(0x80000000 + lo, self.patched(side)[lo:lo + 0xB800])
                sim.stubs[P.EXE["F_SETMODE"]] = lambda s: log.append(s.r[5]) or 0
                sim.poke(PLAYER + 0x1490, 4, kept)
                sim.r[4], sim.r[29], sim.r[31] = PLAYER, SP, END
                pc = self.sides[side]["labels"]["queued"]
                while pc not in (END, 0x80047060 + d):
                    pc = sim.step(pc)
                self.assertEqual((pc, log), (END, [0x13]) if kept == 10 else (0x80047060 + d, []))
                self.assertEqual(sim.rd(PLAYER + 0x1517, 1), 10 if kept == 10 else 0)


class Guile(Base, unittest.TestCase):
    S, PLUGIN, STATES = guile_patch_recipe, "explusalpha.patch.guile", {4, 6}
    ROUTINES = ("super",)
    RENAMED = [(1, [7, 7, 5, 0], "Opening Gambit")]
    LIST = [(1, [0x0C, 0x27, 0x0D, 0x1E, 5, 0], "Super Sonic Boom"), (1, [0x0C, 0x27, 0x0D, 0x1E, 5, 0, 0, 0, 0x28], "Sonic Boom Typhoon")]

    def test_the_level_3(self):
        self.check_level_3(4, 0x980, 0x100)

    def test_it_needs_the_second_ball_of_the_side(self):
        for flags in (0, 1):
            ready = dict(bar=0x96, now=0x980, flags=flags)
            self.assertEqual(self.decide(match=4, balls=(1, 0), **ready)[1], 4)         # com um Sonic Boom na tela, sai
            self.assertEqual(self.decide(match=4, balls=(0, 1), **ready), ([("stock", 0x980)], 0))
            self.assertEqual(self.decide(match=(4, 6), balls=(1, 0), **{**ready, "now": 0x100})[1], 6)
            self.assertEqual(self.decide(match=(4, 6), balls=(0, 1), **ready), ([("stock", 0x980)], 0))

    def test_the_super_and_the_level_3_share_the_command(self):
        for side in (0, 1):
            def state(now, bar, **f):
                return self.decide(side, (4, 6), now=now, bar=bar, **f)[1]
            self.assertEqual([state(0x980, bar) for bar in (0x96, 0x95, 0x32, 0x31)], [4, 6, 6, 0])
            self.assertEqual([state(now, 0x96) for now in (0x100, 0x900, 0x80)], [6, 6, 6])
            self.assertEqual(state(0x980, 0x96, air=3), 0)
        self.check_cancels(6, bar=0x32, now=0x100)

    def test_opening_gambit_reads_the_new_command(self):
        """O teste original do jogo, com o leitor de comando de verdade no lugar do comando de carga."""
        for side in (0, 1):
            d, ram = P.SIDE_DELTA * side, self.patched(side)
            lo, sim, tables = 0x43000 + d, ExeSim(), {}
            sim.load(0x80000000 + lo, ram[lo:lo + 0xB800])
            sim.stubs[P.EXE["F_MATCH"]] = lambda s: tables.setdefault(s.rd(s.r[29] + 0x10, 4), (s.r[5] - PLAYER, s.r[6])) and 0
            sim.r[4], sim.r[16], sim.r[17] = PLAYER, 0, 0
            sim.run(0x8004485C + d)
            self.assertEqual(tables[3], (0x134C, self.sides[side]["labels"]["GAMBIT_NEW"]))
            self.assertEqual({tables[k][1] - d for k in (0, 1, 2, 5)}, {0x80043060, 0x8004306C, 0x80043078, 0x800430A4})    # os outros, iguais
            at = tables[3][1]
            halves = [sim.rd(at + 2 * k, 2) for k in range(9)]
            self.assertEqual(halves[1:], [6, 0x4000, 0x6000, 0x2000, 0x4000, 0x6000, 0x2000, 0x980])
            self.assertEqual(P.READERS + 4 * halves[0], PLAYER + P.PLAYER_STEP * side + self.S.READER_FIELD)

    # --- a bola do super
    BALL = BALLS + 0x10C4

    def ball(self, side=0):
        sim, lo, log = ExeSim(), 0x43000 + P.SIDE_DELTA * side, []
        sim.load(0x80000000 + lo, self.patched(side)[lo:lo + 0xB800])
        for name in ("B_STOP", "B_VEL", "B_MOVE", "B_HOMING", "B_NOTIFY"):
            sim.stubs[self.S.B.SYMS[name]] = lambda s, name=name: log.append(name) or 0
        sim.stubs[P.EXE["F_VOICE"]] = lambda s: log.append(("fala", s.r[4], s.r[5], s.r[6])) or 0
        sim.stubs[self.S.B.SYMS["B_EFFECT"]] = lambda s: log.append("explosao") or 0
        sim.stubs[P.EXE["SQRT"]] = lambda s: int(s.r[4] ** 0.5)
        sim.stubs[P.EXE["ATAN"]] = lambda s: 0x800
        sim.stubs[0x8019C0B8] = lambda s: round(4096 * math.sin(s32(s.r[4]) * math.pi / 2048)) & 0xFFFFFFFF
        sim.stubs[0x8019C184] = lambda s: round(4096 * math.cos(s32(s.r[4]) * math.pi / 2048)) & 0xFFFFFFFF
        sim.stubs[P.EXE["ADDPRIM"]] = lambda s: log.append(("desenho", s.r[5])) or 0
        for offset, size, value in ((0, 1, 2), (2, 1, 4), (0x68, 4, OTHER), (0x70, 2, side), (0x10B4, 4, PLAYER), (0x10BF, 1, 1), (0x4A, 2, 0x400)):
            sim.poke(self.BALL + offset, size, value)
        for offset, size, value in ((2, 1, 9), (0x16, 2, 0), (0x3D8, 2, 500), (0x3E0, 2, 0), (0x70, 2, side), (0x1512, 1, 0x13)):
            sim.poke(PLAYER + offset, size, value)
        sim.poke(0x801D3518, 2, 0x1000)
        return sim, log

    def tick(self, sim, side=0):
        sim.r[4], sim.r[16], sim.r[17] = self.BALL, 0x1234, 0x5678
        sim.run(self.sides[side]["labels"]["ball"])
        self.assertEqual((sim.r[16], sim.r[17], sim.r[29]), (0x1234, 0x5678, SP))

    def field(self, sim, offset, size=1):
        return sim.rd(self.BALL + offset, size)

    def test_the_ball_leaves_his_hand_and_hits_five_times_like_ryus(self):
        for side in (0, 1):
            sim, log = self.ball(side)
            for _ in range(self.S.B.HOLD - 1):
                self.tick(sim, side)
                self.assertEqual((self.field(sim, 4), self.field(sim, 0x10C1)), (1, 0))
            self.tick(sim, side)
            self.assertEqual((self.field(sim, 5), self.field(sim, 0x10C1), self.field(sim, 0x40, 4)), (1, 7, 0x1A0))
            self.assertEqual((self.field(sim, 0x12, 2), self.field(sim, 0x16, 2)), (500 - 0xE0, 0x10000 - 0x130))
            self.assertIn(("fala", 9, side, 17), log)
            first = self.sides[side]["recs"][0][9]
            for hit in range(5):
                self.assertEqual((self.field(sim, 0x72), self.field(sim, 0xA, 2)), (first + hit, 5 - hit))
                for offset, value in ((4, 3 if hit % 2 else 2), (5, 0), (0x10C1, 5)):          # acerto no corpo ou choque entre magias
                    sim.poke(self.BALL + offset, 1, value)
                waited = 0
                while self.field(sim, 4) in (2, 3):
                    self.tick(sim, side)
                    waited += 1
                self.assertEqual((waited, self.field(sim, 4), self.field(sim, 0x10C1) & 2), (4, 1, 2) if hit < 4 else (1, 5, 0))
            self.assertEqual(log.count("explosao"), 1)
            frames = 0
            while self.field(sim, 0):
                self.tick(sim, side)
                frames += 1
            self.assertEqual(frames, self.S.B.FADE + 1)

    def test_the_ball_waits_during_the_flash_and_dies_if_he_is_hit_first(self):
        sim, log = self.ball()
        sim.poke(self.S.B.SYMS["B_FLASH"], 1, 0x20)
        self.tick(sim)
        self.assertEqual((self.field(sim, 4), log), (0, []))
        sim.poke(self.S.B.SYMS["B_FLASH"], 1, 0)
        sim.poke(PLAYER + 0x1512, 1, 0x1C)
        self.tick(sim)
        self.tick(sim)
        self.assertEqual(self.field(sim, 0), 0)
        self.assertNotIn(("fala", 9, 0, 17), log)

    def test_the_drawing_stays_inside_the_object(self):
        B = self.S.B
        for side in (0, 1):
            for buffer in (0, 1):
                sim, log = self.ball(side)
                for k, w in enumerate((0x1000, 0, 0x1000, 0, 0x1000, 0, 0, 0x1000)):
                    sim.poke(B.SYMS["B_CAMERA"] + 4 * k, 4, w)
                sim.poke(B.SYMS["B_BUFFER"], 4, buffer)
                sim.poke(B.SYMS["B_OT"], 4, 0x80100000)
                for _ in range(B.HOLD + 20):
                    self.tick(sim, side)
                sim.watch, sim.events = (self.BALL, self.BALL + 0x10C4), []
                log.clear()
                self.tick(sim, side)
                drawn = [e[1] for e in log if e[0] == "desenho"]
                first = self.BALL + B.PRIMS + buffer * B.PRIM_BYTES
                self.assertEqual(drawn, [first + 40 * k for k in range(2 * len(B.SHADES))])
                self.assertLess(B.PRIMS + 2 * B.PRIM_BYTES, 0x10B4)
                self.assertTrue(all(o < B.PRIMS or first <= self.BALL + o < first + B.PRIM_BYTES or o >= 0x10B4 for _s, o, _n, _v in sim.events))
                for k, prim in enumerate(drawn):
                    c = B.SHADES[k // 2]
                    self.assertEqual(sim.rd(prim + 4, 4), 0x2E000000 | c * 0x10101)
                    self.assertEqual([sim.rd(prim + o, 4) & 0xFFFF for o in (0xC, 0x14, 0x1C, 0x24)],
                                     [v + (128 * side << 8) for v in (0x4080, 0x40BF, 0x7F80, 0x7FBF)])
                    self.assertEqual((sim.rd(prim + 0xE, 2), sim.rd(prim + 0x16, 2)), ((65 + 128 * side) << 6 | 53, 0x2D))
                    x, y = zip(*((s16(sim.rd(prim + o, 2)), s16(sim.rd(prim + o + 2, 2))) for o in (8, 0x10, 0x18, 0x20)))
                    self.assertEqual((x[0] - x[1], x[0], x[1]), (256, x[2], x[3]))             # 256 de comprido, a ponta para a frente
                    self.assertEqual((y[0] + y[2]) // 2, -0x130 - 0x20)
                pairs = [[s16(sim.rd(p + 0x1A, 2)) - s16(sim.rd(p + 0xA, 2)) for p in drawn[k:k + 2]] for k in range(0, len(drawn), 2)]
                self.assertTrue(all(abs(math.hypot(a, b) - 256) < 4 for a, b in pairs))           # cruzadas a 90 graus

    def test_the_super_costs_one_bar_and_marks_its_own_ball(self):
        """A rotina do Typhoon tira duas barras a mais; a do super as devolve, e so a bola recem-criada recebe a marca."""
        for side in (0, 1):
            d, lo = P.SIDE_DELTA * side, 0x43000 + P.SIDE_DELTA * side
            for owner, stage, mark in ((PLAYER, 0, 1), (PLAYER, 1, 0), (OTHER, 0, 0)):
                sim, slot = ExeSim(), 0x801E021C + 0x2188 * side
                sim.load(0x80000000 + lo, self.patched(side)[lo:lo + 0xB800])
                sim.stubs[self.sides[side]["labels"]["move"]] = lambda s: s.poke(PLAYER + 0x1515, 1, 0) or 0
                for a, n, v in ((PLAYER + 0x70, 2, side), (PLAYER + 0x1515, 1, 0x64), (slot + 0x10B4, 4, owner), (slot + 4, 1, stage)):
                    sim.poke(a, n, v)
                sim.r[4] = PLAYER
                sim.run(self.sides[side]["labels"]["super"])
                self.assertEqual((sim.rd(PLAYER + 0x1515, 1), sim.rd(slot + 0x10BF, 1)), (0x64, mark))

    def test_the_super_keeps_the_color_of_a_one_bar_flash(self):
        """O Typhoon grava 3 (vermelho) na conta que da a cor do clarao; no super ela volta ao que era, e o clarao soma 1: azul."""
        for side in (0, 1):
            lo = 0x43000 + P.SIDE_DELTA * side
            for before, written, after in ((0, 3, 0), (1, 3, 1), (1, 0, 0), (1, 1, 1)):       # 0: a rotina terminou e o jogo zerou a conta
                sim = ExeSim()
                sim.load(0x80000000 + lo, self.patched(side)[lo:lo + 0xB800])
                sim.stubs[self.sides[side]["labels"]["move"]] = lambda s: s.poke(PLAYER + 0x1516, 1, written) or 0      # noqa: B023
                sim.poke(PLAYER + 0x70, 2, side)
                sim.poke(PLAYER + 0x1516, 1, before)
                sim.r[4] = PLAYER
                sim.run(self.sides[side]["labels"]["super"])
                self.assertEqual(sim.rd(PLAYER + 0x1516, 1), after, (before, written))

    def test_the_super_starts_as_fast_as_ryus(self):
        """Com a rotina do Typhoon de verdade: o clarao 3 quadros depois do comeco, a bola no 6 e nenhum quadro da animacao pulado."""
        for side in (0, 1):
            lo, sim, log, seen = 0x43000 + P.SIDE_DELTA * side, ExeSim(), [], []
            sim.load(0x80000000 + lo, self.patched(side)[lo:lo + 0xB800])
            for address in P.EXE.values():
                sim.stubs[address] = lambda s: 0
            for name, label in (("F_EFFECT", "clarao"), ("F_BALL", "bola")):
                sim.stubs[P.EXE[name]] = lambda s, label=label: log.append((label, tick, s.rd(PLAYER + 0x1DA, 2))) or 0

            def advance(s):
                seen.append(s.rd(PLAYER + 0x1DA, 2) + 1)
                s.poke(PLAYER + 0x1DA, 2, seen[-1])
                return 0
            sim.stubs[P.EXE["F_ADV"]] = advance
            for a, n, v in ((0x70, 2, side), (0x1515, 1, 0x32), (0x68, 4, OTHER), (0x1512, 1, 0x13)):
                sim.poke(PLAYER + a, n, v)
            for tick in range(10):
                sim.r[4] = PLAYER
                sim.run(self.sides[side]["labels"]["super"])
                if not tick:
                    self.assertEqual((sim.rd(PLAYER + 0x151A, 1), sim.rd(PLAYER + 0x151C, 1)), (7, 7))
            self.assertEqual(log, [("clarao", 3, 9), ("bola", 6, 12)])
            self.assertEqual(seen, list(range(1, len(seen) + 1)))
            self.assertEqual(sim.rd(PLAYER + 0x1515, 1), 0x32)

    def test_the_hit_records_are_ryus(self):
        pac = P.load_files(ryu_patch_recipe)["pac"]
        at = P.F.sections(pac)[6] + P.H.REC_OFF
        slots, data = self.sides[0]["recs"]
        for k in range(5):
            i = list(slots).index(9 + k)
            self.assertEqual(data[32 * i:32 * i + 32], pac[at + 32 * (29 + k):][:32], k)


class Ryu(Base, unittest.TestCase):
    S, PLUGIN = ryu_patch_recipe, "explusalpha.patch.ryu"
    LIST = [(1, [7, 7, 5, 0, 0, 0, 0x28], "Shin-Shoryu-Ken")]
    CHANGED = (*range(0x331, 0x337), 0x338)                 # poses do Evil Ryu, que o Ryu nao usa

    def test_the_level_3(self):
        self.check_level_3(9, 0x980, 0x100)

    def test_the_new_routines_take_the_places_only_evil_ryu_reaches(self):
        for side in (0, 1):
            before, after, d = self.ram(side), self.patched(side), P.SIDE_DELTA * side
            for table, count, slot, label in ((0x800433C4, 9, 9, "shin"), (0x80043408, 2, 2, "scene")):
                at = (table + d) & 0x1FFFFF
                self.assertEqual(before[at:at + 4 * count], after[at:at + 4 * count])
                self.assertEqual(P.u32(after, at + 4 * slot), self.sides[side]["labels"][label])

    def test_the_poses_outside_the_free_room_stay_in_dead_places(self):
        pac, so = self.files["pac"], P.F.sections(self.files["pac"])
        bank, dead = so[0], self.CHANGED
        tail, (poses, poses_n, _), recs = self.S.ROOMS
        self.check_dead_rooms(tail, recs)
        alive = {bank + P.u32(pac, bank + P.u32(pac, bank + 4 * (i - 0x300)) + 12 + 8 * k)
                 for i in range(0x300, 0x339) if i not in dead
                 for k in range(struct.unpack_from("<H", pac, bank + P.u32(pac, bank + 4 * (i - 0x300)))[0] + 1)}
        self.assertFalse([p for p in alive if poses - P.PAC_BASE - 0x4F < p < poses + poses_n - P.PAC_BASE])


class CJack(Base, unittest.TestCase):
    S, PLUGIN, STATES = cjack_patch_recipe, "explusalpha.patch.cjack", {10, 12}
    LIST = [(1, [7, 7, 5, 0], "Grand Slam Crusher"), (1, [7, 7, 5, 0, 0, 0, 0x28], "Home Run King")]

    def test_the_level_3(self):
        self.check_level_3(12, 0x980, 0x100)

    def test_the_super_and_the_level_3_share_the_command(self):
        def state(now, bar, **f):
            return self.decide(side, (10, 12), now=now, bar=bar, **f)[1]
        for side in (0, 1):
            self.assertEqual([state(0x980, bar) for bar in (0x96, 0x95, 0x32, 0x31)], [12, 10, 10, 0])
            self.assertEqual([state(now, 0x96) for now in (0x100, 0x900, 0x80)], [10, 10, 10])
            self.assertEqual(state(0x980, 0x96, air=3), 0)
        self.check_cancels(10, bar=0x32, now=0x100)

    def test_the_poses_outside_the_free_room_stay_in_dead_places(self):
        self.check_dead_rooms(*self.S.ROOMS)

    def test_the_swing_comes_alone_at_the_same_frame(self):
        """Sem jogo de tempo: apertar soco durante a espera (estado 3) nao muda nada."""
        for side in (0, 1):
            for pressed in (0, 1):
                lo, sim = 0x43000 + P.SIDE_DELTA * side, ExeSim()
                sim.load(0x80000000 + lo, self.patched(side)[lo:lo + 0xB800])
                sim.stubs[P.EXE["F_ADV"]] = lambda s: 0
                for offset, size, value in ((5, 1, 3), (0x1DA, 2, 0x10), (0x1470, 4, pressed), (0x13A0, 4, 0)):
                    sim.poke(PLAYER + offset, size, value)
                frames = 0
                while sim.rd(PLAYER + 5, 1) == 3 and frames < 60:
                    sim.r[4] = PLAYER
                    sim.run(self.sides[side]["labels"]["king"])
                    frames += 1
                self.assertEqual((sim.rd(PLAYER + 5, 1), frames), (10, self.S.SWING))



class Allen(Base, unittest.TestCase):
    S, PLUGIN, STATES, ROUTINES = allen_patch_recipe, "explusalpha.patch.allen", {9}, ("fist",)
    LIST = [(1, [6, 6, 5, 0, 0, 0, 0x28], "Final Justice Fist")]
    PUNCHES = 0x980

    def test_the_level_3(self):
        self.check_level_3(9, self.PUNCHES, 0x800)

    def test_the_animations_read_back_as_the_ex2_ones(self):
        """As poses sao as do Justice Fist; as outras animacoes dele nao mudam, nem a que saiu do lugar."""
        stock = {a["id"]: a for a in P.F.decode_anims(self.files["pac"])}
        for side in (0, 1):
            ram, d = self.patched(side), P.SIDE_DELTA * side
            bank = 0x4E800 + d + self.at["bank"]
            at = [P.u32(ram, bank + 4 * k) for k in range(0x21)]
            self.assertEqual((at[0x1F], at[0x20]), (at[0x09], 0x08000000))
            rec = bank + at[0] - (1 << 32)
            self.assertEqual(bytes(ram[rec:rec + self.at["rec0_size"]]), self.files["pac"][self.at["rec0"]:self.at["rec0"] + self.at["rec0_size"]])
            for k in range(1, 0x1F):
                self.assertEqual(at[k], P.u32(self.files["pac"], self.at["bank"] + 4 * k))
            self.assertEqual(stock[0x309]["same"], 0x307)

    def test_the_hit_is_the_justice_fist_one_stronger_and_still_knocks_fireballs_away(self):
        ram, pac = self.patched(0), 0x4E800
        recs = pac + self.at["sec6"] + P.H.REC_OFF
        old, new = (bytes(ram[recs + 32 * r:recs + 32 * r + 32]) for r in (27, self.S.REC_FIRST))
        self.assertEqual({k for k in range(32) if old[k] != new[k]}, set(self.S.RECORDS[0][1]))
        flags = struct.unpack_from("<H", new, 12)[0]
        self.assertEqual(flags & 0x1005, 0x1005)                    # rebate magia, tira vida na defesa, fim de luta de nivel 3
        self.assertGreater(new[3] >> 4, old[3] >> 4)
        sec7 = pac + self.at["sec7"]
        entry = sec7 + P.u32(ram, sec7 + 4 * self.S.ANIM) - (1 << 32)
        got, justice = bytes(ram[entry:entry + 19]), P.H.entry_table(self.files["pac"][self.at["sec7"]:])[self.S.JUSTICE]
        self.assertEqual((got[0], got[3:9]), (self.S.REC_FIRST, justice[3:9]))
        self.assertEqual(got[13:], bytes([13, 18, 3, 255, 255, 255]))
        self.assertGreater(13 + 18, justice[16] + justice[17])      # vale por mais quadros

    def play(self, side, held, ticks=420, cpu=False, bar=0x96):
        """A rotina quadro a quadro, com a animacao do jogo resumida no contador de quadros. `held(t)`: os tres socos seguros?"""
        S, sim, ram, d, log = self.S, ExeSim(), self.patched(side), P.SIDE_DELTA * side, []
        sim.load(0x80043000 + d, ram[0x43000 + d:0x4E800 + d])
        f, other = PLAYER + P.PLAYER_STEP * side, PLAYER + P.PLAYER_STEP * (1 - side)
        self.turns = 0

        def turn(_s):
            self.turns += 1
            return 0
        sim.stubs[P.EXE["F_TURN"]] = turn
        for name in ("F_ZERO", "F_POS"):
            sim.stubs[P.EXE[name]] = lambda s: 0
        sim.stubs[P.EXE["F_VOICE"]] = lambda s: log.append(("voice", s.r[6])) or 0
        for name in ("F_STEP", "F_STOP", "F_SPEED"):
            sim.stubs[S.SYMS[name]] = lambda s: 0
        sim.stubs[P.EXE["F_ADV"]] = lambda s: s.poke(f + 0x1DA, 2, s16(s.rd(f + 0x1DA, 2)) + 1 & 0xFFFF) or 0
        sim.stubs[P.EXE["F_SETANIM"]] = lambda s: log.append(("anim", s.r[5])) or s.poke(f + 0x1DA, 2, 0xFFFF) or 0
        sim.stubs[P.EXE["F_EFFECT"]] = lambda s: log.append(("flash", s.rd(f + 0x1516, 1))) or 0x80100000
        sim.stubs[S.OVL_SYMS["PUNCH"] + d] = lambda s: log.append(("punch", s.rd(f + 0x1518, 1))) or 0
        for a, n, v in ((f + 0x68, 4, other), (f + 0x70, 2, side | (2 if cpu else 0)), (f + 0x1515, 1, bar), (f + 5, 1, 0), (0x801D39C4, 2, 1)):
            sim.poke(a, n, v)
        frames = []
        for t in range(ticks):
            sim.poke(f + 0x1500, 2, self.PUNCHES if held(t) else 0x800)
            sim.r[4], sim.r[16] = f, 0x1234
            sim.run(self.sides[side]["labels"]["fist"])
            self.assertEqual((sim.r[16], sim.r[29]), (0x1234, SP))
            frames.append((sim.rd(f + 5, 1), s16(sim.rd(f + 0x1DA, 2))))
            if log[-1][0] == "punch":
                break
        self.speed = (sim.rd(f + 0x40, 4), s32(sim.rd(f + 0x44, 4)))
        self.bar = sim.rd(f + 0x1515, 1)
        return frames, log

    def test_without_holding_it_comes_out_like_the_justice_fist(self):
        for side in (0, 1):
            frames, log = self.play(side, lambda t: False)
            self.assertEqual(frames[:11], [(1, k) for k in range(11)])
            self.assertEqual(frames[11], (2, 11))
            self.assertEqual(log, [("anim", self.S.ANIM), ("flash", 3), ("voice", 1), ("voice", 16), ("punch", 2)])
            self.assertEqual(self.speed, (0x400, -0x34))            # a saida do Justice Fist forte
            self.assertEqual(self.bar, 0x32)                        # o clarao gasta a terceira

    def test_holding_waits_for_the_player_up_to_five_seconds(self):
        for side in (0, 1):
            for release in (30, 150, 290):
                frames, log = self.play(side, lambda t: t < release)
                wait = [k for k, (step, _f) in enumerate(frames) if step == 3]
                self.assertEqual((wait[0], wait[-1]), (3, release - 1))
                self.assertEqual({f for s, f in frames if s == 3}, {2})             # parado no quadro 3 do Model View, com os dois pes no chao
                self.assertEqual(self.turns, 1)                                         # so vira no comeco do golpe
                self.assertEqual(frames[release:release + 9], [*((1, k) for k in range(3, 11)), (2, 11)])      # o resto do golpe, sem pular quadro
                self.assertEqual(log.count(("flash", 3)), 1)
            frames, _log = self.play(side, lambda t: True)
            self.assertEqual(sum(s == 3 for s, _f in frames), self.S.HOLD_MAX)
            self.assertEqual(frames[3 + self.S.HOLD_MAX], (1, 3))

    def test_the_computer_does_not_wait(self):
        frames, _log = self.play(0, lambda t: True, cpu=True)
        self.assertNotIn(3, {s for s, _f in frames})

    def test_plugin_writes_what_the_recipe_says(self):
        """Sem o disco do EX2, que ele nao usa; no mais, as mesmas guardas dos outros."""
        if not shutil.which("gcc"):
            self.skipTest("sem gcc")
        root = PROJECT.parent / ".tmp" / "claude"
        with tempfile.TemporaryDirectory(dir=str(root) if root.is_dir() else None) as tmp:
            tmp = Path(tmp)
            subprocess.run(["gcc", "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror", "-I", str(PROJECT.parent / "psxrecomp/runtime/include"),
                            str(HERE / "test_ex2_patch.c"), str(PROJECT / "extra_mods/extra_characters/ex2/ex2_fighter.c"),
                            "-o", str(tmp / "t.exe"), "-lm"], check=True)

            def run(image, side, mode=1, fighter=self.S.FIGHTER_ID, times=1, extra=()):
                (tmp / "a").write_bytes(image)
                out = subprocess.run([str(tmp / "t.exe"), str(tmp / "a"), str(tmp / "b"), self.PLUGIN, str(side), str(mode), str(fighter),
                                      str(times), "-", *extra], capture_output=True, text=True, check=True)
                after = bytearray((tmp / "b").read_bytes())
                after[0x1DC9D0] = after[0x1D4EA2 + side * 0x1528] = 0
                return bytes(after), tuple(map(int, out.stdout.split()))

            for side in (0, 1):
                def clean(b):
                    b = bytearray(b)
                    b[0x1DC9D0] = b[0x1D4EA2 + side * 0x1528] = 0
                    return bytes(b)
                stock, want = clean(self.ram(side)), clean(self.patched(side))
                got = run(stock, side)
                self.assertEqual(got[1][:6], (1, 0, 0, 0, 0, 0))
                self.assertEqual([hex(i) for i in range(len(want)) if got[0][i] != want[i]][:8], [])
                self.assertEqual(run(stock, side, times=2)[0], want)
                self.assertEqual(run(want, side)[0], want)
                self.assertEqual(run(stock, side, mode=0), (stock, (0,) * 7))
                self.assertEqual(run(stock, side, fighter=5), (stock, (0,) * 7))
                base = 0x4E800 + P.SIDE_DELTA * side
                for at in (base + self.at["rec0"] + 40, base + self.at["sec6"] + 0xA0 + 32 * self.S.REC_FIRST + 4,
                           0x43004 + P.SIDE_DELTA * side, base + self.at["sec7"] + 4 * self.at["first"]):
                    other = bytearray(stock)
                    other[at] ^= 0x55
                    self.assertEqual(run(bytes(other), side), (bytes(other), (0, 1, 0, 0, 0, 0, 0)))
                after, counts = run(stock, side, extra=("list",))
                self.assertEqual(counts[5], 1)
                before = self.read_list(stock, P.u32(stock, (0x801B7CCC + 4 * self.S.FIGHTER_ID) & 0x1FFFFF))
                self.assertEqual(self.read_list(after, counts[6]), before + self.LIST)


class Zangief(Base, unittest.TestCase):
    S, PLUGIN, STATES = zangief_patch_recipe, "explusalpha.patch.zangief", {9, 10}
    ROUTINES = ("daikaku",)
    LIST = [(0, [3, 0, 5, 2, 1], "Daikaku"), (1, [6, 6, 5, 1], "Aerial Russian Slam")]
    MP, LK = 0x100, 0x400

    def test_the_command_is_medium_punch_and_light_kick_together(self):
        both, go = self.MP | self.LK, ([("mode", 0x13)], 9)
        for side in (0, 1):
            self.assertEqual(self.decide(side, now=both), go)
            self.assertEqual(self.decide(side, now=both | 0x4000), go)                              # agachado
            for one in (self.MP, self.LK):                                                          # um deles um quadro antes
                self.assertEqual(self.decide(side, now=both, before=one), go)
                self.assertEqual(self.decide(side, now=both, before=one, older=one), ([("stock", both)], 0))
                self.assertEqual(self.decide(side, now=one), ([("stock", one)], 0))
            self.assertEqual(self.decide(side, now=both, before=both, older=both), ([("stock", both)], 0))       # seguros
            for more in (0x800, 0x80, 0x200, 0x40):                                                 # Lariat e Guard Break
                self.assertEqual(self.decide(side, now=both | more), ([("stock", both | more)], 0))
            self.assertEqual(self.decide(side, now=both, air=3), ([("stock", both)], 0))
            self.assertEqual(self.decide(side, now=both, flags=2), ([("stock", both)], 0))          # o computador

    def test_the_slam_needs_the_ground_and_a_bar(self):
        for side in (0, 1):
            self.assertEqual(self.decide(side, 10, bar=0x32), ([("mode", 0x13)], 10))
            self.assertEqual(self.decide(side, 10, bar=0x32, now=self.MP | self.LK)[1], 10)            # antes da Daikaku
            for bad in ({"bar": 0x31}, {"air": 3}):
                self.assertEqual(self.decide(side, 10, **{"bar": 0x32, **bad}), ([("stock", 0)], 0), bad)
        self.check_cancels(10, bar=0x32)

    def test_the_slam_scene_is_a_new_number(self):
        for side in (0, 1):
            d, ram = P.SIDE_DELTA * side, self.patched(side)
            lo = 0x43000 + d
            for scene in range(16):
                sim = ExeSim()
                sim.load(0x80000000 + lo, ram[lo:lo + 0xB800])
                sim.poke(PLAYER + 0x1517, 1, scene)
                sim.r[4], sim.r[29], sim.r[31] = PLAYER, SP, END
                pc, old, new = P.u32(ram, lo + 12), 0x800459D4 + d, self.sides[side]["labels"]["scene"]
                while pc not in (old, new):
                    pc = sim.step(pc)
                self.assertEqual(pc == new, scene == self.S.SCENE, scene)

    def test_the_slam_only_grabs_who_is_in_the_air(self):
        for side in (0, 1):
            lo = 0x43000 + P.SIDE_DELTA * side
            for posture, frame, reach, grabs in ((3, 4, 1, 1), (3, 0x17, 1, 1), (0, 10, 1, 0), (1, 10, 1, 0), (3, 3, 1, 0), (3, 0x18, 1, 0), (3, 10, 0, 0)):
                sim, log = ExeSim(), []
                sim.load(0x80000000 + lo, self.patched(side)[lo:lo + 0xB800])
                for name in ("F_FACE", "F_ADV", "F_INTEG", "F_CLAMP", "F_LANDBONE"):
                    sim.stubs[P.EXE[name]] = lambda s: 0
                sim.stubs[P.EXE["F_REACH"]] = lambda s: log.append((s.r[5], s.r[6], s.r[7])) or reach
                sim.stubs[P.EXE["F_SETMODE"]] = lambda s: log.append((s.r[4], s.r[5])) or 0
                sim.poke(PLAYER + 0x68, 4, OTHER)
                sim.poke(PLAYER + 5, 1, 2)
                sim.poke(PLAYER + 0x1DA, 2, frame)
                sim.poke(OTHER + 0x1513, 1, posture)
                sim.r[4] = PLAYER
                sim.run(self.sides[side]["labels"]["slam"])
                self.assertEqual(log, ([(0x140, 0x88, 0x88)] if frame >= 4 else []) + ([(PLAYER, 0x19), (OTHER, 0x1D)] if grabs else []))
                self.assertEqual(sim.rd(PLAYER + 0x1517, 1), self.S.SCENE if grabs else 0)

    def test_it_cancels_what_his_specials_cancel(self):
        def fires(**f):
            return self.decide(now=self.MP | self.LK, **f)[0] == [("mode", 0x13)]
        for mode in range(0x20):
            sim = ExeSim()
            sim.load(0x8015D718, self.exe[0x800 + 0x8015D718 - EXE_LOAD:0x800 + 0x8015D8F0 - EXE_LOAD])
            sim.poke(PLAYER + 0x1512, 1, mode)
            sim.poke(PLAYER + 0x1521, 1, 0x80)
            sim.poke(PLAYER + 0x1517, 1, 1)
            sim.r[4], sim.r[5], sim.r[6] = PLAYER, 6, 9
            self.assertEqual(fires(mode=mode, cancel=0x80, state=1), bool(sim.run(0x8015D718)), hex(mode))
        self.assertFalse(fires(mode=0x13, state=9))                                                 # nele mesmo
        self.assertTrue(fires(mode=0x13, state=9, used=1))                                          # depois de defender, sim
        self.assertFalse(fires(mode=0x1C, state=9, used=1))
        self.assertFalse(fires(mode=0x1C))                                                          # apanhando

    def test_the_hit_record_touches_nobody_and_he_is_free_after_a_parry(self):
        for side in (0, 1):
            _slots, rec = self.sides[side]["recs"]
            rec = rec[-32:]                                         # o ultimo: os outros sao do Slam
            flags = struct.unpack_from("<H", rec, 0xC)[0]
            self.assertEqual(flags & 0x1080, 0x80)
            self.assertEqual(rec[4] & 0xF, self.S.BLIND)
            lo, sim, log = 0x43000 + P.SIDE_DELTA * side, ExeSim(), []
            sim.load(0x80000000 + lo, self.patched(side)[lo:lo + 0xB800])
            for name in ("F_TURN", "F_ZERO", "F_SETANIM", "F_POS", "F_VOICE", "F_ADV", "F_POSTURE"):
                sim.stubs[P.EXE[name]] = lambda s, name=name: log.append((name, s.r[5])) or 0
            for a, v in ((0x1F800000, 0x1234), (0x1F800008, 0x0042)):
                sim.poke(a, 2, v)
            sim.poke(PLAYER + 0x1519, 1, 0xFF)
            sim.poke(PLAYER + 0x70, 2, 0x18)
            for frame, done in enumerate((0, 0, 1)):
                sim.poke(PLAYER + 0x1D5, 1, done)
                sim.r[4] = PLAYER
                sim.run(self.sides[side]["labels"]["daikaku"])
                self.assertEqual([n for n, _a in log].count("F_POSTURE"), done)
                if not frame:
                    self.assertEqual([n for n, _a in log], ["F_TURN", "F_ZERO", "F_SETANIM", "F_POS", "F_VOICE"])
                    self.assertEqual(dict(log)["F_SETANIM"], 0x331)
                    self.assertEqual([sim.rd(PLAYER + o, 2) for o in (0x12, 0x1A)], [0x1234, 0x42])
                    self.assertEqual((sim.rd(PLAYER + 0x1519, 1), sim.rd(PLAYER + 0x70, 2) & 0x18), (self.S.BLIND, 0))
            for used, step, want in ((0, 1, ["F_ADV"]), (1, 1, ["F_POSTURE"]), (1, 0, ["F_POSTURE"])):       # 1: defendeu
                sim.poke(PLAYER + 5, 1, step)
                log.clear()
                sim.poke(PLAYER + 0x1D5, 1, 0)
                sim.poke(PLAYER + self.S.USED, 1, used)
                sim.r[4] = PLAYER
                sim.run(self.sides[side]["labels"]["daikaku"])
                self.assertEqual([n for n, _a in log], want)


if __name__ == "__main__":
    unittest.main()
