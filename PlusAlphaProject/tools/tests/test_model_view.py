"""Testes do Model View (tools/model_view): decodificador, predefinicoes, exportacao e servidor."""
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
sys.path[:0] = [str(TOOLS / "model_view"), str(TOOLS)]

import evil_sakura_recipe as R  # noqa: E402
import formats as F  # noqa: E402
import model_view as M  # noqa: E402
import moves as MV  # noqa: E402
import record_moves as RM  # noqa: E402
import xc_probe as XP  # noqa: E402

IMPORTS_READY = M.DISC.is_file() and M.DISC_EX2.is_file()
RYU_NAMES = ("Hado-Ken", "Shoryu-Ken", "Tatsumaki", "Shinku-Hado-Ken", "Shinku-Tatsumaki", "Sempu-Kyaku")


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


class Moves(unittest.TestCase):
    def test_glyph_signatures(self):
        self.assertEqual(MV.glyph_signature([0x07, 0x05, 0x00]), (False, "236", "P"))
        self.assertEqual(MV.glyph_signature([0x07, 0x0B, 0x05, 0x01]), (False, "23623", "K"))
        self.assertEqual(MV.glyph_signature([0x13, 0x07, 0x05, 0x00]), (True, "236", "P"))
        self.assertEqual(MV.glyph_signature([0x09, 0x05, 0x00, 0x00, 0x00, 0x12, 0x01]), (False, "623", "PPP"))
        self.assertEqual(MV.glyph_signature([0x0C, 0x27, 0x0D, 0x05, 0x00]), (False, "4~6", "P"))
        self.assertEqual(MV.glyph_signature([0x0D, 0x05, 0x03, 0x01]), (False, "6", "MK"))
        self.assertEqual(MV.glyph_signature([0x26, 0x01, 0x2A]), (False, "rep", "K"))   # aperte varias vezes
        self.assertIsNone(MV.glyph_signature([0x26, 0x2A]))

    def test_command_signatures_match_the_glyphs(self):
        cases = [({"tipo": "motion", "passos": [2, 3, 6], "botoes": ["LP", "MP", "HP"]}, (False, "236", "P")),
                 ({"tipo": "motion3", "passos": [4, 2, 1], "botoes": ["LK", "MK", "HK"]}, (False, "421", "KKK")),
                 ({"tipo": "carga", "passos": [4, 6], "botoes": ["LP"], "quadros": [60]}, (False, "4~6", "P")),
                 ({"tipo": "repetir", "passos": [], "botoes": ["LK", "MK", "HK"]}, (False, "rep", "K")),
                 ({"tipo": "giro", "passos": [6, 3, 2, 1, 4, 7, 8, 9] * 2, "botoes": ["LP"]}, (False, "360360", "P"))]
        for cmd, sig in cases:
            self.assertEqual(MV.command_signature(cmd), sig)

    def test_trimming(self):
        rows = {k: [] for k in ("anim", "fr", "tk", "x", "y", "z", "ry")}
        for a in [5, 5, 5, 9, 9, 8, 5] + [5] * 30:
            for k in rows:
                rows[k].append(a if k == "anim" else 0)
        self.assertEqual(RM.trim(rows, {5})["anim"], [5, 5, 5, 9, 9, 8] + [5] * 12)
        self.assertEqual(RM.trim(rows, {5}, keep_idle=True)["anim"], rows["anim"])
        self.assertEqual(RM.trim_start(RM.trim(rows, {5}), {5})["anim"][:4], [5, 5, 5, 9])
        self.assertEqual(RM.cut({**rows, "anim": [0x999, 0x999, 5, 9, 0x999]}, {5, 9})["anim"], [5, 9])

    def test_repeats_are_dropped(self):
        def clip(name, group, anims):
            return {"nome": name, "grupo": group, "lado": 0, "anim": anims}
        clips = [clip("Soco", "Golpes normais", [1, 7]), clip("Hado-Ken", "Especiais", [1, 3]),
                 clip("Golpe 456 + soco", "Especiais", [1, 7]), clip("Golpe 623 + 3 socos", "Especiais", [3]),
                 clip("Golpe 24 + chute", "Especiais", [4]), clip("Zankuu-Hado-Ken", "Especiais", [7])]
        keep, gone = RM.drop_repeats(clips, {1})
        self.assertEqual([c["nome"] for c in keep], ["Soco", "Hado-Ken", "Golpe 24 + chute"])
        self.assertEqual(gone, ["Golpe 456 + soco", "Golpe 623 + 3 socos", "Zankuu-Hado-Ken"])


