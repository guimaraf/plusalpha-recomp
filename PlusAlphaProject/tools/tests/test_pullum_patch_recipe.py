"""Patch da Pullum (tools/pullum_patch_recipe.py e extra_mods/character_patches): as rotinas novas no simulador, com a permissao
real do executavel, e o plugin em C comparado byte a byte com a receita. Precisa de disc-a; a parte em C, de gcc."""
import shutil
import struct
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
sys.path[:0] = [str(HERE.parent), str(HERE)]

import pullum_patch_recipe as R  # noqa: E402
from mips_sim import END, Sim, s32  # noqa: E402


class PermissionSim(Sim):
    def alu(self, pc):
        w = self.fetch(pc)
        if w >> 26 == 0 and w & 63 == 7:                        # srav (a permissao do executavel)
            self.r[(w >> 11) & 31] = (s32(self.r[(w >> 16) & 31]) >> (self.r[(w >> 21) & 31] & 31)) & 0xFFFFFFFF
            return None
        return super().alu(pc)


PLAYER, SP = 0x801D4EA0, 0x801FFF00


def sources():
    try:
        import bloco_b_collector as BC
        files = R.load_files()
        files["exe"] = BC.build_iso().read_file("SLUS_005.48")
        return files if files["exe"] and files["pac"] else None
    except Exception:
        return None


FILES = sources()


