"""Testes do Model View 2 (tools/model_view2): decodificador do EX2 Plus, predefinicoes, servidor e frontend."""
import json
import re
import shutil
import struct
import subprocess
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
        self.assertIn('START = "0c"', (WEB / "app.js").read_text(encoding="utf-8"))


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
            for route in ("/api/export-pac", "/api/apply-evil"):      # so do alpha
                with self.assertRaises(LookupError):
                    M.post(None, route, {"key": "0c", "edits": {}})


class Frontend(unittest.TestCase):
    def test_no_culling_and_ex2_hands(self):
        js = (WEB / "view3d.js").read_text(encoding="utf-8")
        self.assertNotIn("enable(gl.CULL_FACE)", js)
        self.assertIn("disable(gl.CULL_FACE)", js)
        self.assertIn("HANDS = [[7, 6], [11, 11]]", js)
        self.assertIn("hands[k] + PART_SHIFT", js)

    def test_recorded_actions_do_not_add_the_root_motion_twice(self):
        for tool in ("model_view", "model_view2"):
            app = (TOOLS / tool / "web" / "app.js").read_text(encoding="utf-8")
            self.assertIn("root: travel && !clip ? t.root : [0, 0, 0]", app, tool)

    def test_no_alpha_features(self):
        html = (WEB / "index.html").read_text(encoding="utf-8")
        app = (WEB / "app.js").read_text(encoding="utf-8")
        for text in ("apply-evil", 'id="export"', "Exportar PAC", "Evil", "Magias e efeitos"):
            self.assertNotIn(text, html)
        for text in ("apply-evil", "/api/export-pac", "19e", "redirects"):
            self.assertNotIn(text, app)
        self.assertIn("Model View 2 — EX2 Plus", html)

    def test_features_of_model_view_1(self):
        html = (WEB / "index.html").read_text(encoding="utf-8")
        for el in ("action", "follow", "nobg", "shot-size", "import-tex", "clear-tex", "tex-info", "props"):
            self.assertIn(f'id="{el}"', html)
        ids = set(re.findall(r'id="([\w-]+)"', html)) | {"lang"}
        app = (WEB / "app.js").read_text(encoding="utf-8")
        self.assertEqual(set(re.findall(r'\$\("([\w-]+)"\)', app)) - ids, set())       # todo elemento usado existe
        js = (WEB / "view3d.js").read_text(encoding="utf-8")
        for text in ("setOver(rgba", "uUseOver", "opts.transparent"):
            self.assertIn(text, js)


class Languages(unittest.TestCase):
    """O i18n2.js junta as chaves do EX2 as do Model View 1; nomes de acoes gravadas sem portugues em ingles."""

    @staticmethod
    def run_i18n(clips):
        node = shutil.which("node")
        if not node:
            raise unittest.SkipTest("node nao encontrado")
        with tempfile.TemporaryDirectory() as tmp:              # no servidor os dois ficam na mesma pasta (a raiz)
            shutil.copy(TOOLS / "model_view" / "web" / "i18n.js", Path(tmp) / "i18n.js")
            shutil.copy(WEB / "i18n2.js", Path(tmp) / "i18n2.js")
            (Path(tmp) / "package.json").write_text('{"type":"module"}', encoding="utf-8")
            run = subprocess.run([node, str(TOOLS / "tests" / "i18n_names.mjs"), str(Path(tmp) / "i18n2.js")],
                                 input=json.dumps(clips), capture_output=True, text=True, encoding="utf-8", timeout=60)
        if run.returncode:
            raise AssertionError(run.stderr)
        return json.loads(run.stdout)

    def test_keys(self):
        keys = self.run_i18n([])["keys"]
        self.assertEqual(sorted(keys["pt"]), sorted(keys["en"]))
        have, prefixes, used = set(keys["pt"]), {k.split(".")[0] for k in keys["pt"]}, set()
        for f in ("index.html", "setup.html"):
            used |= set(re.findall(r'data-i18n(?:-[a-z-]+)?="([^"]+)"', (WEB / f).read_text(encoding="utf-8")))
        for f in ("app.js", "setup.js", "view3d.js"):
            text = (WEB / f).read_text(encoding="utf-8")
            used |= {k for k in re.findall(r'"([a-z]+(?:\.[a-z0-9]+)+)"', text) if k.split(".")[0] in prefixes}
        self.assertTrue({"props", "set.ex2", "bone.joints"} <= used)
        self.assertEqual(sorted(used - have), [])
        for code in re.findall(r'MVError\("(\w+)"', Path(M.__file__).read_text(encoding="utf-8")):
            self.assertIn("err." + code, have)

    def test_recorded_names_have_no_portuguese_in_english(self):
        clips = [{k: c[k] for k in ("chave", "grupo", "nome")}
                 for f in sorted((M.PROJECT / "local" / "model_view2" / "clips").glob("PL*.json"))
                 for c in json.loads(f.read_text(encoding="utf-8"))["clips"]]
        if not clips:
            self.skipTest("sem as acoes gravadas em local/model_view2/clips")
        words = re.compile(r"(?<![\w-])(fraco|médio|forte|recebendo|golpe|vitória|nocaute|andar|socos?|chutes?|pé|agachado|"
                           r"arremesso|segure|solte|pulo|defesa|dano|derrubado|corrida|recuo|parado|luta)(?![\w-])", re.I)
        self.assertEqual([n for n in self.run_i18n(clips)["names"] if words.search(n["en"]) or not n["en"].strip()], [])


