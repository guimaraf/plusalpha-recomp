"""Paridade C x Python do conversor do Sagat: compila ex2_fighter.c e ex2_texture.c com o gcc do PATH (com o harness
test_ex2_fighter_parity.c), converte o Sagat do disco do EX2 nas tres roupas e compara byte a byte com o PAC do ex2_to_alpha.py (a
conversao pura e, depois de ex2_texture_apply, a com a textura propria; uma TIM adulterada e recusada); confere tambem que os ids e
slots que as receitas citam (arremessos, especiais e supers: Guard Break, Raid e Cyclone, ids extras e a regra 10 de registros)
saem iguais nos dois. Pula sem gcc ou sem os discos."""
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
EX2 = PROJECT / "extra_mods" / "extra_characters" / "ex2"
SAGAT = PROJECT / "extra_mods" / "extra_characters" / "sagat"
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "model_view2")]

try:
    import ex2_to_alpha as T
    import ex2_formats as X
    import sagat_special_recipe as S
    import sagat_super_recipe as U
    import sagat_throw_recipe as TR
    HAVE_DISCS = T.DISC_A.is_file() and T.DISC_E.is_file()
except Exception:                                           # pragma: no cover
    HAVE_DISCS = False


def tmp():
    root = PROJECT.parent / ".tmp" / "claude"
    return tempfile.TemporaryDirectory(dir=str(root)) if root.is_dir() else tempfile.TemporaryDirectory()