@unittest.skipUnless(FILES, "precisa de disc-a")
class PullumPatch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sides, cls.at, cls.regions, cls.pac = R.build(FILES)

    def test_header_is_current(self):
        self.assertEqual(R.HEADER.read_text(encoding="utf-8"), R.emit_header(FILES))

    def test_side_two_is_side_one_moved(self):
        self.assertEqual([(a + R.SIDE_DELTA, old if a in (R.S_ALLOW, R.S_PHASE) else w) for a, w, old in self.sides[0][2]],
                         [(a, old if a - R.SIDE_DELTA in (R.S_ALLOW, R.S_PHASE) else w) for a, w, old in self.sides[1][2]])
        self.assertEqual(self.sides[0][0], self.sides[1][0])       # nenhum endereco do overlay dentro do bloco

    def test_pac_changes_only_the_drill(self):
        changed = {i for i, (a, b) in enumerate(zip(FILES["pac"], self.pac)) if a != b}
        allowed = {i for o, n in self.regions for i in range(o, o + n)}
        self.assertEqual(len(self.pac), len(FILES["pac"]))
        self.assertLessEqual(changed, allowed)

    def test_startup_keeps_the_hip_path(self):
        import formats as F
        old, new = ({a["id"]: a for a in F.decode_anims(p)}[R.ANIM_START] for p in (FILES["pac"], self.pac))
        self.assertEqual((len(new["frames"]), new["end"]), (len(R.KEEP), old["end"]))

        def path(frames):
            total, out = [0, 0, 0], []
            for f in frames:
                total = [x + y for x, y in zip(total, f["pos"])]
                out.append(tuple(total))
            return out
        self.assertEqual(path(new["frames"]), [path(old["frames"])[k] for k in R.KEEP])

    # --- rotinas novas
    def machine(self, side, label, **fields):
        block, labels, _rows = self.sides[side]
        sim = PermissionSim()
        sim.load(labels["phase"], struct.pack(f"<{len(block)}I", *block))
        lo, hi = R.F_ALLOW, 0x8015D8F0
        sim.load(lo, FILES["exe"][0x800 + lo - 0x80101000:0x800 + hi - 0x80101000])
        sim.calls = []
        sim.stubs[R.F_SETANIM] = lambda s: sim.calls.append(("anim", s.r[4], s.r[5])) or 0
        sim.stubs[R.F_STATE] = lambda s: sim.calls.append(("state", s.r[4], s.r[5])) or 0
        for name, (offset, size) in {"flags": (0x70, 2), "anim": (0x1D6, 2), "count": (8, 2), "first": (0xA, 2), "mode": (0x1512, 1),
                                     "move": (0x1517, 1), "bar": (0x1515, 1), "cancel": (0x1521, 1)}.items():
            sim.poke(PLAYER + offset, size, fields.get(name, 0))
        sim.r[16], sim.r[29], sim.r[31] = PLAYER, SP, END
        sim.r[4] = PLAYER
        sim.r[5] = 6                                               # limite pedido pelo 236 + chute
        pc = labels[label]
        while pc != END:
            pc = sim.step(pc)
        self.assertEqual((sim.r[16], sim.r[29]), (PLAYER, SP))
        return sim

    def field(self, sim, offset, size):
        return sim.rd(PLAYER + offset, size)

    def test_first_contact_keeps_drilling(self):
        for side in (0, 1):
            for contact in (0x08, 0x10, 0x18):                      # acertou, defendido
                sim = self.machine(side, "phase", flags=0x4001 | contact, anim=R.ANIM_1, count=5)
                self.assertEqual(sim.r[2], 0)
                self.assertEqual(sim.calls, [("anim", PLAYER, R.ANIM_2)])
                self.assertEqual(self.field(sim, 0x70, 2), 0x4001)  # so as marcas de contato saem
                self.assertEqual(self.field(sim, 0xA, 2), contact)
                self.assertEqual(self.field(sim, 8, 2), R.SECOND_FRAMES + 1)

    def test_no_contact_is_left_to_the_original(self):
        sim = self.machine(0, "phase", flags=0x4001, anim=R.ANIM_1, count=1)
        self.assertEqual((sim.r[2], sim.calls, self.field(sim, 8, 2)), (0, [], 1))

    def test_second_contact_or_timeout_ends_the_move(self):
        for contact in (0x08, 0x18):
            sim = self.machine(0, "phase", flags=0x4001 | contact, anim=R.ANIM_2, count=6, first=0x08)
            self.assertEqual((sim.r[2] & 0x18, sim.calls), (contact, []))
            self.assertEqual(self.machine(0, "phase", flags=1, anim=R.ANIM_2, count=2, first=contact).r[2] & 0x18, 0)
            self.assertEqual(self.machine(0, "phase", flags=1, anim=R.ANIM_2, count=1, first=contact).r[2] & 0x18, contact)

    def allow(self, **f):
        base = dict(mode=0x13, move=8, flags=0x4000, cancel=0x10, bar=0x32)
        sim = self.machine(0, "allow", **{**base, **f})
        return sim.r[2], bool(sim.calls), self.field(sim, 0x1517, 1)

    def test_the_shortcut_starts_res_arcana_only_after_a_touch_and_with_a_bar(self):
        self.assertEqual(self.allow(), (0, True, 7))
        self.assertEqual(self.allow(bar=0x31), (0, False, 8))
        self.assertEqual(self.allow(flags=0), (0, False, 8))        # nao encostou
        for move in (0, 1, 3, 4, 5, 7):                             # durante outro especial ou super
            self.assertEqual(self.allow(move=move), (0, False, move))

    def test_the_drill_still_comes_out_as_before(self):
        self.assertEqual(self.allow(mode=0, move=0, flags=0)[:2], (1, False))
        self.assertEqual(self.allow(mode=0x12, move=7, flags=0, cancel=6)[:2], (1, False))
        self.assertEqual(self.allow(mode=0x12, move=7, flags=0, cancel=7)[:2], (0, False))
        self.assertEqual(self.allow(mode=0x1C, move=0, flags=0)[:2], (0, False))

    # --- plugin em C
    @unittest.skipUnless(shutil.which("gcc"), "sem gcc")
    def test_plugin_writes_what_the_recipe_says(self):
        root = PROJECT.parent / ".tmp" / "claude"
        with tempfile.TemporaryDirectory(dir=str(root) if root.is_dir() else None) as tmp:
            tmp = Path(tmp)
            subprocess.run(["gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-I", str(PROJECT.parent / "psxrecomp/runtime/include"),
                            str(HERE / "test_pullum_patch.c"), str(PROJECT / "extra_mods/extra_characters/ex2/ex2_fighter.c"),
                            "-o", str(tmp / "t.exe"), "-lm"], check=True)
            for side in (0, 1):
                ovl = (0x43000, 0x8CA00)[side]
                pac = (0x4E800, 0x98200)[side]
                ram = bytearray(0x200000)
                ram[pac:pac + len(FILES["pac"])] = FILES["pac"]
                ram[ovl:ovl + 0x7000] = FILES["ovl"][side]
                stock = bytes(ram)

                def run(image, mode=1, fighter=4, times=1):
                    (tmp / "a").write_bytes(image)
                    out = subprocess.run([str(tmp / "t.exe"), str(tmp / "a"), str(tmp / "b"), str(side), str(mode), str(fighter),
                                          str(times)], capture_output=True, text=True, check=True).stdout.split()
                    after = bytearray((tmp / "b").read_bytes())
                    after[0x1DC9D0] = after[0x1D4EA2 + side * 0x1528] = 0
                    return bytes(after), tuple(map(int, out))

                want = bytearray(stock)
                want[pac:pac + len(self.pac)] = self.pac
                block, labels, rows = self.sides[side]
                struct.pack_into(f"<{len(block)}I", want, labels["phase"] & 0x1FFFFF, *block)
                for a, w, _old in rows:
                    struct.pack_into("<I", want, a & 0x1FFFFF, w)
                self.assertEqual(run(stock), (bytes(want), (1, 0)))
                self.assertEqual(run(stock, times=2), (bytes(want), (2, 0)))         # carregar de novo nao estraga
                self.assertEqual(run(stock, mode=0), (stock, (0, 0)))                # fora do Versus
                self.assertEqual(run(stock, fighter=5), (stock, (0, 0)))             # outro lutador
                for at in (pac + self.at["recs"], rows[0][0] & 0x1FFFFF, labels["phase"] & 0x1FFFFF):
                    other = bytearray(stock)
                    other[at] ^= 0x55
                    self.assertEqual(run(bytes(other)), (bytes(other), (0, 1)))      # bytes inesperados: nada e escrito


