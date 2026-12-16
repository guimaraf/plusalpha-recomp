"""Testes do Model View 2 (tools/model_view2): decodificador do EX2 Plus, predefinicoes, servidor e frontend."""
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
sys.path[:0] = [str(TOOLS / "model_view2"), str(TOOLS)]

import ex2_formats as X  # noqa: E402
import formats as F  # noqa: E402
import model_view2 as M  # noqa: E402

WEB = TOOLS / "model_view2" / "web"


def bank_with(frames, entries=(8,)):
    """Banco com um indice (`entries`, mais a sentinela) e uma animacao em 8; `frames` = [(duracao, byte 3 da mascara, pose)].

    Bit 7 do byte 3 da mascara = osso 0 em delta. As poses vem depois dos registros dos quadros."""
    table = 4 * (len(entries) + 1)
    assert entries[0] == table
    pos = table + 8 + 8 * (len(frames) + 1)
    recs, poses = b"", b""
    for dur, mlo3, body in frames:
        recs += struct.pack("<BBBBI", dur, 0x12, 0, mlo3, pos)
        poses += body
        pos += len(body)
    recs += struct.pack("<BBBBI", 0, 0, 0, 0, 0x08000000)
    return (struct.pack(f"<{len(entries) + 1}I", *entries, 0x08000000) + struct.pack("<HHI", len(frames), 0, 0b10)
            + recs + poses)


class Formats(unittest.TestCase):
    def test_first_pose_is_absolute_and_next_is_delta(self):
        bone = bytes((0b101_011_10, 0x01, 0x02, 0x03))
        first = struct.pack(">3h", 1, -2, 3) + bone * 19
        v = (0x80 | 1 << 2) << 8 | 0b01000001                    # delta do osso 0 (2 bytes)
        second = struct.pack(">bbb", 1, -1, 2) + struct.pack(">H", v) + bone * 18
        anim = X.decode_bank(bank_with([(3, 0, first), (4, 0x80, second)]), 0, 0x300)[0]
        self.assertEqual((anim["id"], anim["same"], anim["end"], anim["interp"]), (0x300, None, "stop", True))
        f0, f1 = anim["frames"]
        self.assertEqual((f0["pos"], f0["t"], f0["h"]), ([1, -2, 3], 3, [1, 2]))
        self.assertEqual(f0["rot"][:3], [0x501 << 1, 0x302 << 1, 0x203 << 2])
        self.assertEqual(f1["pos"], [1, -1, 2])
        # delta: x +((v>>10 & 31)*2-32), y +((v>>5 & 31)*2-32), z +((v & 31)*4-64), modulo 4096
        want = [(f0["rot"][0] + ((v >> 10 & 31) * 2 - 32)) & 0xFFF, (f0["rot"][1] + ((v >> 5 & 31) * 2 - 32)) & 0xFFF,
                (f0["rot"][2] + ((v & 31) * 4 - 64)) & 0xFFF]
        self.assertEqual(f1["rot"][:3], want)
        self.assertEqual(f1["rot"][3:6], f0["rot"][3:6])

    def test_repeated_index_entries_become_same(self):
        d = bank_with([(1, 0, struct.pack(">3h", 0, 0, 0) + bytes(76))], entries=(12, 12))
        out = X.decode_bank(d, 0, 0x100)
        self.assertEqual([(a["id"], a["same"]) for a in out], [(0x100, None), (0x101, 0x100)])

    def test_bad_data_is_refused(self):
        with self.assertRaises(X.FormatError):
            X.decode_texture(b"\0" * 10, 0)
        with self.assertRaises(X.FormatError):
            X.split_sections(struct.pack("<II", 8, 4) + bytes(8))

    def test_roster_and_ids(self):
        ids = X.fighter_ids()
        self.assertEqual(len(ids), 30)
        self.assertNotIn(0x1D, ids)
        self.assertEqual(M.KEYS[0x0C], "0c")
        self.assertEqual(M.START, "0c")