class Clips(unittest.TestCase):
    def test_alternates_use_the_recording_of_the_base_fighter(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(M, "CLIPS", Path(tmp)):
            self.assertIsNone(M.load_clips("16"))
            (Path(tmp) / "PL16.json").write_text(json.dumps({"clips": [1], "postura": [768]}), encoding="utf-8")
            self.assertEqual(M.load_clips("16"), {"clips": [1], "rest": [768]})
            self.assertEqual(M.load_clips("1c"), M.load_clips("16"))


class Pack(unittest.TestCase):
    """Modo pacote (ModelView Ex2 Plus): tela do disco primeiro, depois so o cache; idioma no config.json."""

    def serve(self, setup=None):
        server = M.make_server(setup.pack if setup else None, 0, setup)
        self.addCleanup(lambda: (server.shutdown(), server.server_close(), setattr(M.Handler, "portable", None)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"

        def call(path, body=None):
            req = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json"} if body is not None else {})
            try:
                with urllib.request.urlopen(req) as res:
                    raw = res.read()
                    return res.status, json.loads(raw) if "json" in res.headers["Content-Type"] else raw.decode("utf-8")
            except urllib.error.HTTPError as exc:
                with exc:
                    return exc.code, json.loads(exc.read())
        return call

    def test_disc_screen_first_then_the_fighters(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(M, "DATA", Path(tmp)):
            call = self.serve(M.Setup(tmp))
            page = call("/")[1]
            self.assertIn("setup.js", page)
            self.assertIn("<title>ModelView Ex2 Plus</title>", page)
            self.assertEqual(call("/api/chars"), (200, []))
            self.assertEqual(call("/api/lang", {"lang": "en"}), (200, {"lang": "en"}))
            self.assertFalse(call("/api/setup/state")[1]["stale"])       # config so com o idioma nao e "versao velha"
            code, data = call("/api/setup/check", {"path": ""})
            self.assertEqual((code, data["code"]), (400, "disc_path_empty"))
            M.cache_write(Path(tmp) / "cache", "0c", {"key": "0c", "name": "Ryu"})
            cfg = {"version": M.CACHE_VERSION, "names": {"0c": "Ryu"}, "lang": "en"}
            M.write_text(Path(tmp) / "config.json", json.dumps(cfg))
            self.assertNotIn("setup.js", call("/")[1])
            self.assertEqual(call("/api/chars"), (200, [{"key": "0c", "name": "Ryu"}]))
            self.assertEqual(call("/api/char/0c")[1]["name"], "Ryu")
            self.assertEqual(call("/api/char/16")[0], 404)
            self.assertEqual(call("/api/info")[1], {"portable": True, "name": "ModelView Ex2 Plus"})
            M.write_text(Path(tmp) / "config.json", json.dumps({**cfg, "version": M.CACHE_VERSION - 1}))
            self.assertTrue(call("/api/setup/state")[1]["stale"])
            self.assertIn("setup.js", call("/")[1])

    def test_outside_the_pack(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(M, "DATA", Path(tmp)):
            call = self.serve()
            for path in ("/setup", "/setup.js", "/api/setup/state"):
                self.assertEqual(call(path)[0], 404)
            self.assertEqual(call("/api/setup/import", {"path": "x"})[0], 404)
            self.assertEqual(call("/api/info")[1], {"portable": False, "name": "Model View 2"})
            self.assertEqual(call("/api/lang"), (200, {"lang": None}))
            self.assertEqual(call("/api/lang", {"lang": "pt"}), (200, {"lang": "pt"}))
            self.assertEqual(json.loads((Path(tmp) / "lang.json").read_text(encoding="utf-8")), {"lang": "pt"})
            self.assertEqual(call("/api/lang", {"lang": "fr"})[1]["code"], "lang_invalid")
            self.assertEqual(call("/api/char/zz")[1]["code"], "unknown_fighter")
            self.assertIn("export const DICT", call("/i18n.js")[1])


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
                # pecas montadas pelo codigo do lutador, que entram na pele
                self.assertEqual(p["pieces"], {0x01: {"calca": 30}, 0x11: {"nuca": 12},
                                               0x1E: {"saia": 8, "rabo": 12}, 0x00: {"cabelo": 12, "faixa": 12}}.get(p["id"], {}))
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
        exe = self.lib.read(M.EXE)
        for polys, char_id in ((pants, 0x01), (nape, 0x11)):
            for pal, uvs, verts in C.as_skin(polys, C.rest_origins(exe, char_id)):
                self.assertEqual(len(uvs), len(verts))
                self.assertTrue(all(len(v) == 7 for v in verts))

    def test_hayate_skirt_and_ponytail(self):
        """Saia presa a pelve com a barra nas coxas; rabo de cavalo inteiro na cabeca, igual a conta do conversor."""
        import ex2_cloth as C
        import ex2_extra_cloth as XC
        import ex2_to_alpha as T
        exe, bones = self.lib.read(M.EXE), self.lib.payload("1e")["bones"]
        pieces = XC.viewer_pieces(self.lib, 0x1E, bones)
        self.assertEqual({k: {v[0] for _p, _uv, verts in polys for v in verts} for k, polys in pieces.items()},
                         {"saia": {12, 13, 16}, "rabo": {3}})
        raw = XC.hayate(self.lib.read(X.pac_path(0x1E)), self.lib.read("OVL/PL1E_1.OVL"), bones)
        links = {b: T.bone_matrix(*rest[:3], rest[3:]) for b, (_head, rest) in XC.VIRTUAL[0x1E].items()}
        for (_pal, _uv, got), (_p, _u, _owner, verts) in zip(pieces["rabo"], raw[8:], strict=True):
            for (_bone, *p), (b, *q) in zip(got, verts):
                want = T.apply(links[b], q) if b in links else q
                self.assertTrue(all(abs(x - y) <= .51 for x, y in zip(p, want)))
        # as normais da saia apontam para fora do eixo do corpo
        org = C.rest_origins(exe, 0x1E)
        skirt = [[[a + o for a, o in zip(v[1:4], org[v[0]])] + list(v[4:]) for v in verts]
                 for _pal, _uv, verts in C.as_skin(pieces["saia"], org)]
        points = [v for verts in skirt for v in verts]
        center = [sum(v[i] for v in points) / len(points) for i in range(3)]
        for verts in skirt:
            mid = [sum(v[i] for v in verts) / 4 - center[i] for i in range(3)]
            self.assertGreater(sum(a * b for a, b in zip(mid, verts[0][3:])), 0)
        self.assertEqual(XC.viewer_pieces(self.lib, 0x0C, bones), {})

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

    def test_alternates_have_the_animations_of_the_base_fighter(self):
        own = lambda k: [a for a in self.lib.payload(k)["anims"] if a["id"] >= 0x300]
        for alt, base in M.CLIPS_FROM.items():
            self.assertEqual(own(alt), own(base), alt)

    def test_recorded_position_already_has_the_root_motion(self):
        """Resshin-Kamaitachi do Hayate e Kyojinsenshu do Garuda: ate o ultimo tick gravado, a posicao
        anda o mesmo que o root da animacao."""
        for key, anim in (("1e", 0x31F), ("0b", 0x338)):
            path = M.PROJECT / "local" / "model_view2" / "clips" / f"PL{key.upper()}.json"
            if not path.is_file():
                self.skipTest("sem as acoes gravadas")
            rec = next(a for a in self.lib.payload(key)["anims"] if a["id"] == anim)
            clip = next(c for c in json.loads(path.read_text(encoding="utf-8"))["clips"] if anim in c["anim"])
            at = [i for i, a in enumerate(clip["anim"]) if a == anim]
            left, root = clip["fr"][at[-1]], 0
            for f in rec["frames"][1:]:
                ticks = max(1, f["t"])
                root += f["root"][2] * min(left, ticks) / ticks
                left -= min(left, ticks)
            self.assertGreater(abs(root), 1000)
            self.assertAlmostEqual(abs(clip["x"][at[-1]] - clip["x"][at[0]]), abs(root), delta=2)

    def test_recorded_frames_are_ticks_of_the_animation(self):
        """`fr` conta ticks desde o comeco da animacao: nas que repetem ou saltam, nao passa do ultimo, fora o
        0x325 do Shadow, que da 3 voltas inteiras sem zerar (o frontend da a volta). Nas que param,
        o contador segue com a ultima pose na tela (todas as `stop`; ex.: Skullomania 0x338, Bison 0x30A), e o frontend tambem a segura."""
        files = sorted((M.PROJECT / "local" / "model_view2" / "clips").glob("PL*.json"))
        if not files:
            self.skipTest("sem as acoes gravadas")
        for f in files:
            anims = {a["id"]: a for a in self.lib.payload(f.stem[2:].lower())["anims"]}
            for c in json.loads(f.read_text(encoding="utf-8"))["clips"]:
                for a, fr in zip(c["anim"], c["fr"]):
                    rec = anims.get(a)
                    if rec and rec["same"] is not None:
                        rec = anims[rec["same"]]
                    if (f.stem, a) == ("PL07", 0x325):
                        self.assertEqual((max(x for b, x in zip(c["anim"], c["fr"]) if b == a) + 1) % 21, 0)
                    elif rec and rec["end"] != "stop":
                        self.assertLessEqual(fr, sum(max(1, q["t"]) for q in rec["frames"][1:]), (f.stem, c["chave"], hex(a)))

    def test_import_job_fills_the_cache_with_the_direct_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            setup = M.Setup(tmp)
            setup.start(str(M.DISC))
            for _ in range(600):
                if setup.progress["state"] != "running":
                    break
                threading.Event().wait(0.2)
            self.assertEqual(setup.progress["state"], "done", setup.progress)
            self.assertEqual((setup.state()["ready"], setup.state()["count"]), (True, 30))
            self.assertEqual(setup.pack.roster(), self.lib.roster())
            for key in ("01", "0c", "1c"):
                self.assertEqual(setup.pack.payload(key), json.loads(json.dumps(self.lib.payload(key))))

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
            self.assertIn("clips", data)
            self.assertIsInstance(data["presets"], list)


class PublicPackage(unittest.TestCase):
    """O pacote do 2 e publico: do Model View 1 so vao as funcoes comuns e os textos sem os lutadores dos mods."""

    def setUp(self):
        sys.path.insert(0, str(TOOLS))
        import model_view_build
        self.build, self.one = model_view_build, TOOLS / "model_view"

    def test_common_parts_are_clean(self):
        source = (self.one / "model_view.py").read_text(encoding="utf-8")
        texts = (self.one / "web" / "i18n.js").read_text(encoding="utf-8")
        for original, clean in ((source, self.build.common_module(source)), (texts, self.build.common_texts(texts))):
            self.assertTrue(self.build.PRIVATE.search(original.encode("utf-8")))
            self.assertIsNone(self.build.PRIVATE.search(clean.encode("utf-8")))
        compile(self.build.common_module(source), "model_view.py", "exec")

    def test_scan_refuses_private_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "ok.txt").write_text("Sakura", encoding="utf-8")
            self.build.public_scan(Path(tmp))
            (Path(tmp) / "x.pyc").write_bytes(b"\x00Evil Sakura")
            with self.assertRaises(SystemExit):
                self.build.public_scan(Path(tmp))


if __name__ == "__main__":
    unittest.main()