class Package(unittest.TestCase):
    def test_one_item_with_a_box_per_fighter_and_one_disc(self):
        path = PROJECT / "mods/preloaded/packages/explusalpha.versus.character-patches/1.0.0/manifest.toml"
        manifest = tomllib.loads(path.read_text(encoding="utf-8"))
        feature, = manifest["feature"]
        self.assertEqual((feature["id"], feature["group"], feature["default_enabled"]), ("character-patches", "Patches", False))
        options = manifest["option"]
        fighters = [o["id"] for o in options]
        self.assertEqual(fighters, ["akuma", "allen", "c-jack", "chun-li", "evil-ryu", "guile", "pullum", "ryu", "zangief"])
        self.assertEqual({(o["feature"], o["type"], o["default"], o["group"]) for o in options},
                         {(feature["id"], "boolean", "true", "Fighters")})
        for option in options:
            self.assertIn(option["label"].upper(), feature["description"])
        disc, = manifest["resource"]
        self.assertEqual((disc["feature"], disc["id"], disc["required"]), (feature["id"], "ex2-disc", False))
        source = "".join((PROJECT / "extra_mods/character_patches" / name).read_text(encoding="utf-8")
                         for name in ("character_patches.c", "chunli_patch.c", "ex2_fighters.c", "secret_speed.c"))
        # um plugin por lutador, que so entra no plano com a caixa dele marcada
        self.assertEqual([p["when"] for p in manifest["plugin"]], [{who: "true"} for who in fighters])
        for plugin in manifest["plugin"]:                           # os do ex2_fighters.c saem da macro EX2_FIGHTER(nome, ...)
            who = plugin["id"].rsplit(".", 1)[1]
            self.assertEqual(plugin["feature"], feature["id"])
            self.assertEqual(who, list(plugin["when"])[0].replace("-", ""))
            self.assertTrue(f'"{plugin["id"]}"' in source or f"EX2_FIGHTER({who}," in source, who)


if __name__ == "__main__":
    unittest.main()
