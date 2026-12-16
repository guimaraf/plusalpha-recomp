"""Testes do Model View (tools/model_view): decodificador, predefinicoes, exportacao e servidor."""
import json
import struct
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOOLS / "model_view"), str(TOOLS)]

import evil_sakura_recipe as R  # noqa: E402
import formats as F  # noqa: E402
import model_view as M  # noqa: E402


def tri_textured(clut, n=1):
    """Grupo de triangulos texturizados (0x24) com terminador."""
    body = struct.pack("<HH", n, 0x24)
    for _ in range(n):
        body += struct.pack("<HH8B", 0x28, clut, 1, 2, 3, 4, 5, 6, 5, 6)
        body += b"".join(struct.pack("<4h", *v, 0) for v in ((1, 2, 3), (4, 5, 6), (7, 8, 9), (0, -4096, 0)))
    return body + b"\xff" * 4


class Formats(unittest.TestCase):
    def test_textured_triangle(self):
        d = tri_textured(0x7803)
        prims, end = F.decode_part(d, 0, len(d) // 4)
        self.assertEqual(end, len(d) // 4)
        code, uvs, pal, cols, verts, norms = prims[0]
        self.assertEqual((code, pal, cols), (0x24, 3, []))
        self.assertEqual(uvs, [(1, 2), (3, 4), (5, 6)])
        self.assertEqual(verts, [(1, 2, 3), (4, 5, 6), (7, 8, 9)])
        self.assertEqual(norms, [(0, -4096, 0)] * 3)

    def test_bad_parts_are_refused(self):
        good = tri_textured(0x7800)
        for data in (good[:-4], good[:20], struct.pack("<HH", 1, 0x99) + bytes(40)):
            with self.assertRaises(F.FormatError):
                F.decode_part(data, 0, len(data) // 4)

    def test_angle_bits(self):
        # topo: 3 bits de X, 3 de Y, 2 de Z; X e Y valem 2 unidades, Z vale 4
        rot = F.decode_angles(bytes((0b101_011_10, 0x01, 0x02, 0x03)) + bytes(72), 0)
        self.assertEqual(rot[:3], [0x501 << 1, 0x302 << 1, 0x203 << 2])
        self.assertEqual(len(rot), 57)


class Presets(unittest.TestCase):
    def test_edits_are_validated(self):
        self.assertEqual(M.clean_edits({"3": {"5": 1}, "9": {}}), {3: {5: 1}})
        for bad in ({"5": {"0": 1}}, {"3": {"256": 1}}, {"3": {"0": 0x10000}}, {"3": {"-1": 0}}):
            with self.assertRaises(ValueError):
                M.clean_edits(bad)

    def test_names_cannot_leave_the_folder(self):
        self.assertEqual(M.preset_path("19e", "  Roxo   escuro ").name, "Roxo escuro.json")
        for bad in ("../x", "a/b", "a\\b", "", ".", "a" * 49, "con:", "x."):
            with self.assertRaises(ValueError):
                M.preset_path("19e", bad)
        with self.assertRaises(ValueError):
            M.preset_path("..", "x")

    def test_save_load_delete(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(M, "DATA", Path(tmp)):
            body = {"key": "0c", "name": "Azul", "edits": {"3": {"1": 31}}}
            self.assertEqual(M.post(None, "/api/preset/save", body), {"presets": ["Azul"]})
            self.assertEqual(M.post(None, "/api/preset/load", body), {"edits": {3: {1: 31}}})
            self.assertEqual(M.post(None, "/api/preset/delete", body), {"presets": []})


class Server(unittest.TestCase):
    def setUp(self):
        self.server = M.make_server(None)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (self.server.shutdown(), self.server.server_close()))
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def status(self, path, **headers):
        try:
            return urllib.request.urlopen(urllib.request.Request(self.url + path, headers=headers)).status
        except urllib.error.HTTPError as exc:
            exc.close()
            return exc.code

    def test_static_files_and_origin(self):
        self.assertEqual(self.status("/"), 200)
        self.assertEqual(self.status("/view3d.js"), 200)
        self.assertEqual(self.status("/../model_view.py"), 404)
        self.assertEqual(self.status("/api/ping", Origin="https://exemplo.test"), 403)
        self.assertEqual(self.status("/api/ping", Host="exemplo.test"), 403)
        self.assertEqual(self.status("/api/char/zz"), 400)


@unittest.skipUnless(M.DISC.is_file(), "disco ausente")
class RealDisc(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib = M.Library()

    def test_every_fighter_decodes(self):
        for key in M.KEYS:
            with self.subTest(key):
                p = self.lib.payload(key)
                count = len(p["parts"])
                self.assertTrue(all(b["part"] is None or b["part"] < count for b in p["bones"]))
                # toda troca de mao aponta para uma parte que existe
                for a in p["anims"]:
                    for f in a.get("frames", []):
                        for value, base in zip(f["h"], F.HAND_BASE):
                            self.assertLess(base + value if value < 4 else value, count)
                ids = [a["id"] for a in p["anims"]]
                self.assertEqual(len(ids), len(set(ids)))
                self.assertIn(0x100, ids)

    def test_common_banks_are_the_same_in_every_stage(self):
        def banks(name):
            d = self.lib.read(name)
            return d[F.u32(d, 8):]
        first = banks("STG2/S00D.PAC")
        for i in range(1, 0x14):
            self.assertEqual(banks(f"STG2/S{i:02X}D.PAC"), first)

    def test_export_changes_only_the_color(self):
        pac = self.lib.pac("19")
        clut = F.tim_layout(pac, 3)[0]
        out = F.patch_palettes(pac, {3: {17: 0x1234}})
        self.assertEqual([i for i in range(len(pac)) if pac[i] != out[i]], [clut + 34, clut + 35])

    def test_evil_sakura_edits_reach_the_recipe(self):
        files = self.lib.evil() and self.lib.recipe_files
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "edits.json"
            with mock.patch.object(M, "EVIL_EDITS", path), mock.patch.object(R, "PALETTE_EDITS_PATH", path):
                before = R.pac_ops(files)[1]
                self.assertEqual(M.apply_evil({3: {29: 0x3C1F}, 4: {1: 5}}), 1)
                after = R.pac_ops(files)[1]
                self.assertEqual([(i, c) for i, (b, c) in enumerate(zip(before, after)) if b != c], [(29, 0x3C1F)])
                self.assertTrue(R.check(files))
                with self.assertRaises(ValueError):
                    M.apply_evil({3: {6 * 16: 1}})
                self.assertEqual(M.apply_evil({}), 0)
                self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