class Presets(unittest.TestCase):
    def test_only_the_three_costumes_are_editable(self):
        self.assertEqual(M.clean_edits({"3": {"5": 1}, "9": {}, "10": {"0": 2}}), {3: {5: 1}, 10: {0: 2}})
        for bad in ({"4": {"0": 1}}, {"3": {"256": 1}}, {"3": {"0": 0x10000}}, {"3": {"-1": 0}}):
            with self.assertRaises(ValueError):
                M.clean_edits(bad)

    def test_names_cannot_leave_the_folder(self):
        self.assertEqual(M.preset_path("0c", "  Azul   claro ").name, "Azul claro.json")
        for bad in ("../x", "a/b", "a\\b", "", ".", "a" * 49, "con:", "x."):
            with self.assertRaises(ValueError):
                M.preset_path("0c", bad)
        with self.assertRaises(ValueError):
            M.preset_path("1d", "x")                  # o Extra nao esta no programa

    def test_save_load_delete_and_folder(self):
        self.assertEqual(M.DATA.parts[-2:], ("local", "model_view2"))
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(M, "DATA", Path(tmp)):
            body = {"key": "0c", "name": "Azul", "edits": {"3": {"1": 31}}}
            self.assertEqual(M.post(None, "/api/preset/save", body), {"presets": ["Azul"]})
            self.assertEqual(M.post(None, "/api/preset/load", body), {"edits": {3: {1: 31}}})
            self.assertEqual(M.post(None, "/api/preset/delete", body), {"presets": []})
            with self.assertRaises(ValueError):
                M.post(None, "/api/export-pac", {"key": "0c", "edits": {}})
            with self.assertRaises(LookupError):
                M.post(None, "/api/apply-evil", {"key": "0c", "edits": {}})


class Frontend(unittest.TestCase):
    def test_no_culling_and_ex2_hands(self):
        js = (WEB / "view3d.js").read_text(encoding="utf-8")
        self.assertNotIn("enable(gl.CULL_FACE)", js)
        self.assertIn("disable(gl.CULL_FACE)", js)
        self.assertIn("HANDS = [[7, 6], [11, 11]]", js)
        self.assertIn("hands[k] + PART_SHIFT", js)

    def test_no_alpha_features(self):
        html = (WEB / "index.html").read_text(encoding="utf-8")
        app = (WEB / "app.js").read_text(encoding="utf-8")
        for text in ("apply-evil", "export", "Exportar PAC", "Evil", "Magias e efeitos", 'id="action"'):
            self.assertNotIn(text, html)
        for text in ("apply-evil", "/api/export-pac", "19e", "clips"):
            self.assertNotIn(text, app)
        self.assertIn("Model View 2 — EX2 Plus", html)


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
        self.assertEqual(self.status("/../model_view2.py"), 404)
        self.assertEqual(self.status("/api/ping", Origin="https://exemplo.test"), 403)
        self.assertEqual(self.status("/api/ping", Host="exemplo.test"), 403)
        self.assertEqual(self.status("/api/char/zz"), 400)
        self.assertEqual(self.status("/api/char/19e"), 400)         # a Evil Sakura e do alpha


