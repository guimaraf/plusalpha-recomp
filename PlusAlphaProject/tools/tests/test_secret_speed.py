"""Velocidade e dano do Shungoku-Satsu de nivel 3 do Akuma, do Shin Akuma e do Evil Ryu (extra_mods/character_patches/secret_speed.c)."""
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
sys.path[:0] = [str(HERE.parent)]
import evil_sakura_recipe as ES  # noqa: E402
import xc_variant_images as X  # noqa: E402

try:
    import bloco_b_collector as BC
    ISO = BC.build_iso()
except Exception:  # noqa: BLE001
    ISO = None
FIGHTERS = ((0x10, "explusalpha.patch.akuma", "ssp_akuma"), (0x11, "explusalpha.patch.akuma", "ssp_akuma"),
            (0x12, "explusalpha.patch.evilryu", "ssp_evil_ryu"))
H = X.parse_header(PROJECT / "extra_mods/character_patches/secret_speed_recipe.h")


class SecretSpeed(unittest.TestCase):
    def test_the_glide_is_evil_sakuras(self):
        for name in ("ssp_akuma", "ssp_evil_ryu"):
            (_a, frames, old_frames), (_b, speed, old_speed) = H[name][:2]
            self.assertEqual((speed & 0xFFFF, frames & 0xFFFF), (ES.SECRET_SPEED, ES.SECRET_TICKS))
            self.assertEqual((old_speed & 0xFFFF, old_frames & 0xFFFF), (0x140, 0x28))        # 20 por quadro, 41 quadros
            self.assertEqual((speed >> 16, frames >> 16), (0x3402, 0x3402))                   # ori v0,zero,imediato

    def test_the_damage_is_evil_sakuras(self):
        for name in ("ssp_akuma", "ssp_evil_ryu"):
            rows = H[name]
            self.assertEqual(len(rows), H["SSP_ROWS"])
            stub = rows[3][0]
            self.assertEqual(rows[2][1:], [ES.j_word(stub, link=True), ES.j_word(ES.F_DAMAGE, link=True)])
            hit2, _labels = ES.asm("hit2:" + ES.SECRET_ASM.split("hit2:")[1], stub, {"F_DAMAGE": ES.F_DAMAGE})
            self.assertEqual([r[1] for r in rows[3:11]], hit2)
            self.assertEqual([r[0] for r in rows[3:11]], [stub + 4 * k for k in range(8)])
            self.assertEqual(rows[11][1:], [ES.SECRET_LEVEL << 8, 0x18 << 8])

    @unittest.skipUnless(ISO, "precisa de disc-a")
    def test_the_record_is_the_scenes_and_nothing_else_uses_it(self):
        for fighter, _plugin, name in FIGHTERS:
            pac, ovl = ISO.read_file(f"PL/P{fighter:02X}.PAC"), ISO.read_file(f"OVL/PL{fighter:02X}_1.OVL")
            sec6, _sec7, table, boxes = ES.box_parts(pac)
            self.assertEqual(H[name][11][0], X.PAC_BASE[0] + sec6 + ES.REC_OFF + 32 * 70)
            self.assertFalse([i for i, at in enumerate(table) if at and 70 in boxes[at:at + 3]])
            call = H[name][2][0] - X.OVL_BASE[0]
            self.assertEqual(struct.unpack_from("<4I", ovl, call - 12), (0x02202021, 0x34020046, 0xA2020072, 0x0C057015))  # a0 = s1, registro 70
            self.assertFalse(any(ovl[H[name][3][0] - X.OVL_BASE[0] - 64:]))                # a cauda do arquivo e zerada

    @unittest.skipUnless(ISO and shutil.which("gcc"), "precisa de disc-a e do gcc")
    def test_plugin_changes_only_the_rows_of_the_right_fighter(self):
        root = PROJECT.parent / ".tmp" / "claude"
        with tempfile.TemporaryDirectory(dir=str(root) if root.is_dir() else None) as tmp:
            tmp = Path(tmp)
            subprocess.run(["gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-I", str(PROJECT.parent / "psxrecomp/runtime/include"),
                            str(HERE / "test_secret_speed.c"), "-o", str(tmp / "t.exe")], check=True)

            def run(image, side, fighter, plugin, mode=1, times=1):
                (tmp / "a").write_bytes(image)
                out = subprocess.run([str(tmp / "t.exe"), str(tmp / "a"), str(tmp / "b"), str(side), str(mode), str(fighter), plugin, str(times)],
                                     capture_output=True, text=True, check=True).stdout.split()
                after = bytearray((tmp / "b").read_bytes())
                after[0x1DC9D0] = after[0x1D4EA2 + side * 0x1528] = 0
                return bytes(after), tuple(map(int, out))

            for fighter, plugin, name in FIGHTERS:
                for side in (0, 1):
                    ovl = ISO.read_file(f"OVL{'2' if side else ''}/PL{fighter:02X}_{side + 1}.OVL")
                    ram = bytearray(0x200000)
                    at = (0x43000, 0x8CA00)[side]
                    pac = ISO.read_file(f"PL/P{fighter:02X}.PAC")[:0x3E200]
                    ram[at:at + len(ovl)] = ovl
                    ram[at + 0xB800:at + 0xB800 + len(pac)] = pac
                    stock, want = bytes(ram), bytearray(ram)
                    for k, (addr, new, old) in enumerate(H[name]):
                        new += (0x49A00 >> 2) * side if k == 2 else 0                # o jal para a rotina do proprio lado
                        a = (addr & 0x1FFFFF) + 0x49A00 * side
                        self.assertEqual(struct.unpack_from("<I", stock, a)[0], old)
                        struct.pack_into("<I", want, a, new)
                    want = bytes(want)
                    self.assertEqual(run(stock, side, fighter, plugin), (want, (1, 0)))
                    self.assertEqual(run(stock, side, fighter, plugin, times=2), (want, (2, 0)))
                    self.assertEqual(run(stock, side, fighter, plugin, mode=0), (stock, (0, 0)))          # fora do Versus
                    self.assertEqual(run(stock, side, 0x0C, plugin), (stock, (0, 0)))                     # o Ryu comum
                    for row in (1, 5, 11):
                        other = bytearray(stock)
                        other[(H[name][row][0] & 0x1FFFFF) + 0x49A00 * side] ^= 0x55
                        self.assertEqual(run(bytes(other), side, fighter, plugin), (bytes(other), (0, 1)))    # palavra inesperada: nada e escrito


if __name__ == "__main__":
    unittest.main()