@unittest.skipUnless(shutil.which("gcc") and HAVE_DISCS, "precisa de gcc e dos discos")
class Parity(unittest.TestCase):
    def test_c_converter_equals_the_python_one_on_the_three_costumes_and_cites_the_same_ids(self):
        exe_a, exe_e = T.read_disc(T.DISC_A, T.EXE_A), T.read_disc(T.DISC_E, T.EXE_E)
        ryu = T.read_disc(T.DISC_A, "PL/P0C.PAC")
        sag = T.read_disc(T.DISC_E, "PL/P16X.PAC")
        kao = T.read_disc(T.DISC_E, "PLTEX/KAO_16.DP")
        with tmp() as d:
            d = Path(d)
            (d / "P0C.PAC").write_bytes(ryu)
            (d / "SLUS_005.48").write_bytes(exe_a)
            built = []
            for c in range(3):
                pac, info = T.build(ryu, exe_a, 0x0C, sag, kao, exe_e, 0x16, c, texture=None)
                (d / f"P0C_EX2_16_{c}.PAC").write_bytes(pac)
                tpac, tinfo = T.build(ryu, exe_a, 0x0C, sag, kao, exe_e, 0x16, c)
                self.assertEqual(tinfo["textura"], "aplicada")
                self.assertNotEqual(tpac, pac)
                (d / f"P0C_EX2_16_{c}_tex.PAC").write_bytes(tpac)
                built.append(info)
            exe = d / "parity.exe"
            subprocess.run(["gcc", "-std=c11", "-O1", "-Wall", "-Wextra", f"-I{EX2}", f"-I{SAGAT}", str(EX2 / "ex2_fighter.c"),
                            str(EX2 / "ex2_texture.c"), str(HERE / "test_ex2_fighter_parity.c"), "-o", str(exe), "-lm"], check=True)
            out = subprocess.run([str(exe), str(T.DISC_E), str(d / "P0C.PAC"), str(d / "SLUS_005.48"), str(d)],
                                 capture_output=True, text=True)
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        lines = out.stdout.splitlines()
        points = 0                                          # niveis de dano do EX2 (sagat_damage.h): por registro e a tabela
        for row in range(0x40):
            for b in exe_e[0x801D83E8 - 0x80130000 + 0x800 + 34 * row + 2:][:32]:
                points = (points * 31 + b) & 0xFFFFFFFF
        levels = [r.split() for r in out.stderr.splitlines() if r.startswith("niveis ")]
        self.assertEqual(len(levels), 3, out.stderr)
        for c in range(3):
            self.assertEqual(levels[c][1:3], [str(c), str(points)])
            self.assertEqual([int(v) for v in levels[c][3:]], built[c]["golpes"]["niveis_dano"])
        self.assertEqual({built[0]["golpes"]["niveis_dano"][s] for s in (29, 30, 31, 32, 33, 34, 113, 114)}, {0x32})
        # agachado MP, agachado MK e MK no ar: animacao comum com o registro do Ryu, dano do Sagat
        self.assertEqual([built[0]["golpes"]["niveis_dano"][s] for s in (7, 10, 14)], [3, 3, 0x2D])
        files = {"ryu_pac": ryu, "sag_pac": sag}
        sp_ids, sp_recs = S.special_inputs(ryu, sag)
        su_ids, su_recs = U.super_inputs(ryu, sag)
        tr_ids, tr_recs = TR.throw_inputs(ryu, sag)
        want_super = " ".join(f"0x{su_ids[n]:X}" for n, _e in U.SUPER_EX2_ANIMS)
        want_special = " ".join(f"0x{sp_ids[n]:X}" for n in S.SPECIAL_ANIM_ORDER)
        for c in range(3):
            head, tex, thr, spe, sup = lines[5 * c:5 * c + 5]
            self.assertIn("diferencas 0", head, head)
            self.assertTrue(tex.startswith("  textura aplicada 1 diferencas 0 "), tex)       # C == Python com a textura propria
            self.assertTrue(tex.endswith("de_novo 0 adulterada_recusada 1"), tex)             # guarda: nao aplica de novo nem em TIM adulterada
            self.assertEqual(thr.split("throw_rec")[1].split(), [str(tr_recs[r]) for r in (0, 1, 2, 0x11)], thr)
            self.assertEqual(spe.split("special_rec")[0].split("special_anim")[1].split(), want_special.split(), spe)
            self.assertEqual(spe.split("special_rec")[1].split(), [str(r) for r in sp_recs], spe)
            self.assertEqual(sup.split("super_rec")[0].split("super_anim")[1].split(), want_super.split(), sup)
            self.assertEqual(sup.split("super_rec")[1].split("hold_rec")[0].split(), [str(r) for r in su_recs[:1]], sup)
            self.assertEqual(sup.split("hold_rec")[1].split(), [str(r) for r in su_recs[1:]], sup)
        # o novo (marco 2): 0x340 Guard Break, 0x34D Raid, 0x35C 0x32E, 0x34E Cyclone, 0x35D/0x35E/0x35F as rodadas e o final
        # (marco 3: 0x34F e 0x352, as 0x332 e 0x336 do Tiger Storm; os tres chutes dele usam a reacao 0x08 e b3 = 0 no C e no Python)
        self.assertEqual(want_super, "0x340 0x34D 0x35C 0x34E 0x35D 0x35E 0x35F 0x34F 0x352")
        # o Cannon no 101 e o par de segurar do Storm (regra 13) logo depois da regra 10: 113 (e 114, o mesmo registro)
        self.assertEqual(su_recs, [101, 113])
        self.assertEqual(built[0]["golpes"]["registros_cannon"], {9: 101})
        self.assertEqual(built[0]["golpes"]["registros_segurar"], {0x0B: 113})
        # a voz do Sagat (ex2_voice): o banco, as linhas de voz e as de dor, lidos de novo aqui direto do disco e do executavel
        bank = T.read_disc(T.DISC_E, "PLSND/P16S.PAC")
        self.assertEqual(lines[15], f"voz banco {len(bank)} vh {struct.unpack_from('<I', bank, 4)[0] - 8} linhas 19", lines[15])

        def exe_at(addr, n):
            return exe_e[addr - 0x80130000 + 0x800:][:n]

        first = struct.unpack("<I", exe_at(0x801D7CF8 + 4 * 0x16, 4))[0]
        want = [exe_at(first + 4 * i, 4) for i in range(19)]
        self.assertEqual(exe_at(first + 4 * 19, 1), b"\xff")                        # a lista acaba no programa 0xFF
        self.assertEqual(lines[16].split()[1:], [w.hex().upper() for w in want], lines[16])
        self.assertEqual([w[:2] for w in want[:16]], [bytes((0, i)) for i in range(16)])     # programa 0, tons 0..15
        self.assertEqual([w[:2] for w in want[16:]], [bytes((1, i)) for i in range(3)])      # programa 1, tons 0..2
        pain = exe_at(0x801D7E24 + 16 * 0x16, 16)
        self.assertEqual(lines[17].split()[1:], [pain[4 * i:4 * i + 4].hex().upper() for i in range(4)], lines[17])
        self.assertEqual(lines[18], "voz_id_invalido 0", lines[18])

        # as falas de vitoria (segunda lista da tabela, banco PLWSND) e o som de disparo, contados de novo aqui
        def sample(pac, line):
            body = struct.unpack_from("<I", pac, 4)[0]
            vh, vb = pac[8:body], pac[body:]
            programs = struct.unpack_from("<H", vh, 18)[0]
            packed = sum(1 for p in range(line[0]) if vh[0x20 + 16 * p])
            tone = vh[0x820 + 512 * packed + 32 * line[1]:][:32]
            sizes = [8 * v for v in struct.unpack_from("<256H", vh, 0x820 + 512 * programs)]
            vag = struct.unpack_from("<H", tone, 22)[0]
            off, size = sum(sizes[1:vag]), sizes[vag]
            pitch = 4096 * 2 ** ((line[2] - tone[4]) / 12)
            lo, hi = struct.unpack_from("<HH", tone, 16)
            volume = vh[0x20 + 16 * line[0] + 1] * tone[2] // 127
            return off, size, pitch, lo, hi, line[3], volume, sum(vb[off:off + size])

        def compare(text, pac, line):
            got, want = [int(v, 16) for v in text.split(":")], sample(pac, line)
            self.assertLessEqual(abs(got[2] - want[2]), 1.0, text)
            self.assertEqual(got[:2] + got[3:], list(want[:2] + want[3:]), text)

        for row, (cid, count) in enumerate(((0x16, 6), (0x10, 2), (0x1E, 6))):
            first = struct.unpack("<I", exe_at(0x801D7CF8 + 4 * (cid + 0x1F), 4))[0]
            got = lines[19 + row].split()[1:]
            self.assertEqual(len(got), count, lines[19 + row])
            self.assertEqual(exe_at(first + 4 * count, 1), b"\xff")
            pac = T.read_disc(T.DISC_E, f"PLWSND/P{cid:02X}W.PAC")
            for i, text in enumerate(got):
                compare(text, pac, exe_at(first + 4 * i, 4))
        compare(lines[22].split()[1], T.read_disc(T.DISC_E, "SND3/PLAY.PAC"), exe_at(0x801D7054 + 4 * 0x2A, 4))
        self.assertEqual(lines[23], "vitoria_invalida 0 0", lines[23])


if __name__ == "__main__":
    unittest.main()