@unittest.skipUnless(M.DISC.is_file(), "disco ausente")
class RealDisc(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib = M.Library()

    def test_every_fighter_decodes(self):
        for key in self.lib.keys():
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

    def test_official_names_and_plan(self):
        exe = self.lib.read("SLUS_005.48")
        ryu = {m["nome"]: m for m in MV.movelist(exe, 0x0C)}
        self.assertEqual(MV.glyph_signature(ryu["Hado-Ken"]["icones"]), (False, "236", "P"))
        self.assertEqual(ryu["Shinku-Hado-Ken"]["tipo"], "super")
        akuma = {m["nome"]: MV.glyph_signature(m["icones"]) for m in MV.movelist(exe, 0x10)}
        self.assertEqual(akuma["Shakunetsu-Hado-Ken"], (False, "63214", "P"))
        self.assertEqual(akuma["Zankuu-Hado-Ken"], (True, "236", "P"))
        for cid in range(26):
            with self.subTest(cid):
                acts = MV.plan(exe, self.lib.read(f"OVL/PL{cid:02X}_1.OVL"), cid)
                self.assertEqual(len({a["chave"] for a in acts}), len(acts))
                self.assertTrue(all(a["passos"] and a["estado"] in ("luta", "barra") for a in acts))
        names = {a["nome"] for a in MV.plan(exe, self.lib.read("OVL/PL0C_1.OVL"), 0x0C)}
        self.assertTrue({"Pulo vertical", "Hado-Ken (fraco)", "Shoryu-Ken (forte)", "Shinku-Hado-Ken (fraco)",
                         "Sempu-Kyaku"} <= names)
        evil = RM.evil_actions(exe)
        links = {a["chave"]: a for a in evil if a["chave"].startswith("evil_link")}            # combos de docs/LINKS.md
        self.assertEqual({k: (a["nome"], a["grupo"], a["olhar"]) for k, a in links.items()},
                         {"evil_link": ("LP, LK, Shouou-Ken", "Especiais", ["p1", "p2"]),
                          "evil_link_haru": ("LP, LK, Shouou-Ken, Haru-Ichiban", "Supers", ["p1", "p2"])})
        self.assertEqual([b for _d, b, _n in links["evil_link_haru"]["passos"] if b], [["LP"], ["LK"], ["HP"], ["HK"]])
        self.assertEqual([a["nome"] for a in evil if a["chave"] not in links][::3],
                         ["Asyura-Senku(forwards) (socos)", "Asyura-Senku(backwards) (chutes)", "Zankuu-Hado-Ken (forte)",
                          "Shakunetsu-Hado-Ken (forte)"])
        shk = [a for a in evil if a["nome"].startswith("Shakunetsu")]
        self.assertEqual([a["nome"] for a in shk], [f"Shakunetsu-Hado-Ken ({f})" for f in ("fraco", "médio", "forte")])
        for a, b in zip(shk, ("LP", "MP", "HP")):
            self.assertEqual([d for d, _btn, _n in a["passos"]][:5], [6, 3, 2, 1, 4])      # 63214
            self.assertIn(b, [x for _d, btn, _n in a["passos"] for x in btn])
            self.assertEqual((a["grupo"], a["estado"], a["comando"]), ("Especiais", "barra", "63214 + soco"))
        self.assertEqual(len({a["chave"] for a in MV.plan(exe, self.lib.read("OVL/PL19_1.OVL"), 0x19) + evil}),
                         len(MV.plan(exe, self.lib.read("OVL/PL19_1.OVL"), 0x19)) + len(evil))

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


class Variants(unittest.TestCase):
    def test_keys_of_the_recorder(self):
        self.assertEqual(RM.parse_key("19E")[:2], ("19E", 0x19))
        self.assertEqual(RM.parse_key("0cs")[:2], ("0CS", 0x0C))
        self.assertEqual(RM.parse_key("0E")[:2], ("0E", 0x0E))                 # Chun-Li, nao e variante
        self.assertIsNone(RM.parse_key("0E")[2])
        self.assertEqual(RM.parse_key("e")[:2], ("0E", 0x0E))
        self.assertEqual(RM.parse_key("7")[:2], ("07", 7))
        self.assertEqual(RM.parse_key(" 0C ")[:2], ("0C", 0x0C))
        self.assertEqual(RM.parse_key("19E")[2]["contador"], "evil_sakura.selected")
        self.assertEqual(RM.parse_key("0CS")[2]["contador"], "sagat.selected")
        self.assertEqual(RM.parse_key("01h")[:2], ("01H", 0x01))
        self.assertEqual(RM.parse_key("08b")[:2], ("08B", 0x08))
        self.assertEqual(RM.parse_key("00k")[:2], ("00K", 0x00))
        self.assertEqual({k: (v["slot"], v["contador"]) for k, v in RM.VARIANTS.items()},
                         {k: (v["slot"], v["contador"]) for k, v in XP.VARIANTS.items()})     # os mesmos do robo do mod
        for bad in ("1A", "ZZ", "0CE", "19S", "123", "01B", "08H"):
            with self.assertRaises(ValueError):
                RM.parse_key(bad)

    def test_only_replaces_the_asked_actions_in_place(self):
        clip = lambda key, tag, group="Supers": {"chave": key, "grupo": group, "tag": tag}
        old = [clip("a", 0), clip("b", 0), clip("b_p2", 0), clip("fim_round0", 0, "Fim de round")]
        got = RM.merge_only(old, [clip("b", 1), clip("b_p2", 1), clip("n", 1)], ("b", "n"))
        self.assertEqual([(c["chave"], c["tag"]) for c in got],
                         [("a", 0), ("b", 1), ("b_p2", 1), ("n", 1), ("fim_round0", 0)])
        self.assertEqual(RM.merge_only(old, [], ("b",)), old)                    # nao saiu: fica a gravacao antiga

    def test_import_keys_and_clips(self):
        self.assertEqual(M.KEYS[-5:], ["19e", "0cs", "01h", "08b", "00k"])
        self.assertEqual([M.char_name(k) for k in ("01h", "01", "08b", "08", "00k", "00")],
                         ["Hayate", "Hokuto", "Blanka", "C. Jack", "Kairi X2", "Kairi"])
        self.assertEqual(M.need_key("0cs"), "0cs")
        self.assertEqual(M.char_name("0cs"), "Sagat")
        self.assertEqual(M.char_name("19e"), "Evil Sakura")
        self.assertEqual(M.char_name("0c"), "Ryu")
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(M, "DATA", Path(tmp)):
            clips = Path(tmp) / "clips"
            clips.mkdir()
            (clips / "PL0C.json").write_text(json.dumps({"clips": [{"nome": "Hado-Ken"}]}), encoding="utf-8")
            (clips / "PL19.json").write_text(json.dumps({"clips": [{"nome": "Sakura"}]}), encoding="utf-8")
            (clips / "PL01.json").write_text(json.dumps({"clips": [{"nome": "Hokuto"}]}), encoding="utf-8")
            for key in M.IMPORTS:
                self.assertIsNone(M.load_clips(key))                         # nunca a gravacao do dono do slot
            self.assertEqual(M.load_clips("19e")["clips"][0]["nome"], "Sakura")        # a Evil Sakura cai na da Sakura
            (clips / "PL0CS.json").write_text(json.dumps({"clips": [{"nome": "Tiger Shot"}]}), encoding="utf-8")
            self.assertEqual(M.load_clips("0cs")["clips"][0]["nome"], "Tiger Shot")

    def test_imports_hidden_without_the_ex2_disc(self):
        lib = M.Library(disc_ex2=Path(tempfile.gettempdir()) / "nao-existe.bin")
        self.assertFalse(set(M.IMPORTS) & set(lib.keys()))
        self.assertIn("19e", lib.keys())

    def test_pose_tokens_become_real_poses(self):
        A = M.ex2_to_alpha().A
        pose = bytes(range(1, 83))
        # um registro de dois quadros e um terminador "para": cabecalho de 8 bytes, 8 bytes por quadro
        rec = struct.pack("<HHI", 1, 0, 0) + struct.pack("<HBBI", 4, 0, 0, A.POSE_TOKEN | 0) \
            + struct.pack("<HBBI", 4, 0x17, 0, A.POSE_TOKEN | 1) + struct.pack("<HBBI", 0, 0, 0, 0x08000000)
        sec0 = struct.pack("<2I", 8, A.INDEX_END) + rec
        poses = [pose, pose[:79][::-1]]               # primeiro quadro: posicao em s16 (6 bytes); o segundo, s8 (3)
        bank = M.materialize_bank(sec0, poses)
        (anim,) = F.decode_bank(bank, 0, 0x300)
        self.assertEqual([f["h"] for f in anim["frames"]], [[0, 0], [1, 7]])
        self.assertEqual(anim["frames"][0]["rot"], F.decode_angles(poses[0], 6))
        self.assertEqual(anim["frames"][1]["rot"], F.decode_angles(poses[1], 3))
        self.assertEqual(anim["end"], "stop")


class ImportedFighter:
    """Contrato comum aos lutadores do EX2 (M.IMPORTS); cada subclasse diz a chave e o que e proprio do lutador."""
    KEY = PARTS = None
    TEXTURE = "aplicada"
    MOVES, SUPERS, ABSENT = {}, set(), ()
    REAL_ANIMS = 50                                                 # animacoes convertidas, sem os apelidos: mais que isto
    SAME_FIGHTER = False                                            # o Kairi: mesmo lutador do slot, com o mesmo esqueleto e ids

    @classmethod
    def setUpClass(cls):
        cls.lib = M.Library()
        cls.ex2_id, cls.slot = M.IMPORTS[cls.KEY]["ex2"], M.IMPORTS[cls.KEY]["slot"]
        cls.p = cls.lib.payload(cls.KEY)
        cls.sg = cls.lib.imported(cls.KEY)
        cls.bones = [b for b in cls.p["bones"] if "rest" not in b]                  # sem os elos do rabo de cavalo

    def test_disc_constant_matches_the_converter(self):
        self.assertEqual(M.DISC_EX2, M.ex2_to_alpha().DISC_E)

    def test_payload_has_three_costumes_and_the_fighters_skeleton(self):
        T, p = M.ex2_to_alpha(), self.p
        self.assertEqual((p["key"], p["id"], p["name"], p["cloth"], p["edits"]),
                         (self.KEY, self.slot, M.IMPORTS[self.KEY]["name"], None, {}))
        self.assertIn(self.KEY, self.lib.keys())
        self.assertEqual(sorted(p["textures"]), sorted((*F.COSTUMES, F.FX_SECTION)))
        for sec in F.COSTUMES:
            t = p["textures"][sec]
            self.assertEqual((t["width"], t["height"], len(t["palettes"])), (256, 256, 256))
            self.assertEqual(len(base64_bytes(t["texels"])), 256 * 256)
        # as roupas tem paletas diferentes (cada build leva so a TIM da propria roupa)
        pals = [p["textures"][s]["palettes"] for s in F.COSTUMES]
        self.assertNotEqual(pals[0], pals[1])
        self.assertNotEqual(pals[1], pals[2])
        self.assertEqual([i["textura"] for i in self.sg["infos"]], [self.TEXTURE] * 3)     # a pintura do dono do projeto
        self.assertEqual(len(p["parts"]), self.PARTS)
        self.assertGreater(sum(map(len, p["parts"])), 500)
        own = T.X.decode_skeleton(self.lib.read_ex2(T.EXE_E), self.ex2_id)
        self.assertEqual([(b["parent"], b["offset"]) for b in self.bones], [(b["parent"], b["offset"]) for b in own])
        slot = F.decode_skeleton(self.lib.read("SLUS_005.48"), self.slot)
        self.assertEqual([b["part"] for b in self.bones], [b["part"] for b in slot][:len(self.bones)])
        same = [b["offset"] for b in self.bones] == [b["offset"] for b in slot][:len(self.bones)]
        self.assertEqual(same, self.SAME_FIGHTER)
        self.assertTrue(all(b["part"] is None or b["part"] < len(p["parts"]) for b in p["bones"]))

    def matrices(self):
        """Matrizes da pose de referencia, com os elos de rotacao fixa."""
        T = M.ex2_to_alpha()
        ex2_pac = self.lib.read_ex2(T.X.pac_path(self.ex2_id))
        ref = T.STANCES.get(self.ex2_id, T.STANCE)
        mats = T.pose_matrices(self.p["bones"], next(a for a in T.X.decode_anims(ex2_pac) if a["id"] == ref)["frames"][0])
        for i, b in enumerate(self.p["bones"]):
            if "rest" in b:
                mats[i] = T.mul(mats[b["parent"]], T.bone_matrix(*b["rest"], b["offset"]))
        return mats

    def cloth_rows(self):
        return 0                                                    # vertices dinamicos das pecas montadas por codigo

    def test_joint_skin_matches_the_plugin_and_the_stance(self):
        """Pele das juntas: um vertice dinamico por vertice da pele que segue outro osso que o do bloco
        (ex2_fighter.c, skin_add), e na postura a posicao recalculada coincide com a estatica."""
        T = M.ex2_to_alpha()
        sg, rows = self.sg, self.p["skin"]
        ex2_pac = self.lib.read_ex2(T.X.pac_path(self.ex2_id))
        bones = self.p["bones"]
        bone_parts = [0xFF if b["part"] is None else b["part"] for b in bones]
        mats = self.matrices()
        expected = self.cloth_rows()
        for _pal, _uvs, verts in T.X.decode_mesh(ex2_pac)[1]:
            used = {v[0] for v in verts}
            target = min(used, key=lambda b: (bone_parts[b] == 0xFF, T.depth(bones, b), b))      # como no plugin
            expected += sum(v[0] != target for v in verts)
        self.assertGreater(expected, 100)
        self.assertEqual(len(rows), expected)
        self.assertEqual(len({(r[0], r[1], r[2]) for r in rows}), len(rows))                     # sem repeticao
        for part, poly, k, target, src, x, y, z, nx, ny, nz in rows:
            self.assertNotEqual(src, target)
            self.assertEqual(bones[target]["part"], part)
            code, _uvs, _pal, _cols, verts, norms = sg["parts"][part][poly]
            self.assertIn((code, len(verts)), ((0x34, 3), (0x3C, 4)))
            there = T.apply(T.mul(T.inverse(mats[target]), mats[src]), (x, y, z))
            for got, want in zip(there, verts[k]):
                self.assertAlmostEqual(got, want, delta=1.0)
            back = T.apply(T.mul(T.inverse(mats[target]), mats[src]), (nx, ny, nz), translate=False)
            for got, want in zip(back, norms[k]):
                self.assertAlmostEqual(got, want, delta=2.0)
        json.dumps(self.p["skin"])
        self.assertNotIn("skin", self.lib.payload(self.KEY[:2]))                                # o dono do slot nao muda

    def test_bank_matches_decode_tokens_frame_by_frame(self):
        A = M.ex2_to_alpha().A
        pac, info = self.sg["pacs"][0], self.sg["infos"][0]
        table = M.pac_sections(pac)
        tokens = {a["id"]: a for a in A.decode_tokens(pac[table[0]:table[1]], info["poses"])}
        anims = {a["id"]: a for a in self.sg["anims"]}
        self.assertEqual(set(tokens), set(anims))
        real = 0
        for i, a in anims.items():
            t = tokens[i]
            if a["same"] is not None:
                self.assertEqual(tokens[a["same"]]["frames"], t["frames"], hex(i))
                continue
            real += 1
            self.assertEqual(len(a["frames"]), len(t["frames"]), hex(i))
            self.assertEqual(a["interp"], bool(t["flags"] & 2))
            self.assertEqual(a["move"], bool(t["flags"] & 1))
            self.assertEqual(a["end"], {0x08000000: "stop", 0x08000001: "loop", 0x08000002: "jump"}[t["end"]])
            self.assertEqual(a["target"], t["target"])
            move = 6 if a["move"] else 0
            for k, (f, (dur, hands, data)) in enumerate(zip(a["frames"], t["frames"])):
                self.assertEqual(f["h"], [hands >> 4, hands & 15], (hex(i), k))
                self.assertEqual(f["t"], dur if a["interp"] else 1)
                skip = (move + 6) if k == 0 else (move // 2 + 3)
                self.assertEqual(f["rot"], F.decode_angles(data, skip), (hex(i), k))
                fmt = ">3h" if k == 0 else ">3b"
                size = struct.calcsize(fmt)
                self.assertEqual(f["root"], list(struct.unpack_from(fmt, data, 0)) if a["move"] else [0, 0, 0])
                self.assertEqual(f["pos"], list(struct.unpack_from(fmt, data, size if a["move"] else 0)))
        self.assertGreater(real, self.REAL_ANIMS)

    def test_payload_animations_and_redirects(self):
        ids = [a["id"] for a in self.p["anims"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn(0x100, ids)
        self.assertIn(0x300, ids)
        common = {a["id"] for a in F.decode_common(self.lib.read("STG2/S00D.PAC"))}
        self.assertTrue(common <= set(ids))
        r = self.p["redirects"]
        self.assertEqual(bool(r), not self.SAME_FIGHTER)
        self.assertTrue(all(isinstance(x, list) and len(x) == 2 and all(isinstance(v, int) for v in x) for x in r))
        self.assertEqual(r, sorted(r))
        self.assertEqual(dict(map(tuple, r)), self.sg["infos"][0]["redirects"])
        json.dumps(self.p)                                          # tudo serializavel
        for a in self.p["anims"]:
            for f in a.get("frames", []):
                for value, base in zip(f["h"], F.HAND_BASE):
                    self.assertLess(base + value if value < 4 else value, len(self.p["parts"]))

    def test_export_writes_one_pac_per_edited_costume(self):
        fighter = M.IMPORTS[self.KEY]
        name = f"P{self.slot:02X}_{fighter.get('tag', fighter['name'].lower())}_roupa"
        with tempfile.TemporaryDirectory() as tmp:
            paths = M.export_import(self.KEY, self.lib.export_pacs(self.KEY), {F.COSTUMES[1]: {5: 0x1234}, F.FX_SECTION: {2: 0x4321}}, Path(tmp))
            self.assertEqual([Path(x).name for x in paths], [name + "2.PAC"])
            out, base = Path(paths[0]).read_bytes(), self.sg["pacs"][1]
            clut3, clut4 = F.tim_layout(base, 3)[0], F.tim_layout(base, 4)[0]
            diff = {i for i in range(len(base)) if base[i] != out[i]}
            self.assertTrue(diff and diff <= {clut3 + 10, clut3 + 11, clut4 + 4, clut4 + 5})
            self.assertEqual([Path(x).name for x in M.export_import(self.KEY, self.sg["pacs"], {}, Path(tmp))], [name + "1.PAC"])

    def test_plan_has_his_moves_and_none_of_the_slot_owner(self):
        acts = RM.import_actions(self.lib, self.KEY)
        keys = [a["chave"] for a in acts]
        self.assertEqual(len(keys), len(set(keys)))
        names = {a["nome"].rsplit(" (", 1)[0]: a for a in reversed(acts)}
        for name, cmd in self.MOVES.items():
            self.assertEqual(names[name]["comando"], cmd, name)
            self.assertEqual(names[name]["estado"], "barra")
        self.assertIn("Guard Break", names)
        self.assertNotIn("Excel", " ".join(names))
        owner = {m["nome"] for m in MV.movelist(self.lib.read("SLUS_005.48"), self.slot)}
        self.assertTrue(owner)
        if self.SAME_FIGHTER:                                       # golpes com o mesmo nome nos dois jogos
            owner = {o for o in owner if not any(o in name for name in (*self.MOVES, "Guard Break"))}
        for a in acts:
            for other in (*owner, *self.ABSENT):
                self.assertNotIn(other, a["nome"])
        self.assertTrue({"Pulo vertical", "Parado", "Arremesso para a frente (HP)"} <= {a["nome"] for a in acts})
        self.assertEqual({a["nome"].rsplit(" (", 1)[0] for a in acts if a["grupo"] == "Supers"}, self.SUPERS)


@unittest.skipUnless(IMPORTS_READY, "discos do alpha e do EX2 ausentes")
class SagatInModelView(ImportedFighter, unittest.TestCase):
    KEY, PARTS = "0cs", 20
    MOVES = {"Tiger Fake": "421 + soco", "Tiger Shot": "236 + soco", "Ground Tiger Shot": "236 + chute",
             "Tiger Blow": "623 + soco", "Tiger Crush": "623 + chute", "Tiger Cannon": "236236 + soco",
             "Tiger Raid": "214214 + chute", "Tiger Cyclone": "236236 + chute",
             "Tiger Storm": "236236 + 3 socos (nível 3)"}
    SUPERS = {"Tiger Cannon", "Tiger Raid", "Tiger Cyclone", "Tiger Storm"}
    ABSENT = (*RYU_NAMES, "Ground Tiger Cannon")

    def test_same_skeleton_tree_as_ryu(self):
        ryu = F.decode_skeleton(self.lib.read("SLUS_005.48"), 0x0C)
        self.assertEqual([(b["parent"], b["part"]) for b in self.p["bones"]], [(b["parent"], b["part"]) for b in ryu])
        self.assertIn(0x317, [a["id"] for a in self.p["anims"]])                                # Tiger Shot

    def test_tiger_storm_is_also_recorded_connecting(self):
        storm = [a for a in RM.import_actions(self.lib, self.KEY) if a["nome"].startswith("Tiger Storm")]
        self.assertEqual([(a["nome"], a["olhar"]) for a in storm],
                         [("Tiger Storm", ["p1"]), ("Tiger Storm (acertando)", ["p1", "p2"])])


@unittest.skipUnless(IMPORTS_READY, "discos do alpha e do EX2 ausentes")
class HayateInModelView(ImportedFighter, unittest.TestCase):
    KEY, PARTS = "01h", 23
    MOVES = {"Enrakushishou": "6 + soco forte", "Kamaitachi": "236 + soco", "Oborozuki": "236 + chute",
             "Hisen-Zan": "623 + soco", "Shiraha-Tenjin": "421 + soco", "Resshin-Kamaitachi": "236236 + soco",
             "Raizan-Sho": "236236 + chute", "Tsumujikagero-Kyoku": "no ar, 214214 + soco",
             "Orochi-Fujin": "214214 + 3 socos (nível 3)", "Kagura-Houzan": "no ar, 2 + soco médio"}
    SUPERS = {"Resshin-Kamaitachi", "Raizan-Sho", "Tsumujikagero-Kyoku", "Orochi-Fujin"}

    def cloth(self):
        T = M.ex2_to_alpha()
        return T.EC.CLOTH[0x1E](self.lib.read_ex2(T.X.pac_path(0x1E)), self.lib.read_ex2("OVL/PL1E_1.OVL"), self.bones)

    def cloth_rows(self):
        return sum(v[0] != target for _pal, _uvs, target, verts in self.cloth() for v in verts)

    def test_swords_skirt_and_ponytail(self):
        bones, parts = self.p["bones"], self.p["parts"]
        self.assertEqual([bones[i]["parent"] for i in (19, 20)], [7, 11])                       # uma espada em cada mao
        self.assertTrue(all(parts[bones[i]["part"]] for i in (19, 20)))
        links = [b for b in bones if "rest" in b]
        self.assertEqual([(b["parent"], b["part"]) for b in links], [(3, None)] * 2)             # elos do rabo, na cabeca
        rows = [r for r in self.p["skin"] if len(parts[r[0]][r[1]][4]) == 4]
        self.assertEqual({r[4] for r in rows}, {13, 16, 21, 22})                                 # coxas (saia) e elos (rabo)
        self.assertEqual({r[3] for r in rows}, {12, 3})                                          # presos a pelve e a cabeca


@unittest.skipUnless(IMPORTS_READY, "discos do alpha e do EX2 ausentes")
class BlankaInModelView(ImportedFighter, unittest.TestCase):
    KEY, PARTS = "08b", 21
    MOVES = {"Rock Rush": "6 + soco médio", "Amazon River Run": "3 + soco forte", "Surprise Forward": "3 chutes",
             "Surprise Back": "4 + 3 chutes", "Electricity": "soco repetido", "Rolling Attack": "segure 4, 6 + soco",
             "Vertical Rolling Attack": "segure 2, 8 + chute", "Back Step Rolling": "segure 4, 6 + chute",
             "Ground Shave Rolling": "segure 4, 64~6 + soco", "Beast Hurricane": "no ar, 236236 + soco",
             "Jungle Beat": "segure 4, 64~6 + chute", "Super Electricity": "236236 + 3 chutes (nível 3)"}
    SUPERS = {"Ground Shave Rolling", "Beast Hurricane", "Jungle Beat", "Super Electricity"}

    def test_no_bat_and_only_heavy_throws(self):
        self.assertEqual(len(self.p["bones"]), 19)                                               # sem o taco do C. Jack
        throws = {a["chave"] for a in RM.import_actions(self.lib, "08b") if a["grupo"] == "Arremessos"}
        self.assertEqual(throws, {"arremesso6_HP", "arremesso6_HK", "arremesso4_HP", "arremesso4_HK"})


class KairiInModelView(ImportedFighter, unittest.TestCase):
    KEY, PARTS, REAL_ANIMS, SAME_FIGHTER = "00k", 20, 45, True
    MOVES = {"Ryobu": "6 + chute médio", "Ryujin-Kyaku": "no ar, 2 + chute médio", "Forward Maku-Shihai": "623 + 3 socos",
             "Backward Maku-Shihai": "421 + 3 socos", "Shinki-Hatsudou": "236 + soco", "Maryu-Rekkou": "623 + soco",
             "Mouryo-Kasen": "214 + chute",
             "Shinki-Hatsudou-Kai": "no ar, 236236 + soco", "Sairou-Kyoushu": "214214 + soco",
             "Garyu-Messhu": "no ar, 236236 + chute", "Kyouja-Renbu": "LP LP 6 LK HP (nível 3)",
             "Shouki-Hatsudou": "236236 + 3 socos (nível 3)"}
    SUPERS = {"Shinki-Hatsudou-Kai", "Sairou-Kyoushu", "Garyu-Messhu", "Kyouja-Renbu", "Shouki-Hatsudou"}


def base64_bytes(text):
    import base64
    return base64.b64decode(text)


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(IMPORTS_READY, "precisa dos discos do alpha e do EX2")
class PortablePack(unittest.TestCase):
    """Modo pacote (ModelView Ex Plus): verificacao de disco, cache igual ao payload direto e telas."""

    @classmethod
    def setUpClass(cls):
        cls.lib = M.Library()

    def test_disc_check_accepts_the_right_disc_and_refuses_the_other(self):
        a = M.verify_disc("alpha", M.DISC)
        self.assertEqual(a["sha256"], M.DISC_SPECS["alpha"]["sha256"])
        self.assertEqual(M.verify_disc("ex2", M.DISC_EX2)["sha256"], M.DISC_SPECS["ex2"]["sha256"])
        with self.assertRaisesRegex(ValueError, r"Este não é o disco do Street Fighter EX2 Plus \(USA\)"):
            M.verify_disc("ex2", M.DISC)
        with self.assertRaisesRegex(ValueError, r"Este não é o disco do Street Fighter EX Plus Alpha \(USA\)"):
            M.verify_disc("alpha", M.DISC_EX2)
        with self.assertRaises(ValueError):
            M.verify_disc("alpha", "")
        with self.assertRaises(ValueError):
            M.verify_disc("alpha", Path(tempfile.gettempdir()) / "nao-existe.cue")

    def test_cue_resolves_the_bin_and_other_files_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            cue = Path(tmp) / "disco.cue"
            cue.write_text(f'FILE "{M.DISC}" BINARY\n  TRACK 01 MODE2/2352\n', encoding="utf-8")
            self.assertEqual(Path(M.verify_disc("alpha", cue)["bin"]), M.DISC.resolve())
            junk = Path(tmp) / "lixo.bin"
            junk.write_bytes(bytes(2352 * 20))
            with self.assertRaisesRegex(ValueError, "Este não é o disco"):
                M.verify_disc("alpha", junk)
            junk.write_bytes(bytes(2048 * 20))
            with self.assertRaisesRegex(ValueError, "2352"):
                M.verify_disc("alpha", junk)

    def test_cache_equals_the_direct_payload(self):
        lib = M.Library()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "cache"
            keys = ("0c", "19e", *M.IMPORTS)
            for key in keys:
                M.cache_write(folder, key, lib.payload(key), lib.export_pacs(key))
            M.write_text(Path(tmp) / "config.json", json.dumps({"version": M.CACHE_VERSION, "keys": list(keys)}))
            pack = M.PackLibrary(tmp)
            self.assertEqual(pack.keys(), [k for k in M.KEYS if k in keys])
            for key in keys:
                with self.subTest(key):
                    direct = json.loads(json.dumps(lib.payload(key), ensure_ascii=False))
                    self.assertEqual(pack.payload(key), direct)
            self.assertEqual(pack.export_base("19e"), lib.evil()[2])
            self.assertEqual(pack.export_base("0c"), lib.pac("0c"))
            for key in M.IMPORTS:
                self.assertEqual(pack.export_pacs(key), lib.imported(key)["pacs"])
            with tempfile.TemporaryDirectory() as out:
                paths = M.export_import("0cs", pack.export_pacs("0cs"), {F.COSTUMES[1]: {5: 0x1234}}, Path(out))
                self.assertEqual([Path(p).name for p in paths], ["P0C_sagat_roupa2.PAC"])
            M.write_text(Path(tmp) / "config.json", json.dumps({"version": 0, "keys": list(keys)}))
            self.assertEqual(pack.keys(), [])             # versao do programa mudou: pede nova importacao
            self.assertTrue(pack.stale())

    def test_import_job_alpha_only_has_no_ex2_fighters(self):
        with tempfile.TemporaryDirectory() as tmp:
            setup = M.Setup(tmp)
            setup.start(str(M.DISC), "")
            for _ in range(600):
                if setup.progress["state"] != "running":
                    break
                threading.Event().wait(0.2)
            self.assertEqual(setup.progress["state"], "done", setup.progress)
            st = setup.state()
            self.assertTrue(st["ready"])
            self.assertEqual(st["count"], 27)
            self.assertFalse(st["has_ex2"])
            cfg = json.loads((Path(tmp) / "config.json").read_text(encoding="utf-8"))
            self.assertEqual(cfg["alpha"]["sha256"], M.DISC_SPECS["alpha"]["sha256"])
            self.assertIsNone(cfg["ex2"])

    def test_evil_source_files_match_the_recipe_loader(self):
        try:
            expected = R.load_files()
        except (ImportError, SystemExit):
            self.skipTest("coletor de rotas indisponivel")
        self.assertEqual(M.evil_source_files(M.DISC), expected)

    def test_server_asks_for_the_discs_first_then_serves_the_fighters(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(M, "DATA", Path(tmp)):
            setup = M.Setup(tmp)
            server = M.make_server(setup.pack, 0, setup)
            self.addCleanup(lambda: (server.shutdown(), server.server_close(), setattr(M.Handler, "portable", None)))
            threading.Thread(target=server.serve_forever, daemon=True).start()
            url = f"http://127.0.0.1:{server.server_port}"
            get = lambda p: urllib.request.urlopen(url + p).read()
            self.assertIn(b"setup.js", get("/"))
            self.assertIn(b"<title>ModelView Ex Plus</title>", get("/"))
            self.assertEqual(json.loads(get("/api/chars")), [])
            M.cache_write(Path(tmp) / "cache", "0c", {"key": "0c", "name": "Ryu"}, [b"x"])
            M.write_text(Path(tmp) / "config.json", json.dumps({"version": M.CACHE_VERSION, "keys": ["0c"]}))
            self.assertNotIn(b"setup.js", get("/"))
            self.assertEqual(json.loads(get("/api/char/0c"))["name"], "Ryu")
            self.assertEqual(json.loads(get("/api/info"))["name"], "ModelView Ex Plus")


class PortableOffRepo(unittest.TestCase):
    def test_setup_routes_do_not_exist_outside_the_pack(self):
        server = M.make_server(None)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (server.shutdown(), server.server_close()))
        url = f"http://127.0.0.1:{server.server_port}"
        for path in ("/setup", "/api/setup/state"):
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(url + path)
            ctx.exception.close()
            self.assertEqual(ctx.exception.code, 404)
        self.assertEqual(json.loads(urllib.request.urlopen(url + "/api/info").read()), {"portable": False, "name": "Model View"})


WEB = TOOLS / "model_view" / "web"
# Palavras tipicas do portugues que nao podem sobrar num nome de acao exibido em ingles
PT_WORDS = re.compile(r"(?<![\w-])(fraco|m\u00e9dio|forte|recebendo|golpe|vit\u00f3ria|nocaute|andar|soco|socos|chute|chutes|p\u00e9|"
                      r"agachado|arremesso|parte|segure|solte|pulo|defesa|dano|derrubado|corrida|recuo|parado|luta)(?![\w-])", re.I)
SAMPLE_CLIPS = [   # amostra para quando as gravacoes reais (local/model_view/clips) nao existem
    {"chave": "parado", "grupo": "Movimentos", "nome": "Parado"},
    {"chave": "longe_LP", "grupo": "Golpes normais", "nome": "Soco fraco em p\u00e9 (longe)"},
    {"chave": "perto_LP_p2", "grupo": "Defesa e dano", "nome": "Recebendo: Soco fraco em p\u00e9 (perto)"},
    {"chave": "cmd51", "grupo": "Especiais", "nome": "Golpe 2626 + soco (m\u00e9dio)"},
    {"chave": "cmd52", "grupo": "Especiais", "nome": "Golpe segure 4, 646 + chute (forte)"},
    {"chave": "cmd1", "grupo": "Especiais", "nome": "Tiger Shot (fraco)"},
    {"chave": "evil_telefrenteLP", "grupo": "Golpes \u00fanicos", "nome": "Asyura-Senku(forwards) (socos)"},
    {"chave": "fim_luta1", "grupo": "Fim de round", "nome": "Nocaute (\u00faltimo round)"},
    {"chave": "arremesso6_MP_p2", "grupo": "Defesa e dano", "nome": "Recebendo: Arremesso para a frente (MP)"},
    {"chave": "cmd99", "grupo": "Supers", "nome": "Golpe LK LK 4 LP HP"},
    {"chave": "hayate_oborozuki", "grupo": "Especiais", "nome": "Oborozuki (com continua\u00e7\u00e3o)"},
    {"chave": "sagat_storm", "grupo": "Supers", "nome": "Tiger Storm (acertando)"},
    {"chave": "hayate_orochi_p2", "grupo": "Defesa e dano", "nome": "Recebendo: Orochi-Fujin (pegando um golpe)"},
]


def real_clips():
    clips = {}
    for f in sorted((M.PROJECT / "local" / "model_view" / "clips").glob("PL*.json")):
        for c in json.loads(f.read_text(encoding="utf-8"))["clips"]:
            clips[(c["chave"], c["nome"])] = {k: c[k] for k in ("chave", "grupo", "nome")}
    return list(clips.values())


def run_i18n(clips):
    node = shutil.which("node")
    if not node:
        raise unittest.SkipTest("node nao encontrado")
    run = subprocess.run([node, str(TOOLS / "tests" / "i18n_names.mjs"), str(WEB / "i18n.js")],
                         input=json.dumps(clips), capture_output=True, text=True, encoding="utf-8", timeout=60)
    if run.returncode:
        raise AssertionError(run.stderr)
    return json.loads(run.stdout)


class Languages(unittest.TestCase):
    """pt-BR e en: dicionarios iguais, chaves usadas existem, erros com codigo e nomes de acoes sem portugues em en."""

    def test_dictionaries_have_the_same_keys_and_every_used_key_exists(self):
        out = run_i18n(SAMPLE_CLIPS)["keys"]
        self.assertEqual(sorted(out["pt"]), sorted(out["en"]))
        have, prefixes = set(out["pt"]), {k.split(".")[0] for k in out["pt"]}
        used = set()
        for f in ("index.html", "setup.html"):
            used |= set(re.findall(r'data-i18n(?:-[a-z-]+)?="([^"]+)"', (WEB / f).read_text(encoding="utf-8")))
        for f in ("app.js", "setup.js", "view3d.js"):
            text = (WEB / f).read_text(encoding="utf-8")
            used |= {k for k in re.findall(r'"([a-z]+(?:\.[a-z0-9]+)+)"', text) if k.split(".")[0] in prefixes}
        self.assertEqual(sorted(used - have), [])
        self.assertTrue(used, "nenhuma chave achada")
        for code in re.findall(r'MVError\("(\w+)"', Path(M.__file__).read_text(encoding="utf-8")):
            self.assertIn("err." + code, have, code)       # todo erro do servidor tem texto nos dois idiomas

    def test_sample_names_become_english(self):
        res = run_i18n(SAMPLE_CLIPS)
        by = {(n["chave"], n["pt"]): n["en"] for n in res["names"]}
        self.assertEqual(by[("parado", "Parado")], "Idle")
        self.assertEqual(by[("longe_LP", "Soco fraco em p\u00e9 (longe)")], "Standing light punch (far)")
        self.assertEqual(by[("perto_LP_p2", "Recebendo: Soco fraco em p\u00e9 (perto)")], "Hit by: Standing light punch (close)")
        self.assertEqual(by[("cmd51", "Golpe 2626 + soco (m\u00e9dio)")], "Move 2626 + punch (medium)")
        self.assertEqual(by[("cmd52", "Golpe segure 4, 646 + chute (forte)")], "Move hold 4, 646 + kick (heavy)")
        self.assertEqual(by[("sagat_storm", "Tiger Storm (acertando)")], "Tiger Storm (connecting)")
        self.assertEqual(by[("hayate_oborozuki", "Oborozuki (com continua\u00e7\u00e3o)")], "Oborozuki (with follow-ups)")
        self.assertEqual(by[("hayate_orochi_p2", "Recebendo: Orochi-Fujin (pegando um golpe)")], "Hit by: Orochi-Fujin (catching an attack)")
        self.assertEqual(by[("cmd1", "Tiger Shot (fraco)")], "Tiger Shot (light)")
        self.assertEqual(by[("evil_telefrenteLP", "Asyura-Senku(forwards) (socos)")], "Asyura-Senku(forwards) (punches)")
        self.assertEqual(by[("arremesso6_MP_p2", "Recebendo: Arremesso para a frente (MP)")], "Hit by: Forward throw (MP)")
        self.assertEqual(by[("cmd99", "Golpe LK LK 4 LP HP")], "Move LK LK 4 LP HP")
        self.assertEqual([n["en_group"] for n in res["names"]][:1], ["Movement"])
        self.assertTrue(all(p.endswith(" \u00b7 part 3") for p in res["withPart"]))
        self.assertTrue(res["ptIdentity"])                  # em portugues, o nome original, sem tocar

    def test_unknown_name_is_shown_as_it_is(self):
        res = run_i18n([{"chave": "xyz", "grupo": "Especiais", "nome": "Nome Novo Qualquer"}, {"chave": "", "grupo": "?", "nome": "Coisa"}])
        self.assertEqual([n["en"] for n in res["names"]], ["Nome Novo Qualquer", "Coisa"])
        self.assertEqual(res["names"][1]["en_group"], "?")

    def test_every_recorded_action_name_has_no_portuguese_in_english(self):
        clips = real_clips()
        if not clips:
            self.skipTest("sem as acoes gravadas em local/model_view/clips")
        res = run_i18n(clips)["names"]
        bad = [(n["pt"], n["en"]) for n in res if PT_WORDS.search(n["en"]) or not n["en"].strip()]
        same = sorted({n["pt"] for n in res if n["en"] == n["pt"]})
        translated = sum(n["en"] != n["pt"] for n in res)
        print(f"\nnomes de acoes: {len(res)} distintos, {translated} traduzidos, {len(same)} iguais ao original")
        print("iguais (nomes oficiais em ingles):", "; ".join(same))
        self.assertEqual(bad, [])
        for n in res:                                       # os iguais so podem ser nomes oficiais: sem acento e sem as palavras do pt
            if n["en"] == n["pt"]:
                self.assertTrue(n["pt"].isascii(), n["pt"])

    def test_server_errors_carry_a_stable_code(self):
        with self.assertRaises(M.MVError) as ctx:
            M.verify_disc("alpha", "")
        self.assertEqual(ctx.exception.code, "disc_path_empty")
        self.assertEqual(str(ctx.exception), "Informe o caminho do disco.")
        with self.assertRaises(M.MVError) as ctx:
            M.need_key("zz")
        self.assertEqual(ctx.exception.code, "unknown_fighter")
        with self.assertRaises(M.MVError) as ctx:
            M.clean_edits({"7": {"0": 1}})
        self.assertEqual((ctx.exception.code, ctx.exception.vars), ("section_not_editable", {"sec": 7}))

    def serve(self, setup=None):
        server = M.make_server(None if setup is None else setup.pack, 0, setup)
        self.addCleanup(lambda: (server.shutdown(), server.server_close(), setattr(M.Handler, "portable", None)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"

        def call(path, body=None):
            req = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json"} if body is not None else {})
            try:
                with urllib.request.urlopen(req) as r:
                    return r.status, json.loads(r.read())
            except urllib.error.HTTPError as exc:
                with exc:
                    return exc.code, json.loads(exc.read())
        return call

    def test_language_is_saved_in_the_pack_config_before_the_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            call = self.serve(M.Setup(tmp))
            self.assertEqual(call("/api/lang"), (200, {"lang": None}))
            self.assertEqual(call("/api/lang", {"lang": "en"}), (200, {"lang": "en"}))
            self.assertEqual(json.loads((Path(tmp) / "config.json").read_text(encoding="utf-8"))["lang"], "en")
            self.assertEqual(call("/api/lang"), (200, {"lang": "en"}))
            state = call("/api/setup/state")[1]
            self.assertFalse(state["stale"])                # config so com o idioma nao e "versao velha"
            self.assertFalse(state["ready"])
            code, data = call("/api/lang", {"lang": "fr"})
            self.assertEqual((code, data["code"]), (400, "lang_invalid"))
            code, data = call("/api/setup/check", {"kind": "alpha", "path": ""})
            self.assertEqual((code, data["code"]), (400, "disc_path_empty"))
            self.assertIn("error", data)                    # o texto em portugues segue como reserva
            code, data = call("/api/setup/check", {"kind": "zzz", "path": "x"})
            self.assertEqual(data["code"], "disc_unknown")
            M.write_text(Path(tmp) / "config.json", json.dumps({"version": M.CACHE_VERSION - 1, "keys": ["0c"]}))
            self.assertTrue(call("/api/setup/state")[1]["stale"])

    def test_language_is_saved_in_the_repo_outside_the_pack(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(M, "DATA", Path(tmp)):
            call = self.serve()
            self.assertEqual(call("/api/lang"), (200, {"lang": None}))
            self.assertEqual(call("/api/lang", {"lang": "pt"}), (200, {"lang": "pt"}))
            self.assertEqual(json.loads((Path(tmp) / "lang.json").read_text(encoding="utf-8")), {"lang": "pt"})
            self.assertEqual(call("/api/lang"), (200, {"lang": "pt"}))
            code, data = call("/api/char/zz")
            self.assertEqual((code, data["code"]), (400, "unknown_fighter"))