@unittest.skipUnless(M.DISC.is_file(), "disco do EX2 Plus ausente")
class RealDisc(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib = M.Library()

    def test_every_fighter_decodes(self):
        for key in M.KEYS:
            with self.subTest(key):
                p = self.lib.payload(key)
                self.assertEqual(set(p), {"key", "id", "name", "bones", "parts", "skin", "anims", "textures", "edits", "cloth",
                                          "pieces"})
                self.assertIsNone(p["cloth"])
                # pecas montadas pelo codigo do lutador, que entram na pele: calca da Hokuto e nuca do Vega
                self.assertEqual(p["pieces"], {0x01: {"calca": 30}, 0x11: {"nuca": 12}}.get(p["id"], {}))
                self.assertEqual(sorted(p["textures"]), sorted(F.COSTUMES))
                count = len(p["parts"])
                # o osso 20 do Shadow aponta para uma parte que nao existe no PAC (osso de fisica sem malha): so ele
                self.assertTrue(all(b["part"] is None or b["part"] < count or i >= F.ANIM_BONES
                                    for i, b in enumerate(p["bones"])))
                self.assertEqual([b["parent"] for b in p["bones"]][:1], [-1])
                self.assertTrue(all(b["parent"] < i for i, b in enumerate(p["bones"]) if i))
                # toda troca de mao aponta para uma parte que existe, e a base e a do osso (parte do osso - 1)
                for (bone, base) in ((7, 6), (11, 11)):
                    self.assertEqual(p["bones"][bone]["part"], base + 1)
                for a in p["anims"]:
                    for f in a.get("frames", []):
                        for value, base in zip(f["h"], (6, 11)):
                            self.assertLess(value, 4)
                            self.assertLess(base + value, count)
                        self.assertEqual(len(f["rot"]), 57)
                ids = [a["id"] for a in p["anims"]]
                self.assertEqual(len(ids), len(set(ids)))
                self.assertIn(0x100, ids)
                # pele das juntas: todo vertice aponta para um osso do esqueleto e a paleta existe
                self.assertTrue(p["skin"])
                for pal, uvs, verts in p["skin"]:
                    self.assertLess(pal, 16)
                    self.assertTrue(all(0 <= v[0] < len(p["bones"]) for v in verts))
                for part in p["parts"]:
                    for prim in part:
                        self.assertLess(prim[2], 16)
                tex = p["textures"][3]
                self.assertEqual((tex["width"], tex["height"], len(p["textures"][9]["palettes"])), (256, 256, 256))

    def test_move_pieces_start_hidden(self):
        """Pecas de golpe (efeitos do Skullomania, espada do Shadow, cabeca e mascara do Vega) ficam escondidas."""
        props = {key: [i for i, b in enumerate(self.lib.payload(key)["bones"]) if b["prop"]] for key in M.KEYS}
        self.assertEqual({k: v for k, v in props.items() if v}, {"06": [19, 20], "07": [19, 20], "11": [20, 21]})
        vega = self.lib.payload("11")["bones"]
        self.assertFalse(vega[19]["prop"])                 # a garra continua visivel
        self.assertEqual(vega[19]["parent"], 7)

    def test_code_drawn_pieces_follow_the_game_tables(self):
        """Calca da Hokuto: o anel de cima fica na pelve (osso 12); nuca do Vega: o anel de baixo fica na cabeca."""
        import ex2_cloth as C
        pants = C.cloth_meshes(self.lib, 0x01)["calca"]
        self.assertEqual(len(pants), 30)
        self.assertEqual({pal for pal, _uv, _v in pants}, {7})
        self.assertIn(12, {v[0] for _p, _uv, verts in pants for v in verts})
        nape = C.cloth_meshes(self.lib, 0x11)["nuca"]
        self.assertEqual((len(nape), {pal for pal, _uv, _v in nape}), (12, {2}))
        self.assertEqual({v[0] for _p, _uv, verts in nape for v in verts}, {3})
        for pal, uvs, verts in C.as_skin(pants + nape):
            self.assertEqual(len(uvs), len(verts))
            self.assertTrue(all(len(v) == 7 for v in verts))

    def test_names_and_alternates(self):
        names = self.lib.names()
        self.assertEqual((names[0x0C], names[0x1E], names[0x06]), ("Ryu", "Hayate", "Skullomania"))
        self.assertEqual(names[0x12], "Kairi (alt.)")
        self.assertEqual({names[i] for i in (0x1A, 0x1B)}, {"Bison (alt.)"})

    def test_common_banks_match_the_alpha_plus_one(self):
        ids = [a["id"] for a in self.lib.payload("0c")["anims"] if a["id"] < 0x300]
        self.assertEqual(len(ids), 76)
        self.assertIn(0x01A, ids)                    # o banco 0 tem 27 entradas, uma a mais que o alpha (26)

    def test_costumes_have_different_palettes(self):
        t = self.lib.payload("0c")["textures"]
        self.assertNotEqual(t[3]["palettes"], t[9]["palettes"])
        self.assertEqual(t[3]["texels"], t[9]["texels"])

    def test_server_payload(self):
        server = M.make_server(self.lib)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (server.shutdown(), server.server_close()))
        url = f"http://127.0.0.1:{server.server_port}"
        with urllib.request.urlopen(url + "/api/chars") as r:
            chars = json.load(r)
        self.assertEqual(len(chars), 30)
        self.assertEqual(chars[0x0C], {"key": "0c", "name": "Ryu"})
        for key in ("0c", "1e"):
            with urllib.request.urlopen(url + f"/api/char/{key}") as r:
                data = json.load(r)
            self.assertEqual(data["key"], key)
            self.assertIsNone(data["clips"])
            self.assertEqual(data["presets"], [])


if __name__ == "__main__":
    unittest.main()
