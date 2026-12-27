"""Rosnado da Evil Sakura: compila evil_sakura_growl.h com o gcc do PATH, aplica no banco do disco e confere o resultado."""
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
sys.path[:0] = [str(HERE.parent)]
import evil_sakura_growl as G  # noqa: E402

try:
    FILES = G.load_files()
except (Exception, SystemExit):
    FILES = None


def decode(data):
    filters, s1, s2, out = ((0, 0), (60, 0), (115, -52), (98, -55), (122, -60)), 0, 0, []
    for o in range(0, len(data), 16):
        a, b = filters[data[o] >> 4]
        for i in range(28):
            n = data[o + 2 + i // 2] >> (4 * (i & 1)) & 15
            v = (((n - 16 if n > 7 else n) << 12) >> (data[o] & 15)) + ((s1 * a + s2 * b + 32) >> 6)
            s1, s2 = max(-32768, min(32767, v)), s1
            out.append(s1)
        if data[o + 1] & 1:
            return out, o + 16
    return out, None


@unittest.skipUnless(FILES, "sem o disco")
class Growl(unittest.TestCase):
    def test_header_is_up_to_date(self):
        self.assertEqual(G.HEADER.read_text(encoding="utf-8"), G.emit_header(FILES))

    def test_the_recipe_asks_for_the_line(self):
        import evil_sakura_recipe as R
        self.assertEqual((R.SHK_VOICE, R.AIR_VOICE), (G.LINE, 0x18))         # so o Shakunetsu rosna

    @unittest.skipUnless(shutil.which("gcc"), "sem gcc")
    def test_patched_bank(self):
        base = PROJECT.parent / ".tmp" / "claude"
        with tempfile.TemporaryDirectory(dir=str(base) if base.is_dir() else None) as tmp:
            t = Path(tmp)
            (t / "bank").write_bytes(FILES["bank"])
            subprocess.run(["gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", str(HERE / "test_evil_sakura_growl.c"),
                            "-o", str(t / "t.exe"), "-lm"], check=True)
            self.assertEqual(subprocess.run([str(t / "t.exe"), str(t / "bank"), str(t / "out")]).returncode, 0)
            new = (t / "out").read_bytes()
        old, v = FILES["bank"], G.layout(FILES)
        self.assertEqual(len(new), len(old) + v["new"])
        tone, size = 8 + 0x820 + 32 * G.TONE, 8 + v["sizes"] + 2 * v["vag"]
        allowed = {*range(8 + 12, 8 + 16), 8 + 22, 8 + 23, size, size + 1, *range(tone, tone + 32)}
        self.assertLessEqual({k for k in range(len(old)) if old[k] != new[k]}, allowed)     # nenhuma outra fala muda
        self.assertEqual(struct.unpack_from("<I", new, 20)[0], len(new) - 8)
        self.assertEqual(struct.unpack_from("<H", new, size)[0] * 8, v["new"])
        self.assertEqual(new[tone + 22], v["vag"])
        pcm, used = decode(new[len(old):])
        self.assertEqual(used, v["new"])                                       # a marca de fim esta no ultimo bloco
        self.assertFalse(any(pcm[:28]))
        pcm = [x / 32768 for x in pcm[28:28 + v["samples"]]]
        rms = [math.sqrt(sum(x * x for x in p) / len(p)) for p in (pcm[k * 576:(k + 1) * 576] for k in range(10))]
        self.assertTrue(0.85 < max(map(abs, pcm)) < 1.0)
        self.assertIn(rms.index(max(rms)), (6, 7))                             # cresce ate o disparo (0,37 s de 0,48 s)
        self.assertLess(rms[0], rms[3])
        self.assertLess(rms[9], rms[7] / 2)


if __name__ == "__main__":
    unittest.main()
