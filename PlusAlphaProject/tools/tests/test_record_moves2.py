"""Testes das partes puras do gravador do EX2 (tools/model_view2/ex2_moves.py e record_moves2.py)."""
import struct
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOOLS / "model_view2"), str(TOOLS / "model_view"), str(TOOLS)]

import auto_session as AS  # noqa: E402
import ex2_moves as EM  # noqa: E402
import moves as MV  # noqa: E402
import record_moves as RM  # noqa: E402
import record_moves2 as R2  # noqa: E402

BASE = 0x80100000


def build_ovl(lists, names_at=0x400):
    """OVL3/ARCADE.OVL sintetico: tabela de ponteiros em 0x1F28 e listas de entradas de 20 bytes.

    lists = [[(tipo, [icones], nome)]]; devolve os bytes (com as strings no fim)."""
    table = 0x1F28
    size = 0x2200
    data = bytearray(size)
    strings = bytearray()
    str_base = size
    pos = 0x2000
    for i, moves in enumerate(lists):
        struct.pack_into("<I", data, table + 4 * i, BASE + pos)
        for kind, glyphs, name in moves:
            addr = BASE + str_base + len(strings)
            strings += name.encode("latin1") + b"\0"
            g = (bytes(glyphs) + b"\xff").ljust(15, b"\0")
            data[pos:pos + 20] = bytes([kind]) + g + struct.pack("<I", addr)
            pos += 20
    return bytes(data) + bytes(strings)


class MoveList(unittest.TestCase):
    def test_decodes_entries_names_and_continuations(self):
        ovl = build_ovl([[(1, [0x07, 0x05, 0x00], "Tiger Shot"), (2, [0x07, 0x07, 0x05, 0x00], "Tiger Cannon"),
                          (1, [0x0C, 0x05, 0x00, 0x12, 0x01], "@Shin (after Shinku-Geki,\nShinkyaku-Geki)")]])
        # as demais listas apontam para o mesmo endereco vazio: o teste so usa a primeira
        out = EM.decode_movelists(ovl, count=1)
        moves = out[0]
        self.assertEqual([m["nome"] for m in moves], ["Tiger Shot", "Tiger Cannon", "Shin"])
        self.assertEqual([m["tipo"] for m in moves], ["especial", "super", "especial"])
        self.assertEqual(moves[0]["icones"], [0x07, 0x05, 0x00])
        self.assertEqual([m["continuacao"] for m in moves], [False, False, True])

    def test_list_stops_at_an_invalid_entry(self):
        ovl = build_ovl([[(0, [0x0D, 0x05, 0x04, 0x00], "Kyubi-Kudaki")]])
        self.assertEqual(len(EM.decode_movelists(ovl, count=1)[0]), 1)


class Commands(unittest.TestCase):
    def cmd(self, glyphs):
        return EM.command_of(glyphs)

    def test_ex2_glyphs_match_the_known_commands(self):
        self.assertEqual(self.cmd([0x07, 0x05, 0x00]), {"ar": False, "movimento": "236", "botao": "P", "perto": False})
        self.assertEqual(self.cmd([0x09, 0x05, 0x01])["movimento"], "623")                  # Tiger Crush
        self.assertEqual(self.cmd([0x07, 0x07, 0x05, 0x00, 0x00, 0x00])["botao"], "PPP")    # nivel 3
        self.assertEqual(self.cmd([0x06, 0x06, 0x05, 0x01]), {"ar": False, "movimento": "214214", "botao": "K", "perto": False})

    def test_strength_prefixes_and_direction_buttons(self):
        self.assertEqual(self.cmd([0x0D, 0x05, 0x03, 0x01])["botao"], "MK")                 # 6 + chute medio
        self.assertEqual(self.cmd([0x0D, 0x05, 0x04, 0x00])["botao"], "HP")                 # 6 + soco forte
        self.assertEqual(self.cmd([0x0D, 0x05, 0x02, 0x00])["botao"], "LP")

    def test_hold_and_again(self):
        self.assertEqual(self.cmd([0x0C, 0x27, 0x0D, 0x05, 0x00])["movimento"], "4~6")      # Sonic Boom
        self.assertEqual(self.cmd([0x0C, 0x27, 0x0D, 0x1E, 0x05, 0x00])["movimento"], "4~64~6")
        self.assertEqual(self.cmd([0x0F, 0x27, 0x0E, 0x05, 0x01])["movimento"], "2~8")      # Flash Kick

    def test_air_near_and_parentheses_are_read_apart(self):
        c = self.cmd([0x13, 0x0F, 0x05, 0x04, 0x00])
        self.assertTrue(c["ar"])
        self.assertEqual((c["movimento"], c["botao"]), ("2", "HP"))
        near = self.cmd([0x16, 0x05, 0x00, 0x10, 0x20, 0x11])                               # Brahma Bomb
        self.assertEqual((near["movimento"], near["botao"], near["perto"]), ("360", "P", True))
        alt = self.cmd([0x06, 0x05, 0x01, 0x10, 0x22, 0x0C, 0x05, 0x01, 0x11])              # Tatsumaki: alternativa no ar fica de fora
        self.assertEqual((alt["movimento"], alt["botao"], alt["perto"]), ("214", "K", False))

    def test_alternatives_use_the_part_that_ends_in_a_button(self):
        c = self.cmd([0x0D, 0x12, 0x0C, 0x05, 0x03, 0x01])                                  # 6 ou 4 + chute medio
        self.assertEqual((c["movimento"], c["botao"]), ("4", "MK"))

    def test_dash_and_unreadable(self):
        self.assertEqual(self.cmd([0x0D, 0x0D]), {"ar": False, "movimento": "66", "botao": "", "perto": False})
        self.assertIsNone(self.cmd([0x02, 0x00, 0x02, 0x00, 0x0D, 0x02, 0x01, 0x04, 0x00]))    # sequencia (Renbu)

    def test_friendly_text(self):
        self.assertEqual(EM.friendly(self.cmd([0x07, 0x05, 0x00])), "236 + soco")
        self.assertEqual(EM.friendly(self.cmd([0x0C, 0x27, 0x0D, 0x05, 0x00])), "segure 4, 6 + soco")
        self.assertEqual(EM.friendly(self.cmd([0x0D, 0x05, 0x04, 0x00])), "6 + soco forte")
        self.assertEqual(EM.friendly(self.cmd([0x13, 0x0F, 0x05, 0x00])), "no ar, 2 + soco")


class Plan(unittest.TestCase):
    SAGAT = [{"nome": "Tiger Fake", "tipo": "unico", "icones": [0x08, 0x05, 0x00], "continuacao": False},
             {"nome": "Tiger Shot", "tipo": "especial", "icones": [0x07, 0x05, 0x00], "continuacao": False},
             {"nome": "Tiger Cannon", "tipo": "super", "icones": [0x07, 0x07, 0x05, 0x00], "continuacao": False},
             {"nome": "Tiger Storm", "tipo": "super3", "icones": [0x07, 0x07, 0x05, 0x00, 0x00, 0x00], "continuacao": False},
             {"nome": "Renbu", "tipo": "super", "icones": [0x02, 0x00, 0x02, 0x00], "continuacao": False},
             {"nome": "Shin", "tipo": "especial", "icones": [0x0C, 0x05, 0x00], "continuacao": True}]

    def test_plan_is_alpha_base_plus_the_list(self):
        acts, skipped = EM.plan(self.SAGAT)
        base = MV.base_actions()
        self.assertEqual([a["chave"] for a in acts[:len(base)]], [a["chave"] for a in base])
        names = [a["nome"] for a in acts[len(base):]]
        self.assertEqual(names, ["Tiger Fake", "Tiger Shot (fraco)", "Tiger Shot (médio)", "Tiger Shot (forte)",
                                 "Tiger Cannon", "Tiger Storm"])
        self.assertEqual([s[0] for s in skipped], ["Renbu", "Shin"])
        groups = {a["nome"]: a["grupo"] for a in acts[len(base):]}
        self.assertEqual(groups["Tiger Fake"], "Golpes únicos")
        self.assertEqual(groups["Tiger Shot (forte)"], "Especiais")
        self.assertEqual(groups["Tiger Storm"], "Supers")
        self.assertTrue(all(a["estado"] == "barra" for a in acts[len(base):]))

    def test_special_buttons_and_super_steps(self):
        acts, _ = EM.plan(self.SAGAT)
        by = {a["nome"]: a for a in acts}
        self.assertEqual(by["Tiger Shot (fraco)"]["passos"][-2], (6, ["LP"], 4))
        self.assertEqual(by["Tiger Shot (forte)"]["passos"][-2], (6, ["HP"], 4))
        cannon = by["Tiger Cannon"]["passos"]
        self.assertEqual([d for d, _, _ in cannon[:6]], [2, 3, 6, 2, 3, 6])
        self.assertEqual(cannon[-2][1], ["HP"])                         # super: so na forca maxima
        self.assertEqual(by["Tiger Storm"]["passos"][-2][1], ["LP", "MP", "HP"])
        self.assertIn("nível 3", by["Tiger Storm"]["comando"])

    def test_charge_and_air_and_near_steps(self):
        sonic = EM.command_steps({"ar": False, "movimento": "4~6", "botao": "P", "perto": False}, "Especiais")
        self.assertEqual(len(sonic), 3)
        self.assertEqual(sonic[0][0][0], (4, [], 62))
        self.assertEqual(sonic[0][0][-2], (6, ["LP"], 4))
        air = EM.command_steps({"ar": True, "movimento": "2", "botao": "HP", "perto": False}, "Golpes únicos")
        self.assertEqual(air[0][0][:2], EM.AIR)
        near = EM.command_steps({"ar": False, "movimento": "360", "botao": "P", "perto": True}, "Especiais")
        self.assertEqual(near[0][0][0], MV.NEAR[0])
        dash = EM.command_steps({"ar": False, "movimento": "66", "botao": "", "perto": False}, "Golpes únicos")
        self.assertEqual([d for d, _, _ in dash[0][0][:3]], [6, 5, 6])


class Fields(unittest.TestCase):
    def test_decode_fields(self):
        base = bytearray(R2.BASE_LEN)
        struct.pack_into("<hhhh", base, 0x12, -352, 7, 0, 0)
        struct.pack_into("<h", base, 0x16, -40)
        struct.pack_into("<h", base, 0x4A, 1024)
        anim = bytearray(R2.ANIM_LEN)
        struct.pack_into("<H", anim, R2.ANIM_AT, 0x32C)
        struct.pack_into("<h", anim, R2.FRAME_AT, 5)
        row = R2.decode_fields(bytes(base), bytes(anim))
        self.assertEqual(row, {"anim": 0x32C, "fr": 5, "tk": 5, "x": -352, "y": -40, "z": 0, "ry": 1024})

    def test_addresses_follow_the_documented_offsets(self):
        # anim em +0x1DA e quadro em +0x1E0 da estrutura do lutador
        self.assertEqual((R2.ANIM_OFF + R2.ANIM_AT, R2.ANIM_OFF + R2.FRAME_AT), (0x1DA, 0x1E0))
        self.assertEqual(R2.FIGHTER, (0x801E7FD0, 0x801E984C))

    def test_buttons_of_the_ex2(self):
        self.assertEqual(R2.word(5, ["HP"], 1), AS.buttons_word(["r1"]))
        self.assertEqual(R2.word(5, ["HK"], 1), AS.buttons_word(["r2"]))
        self.assertEqual(R2.word(5, ["LP", "LK"], 1), AS.buttons_word(["square", "cross"]))
        self.assertEqual(R2.word(6, [], -1), AS.buttons_word(["left"]))              # virado para a esquerda
        self.assertEqual(R2.word(5, [], 1), AS.IDLE_WORD)


def rows(anims):
    out = {k: [] for k in ("anim", "fr", "tk", "x", "y", "z", "ry")}
    for a in anims:
        for k in out:
            out[k].append(a if k == "anim" else 0)
    return out


class Trimming(unittest.TestCase):
    def test_cut_trim_with_ex2_rows(self):
        r = rows([0x999, 0x301, 0x301, 0x30B, 0x30C, 0x301, 0x301] + [0x301] * 30)
        self.assertEqual(RM.cut(r, {0x301, 0x30B, 0x30C})["anim"][0], 0x301)
        self.assertEqual(RM.trim(RM.cut(r, {0x301, 0x30B, 0x30C}), {0x301})["anim"],
                         [0x301, 0x301, 0x30B, 0x30C] + [0x301] * 12)

    def test_fresh_start_skips_what_was_already_seen(self):
        r = rows([1, 1, 2, 3, 0x306, 0x306, 0x306])
        out = R2.fresh_start(r, {1, 2, 3}, 2)
        self.assertEqual(out["anim"], [2, 3, 0x306, 0x306, 0x306])
        self.assertEqual(R2.fresh_start(r, {1, 2, 3, 0x306}, 2), None)
        self.assertEqual(R2.fresh_start(r, {1, 2, 3}, 0)["anim"][0], 0x306)

    def test_tail_start_finds_the_pose_that_stays_to_the_end(self):
        r = rows([0x301, 5, 0xD, 0x12, 0x118, 0x118, 0x118, 0x301, 0x301])
        self.assertEqual(R2.tail_start(r, {0x301}, 2)["anim"], [0xD, 0x12, 0x118, 0x118, 0x118, 0x301, 0x301])
        self.assertEqual(R2.tail_start(r, {0x301}, 0)["anim"], [0x118, 0x118, 0x118, 0x301, 0x301])

    def test_cap_tail_limits_the_looping_pose(self):
        r = rows([5, 6] + [0x116] * 500)
        out = R2.cap_tail(r, 90)
        self.assertEqual(out["anim"], [5, 6] + [0x116] * 90)
        self.assertEqual(len(out["x"]), 92)
        short = rows([5, 6, 7])
        self.assertEqual(R2.cap_tail(short, 90)["anim"], [5, 6, 7])

    def test_throws_that_only_made_a_normal_are_dropped(self):
        clips = [{"nome": "Soco médio em pé (perto)", "grupo": "Golpes normais", "lado": 0, "anim": [0x301, 0x30B]},
                 {"nome": "Arremesso para a frente (MP)", "grupo": "Arremessos", "lado": 0, "anim": [0x301, 0x30B]},
                 {"nome": "Arremesso para a frente (HP)", "grupo": "Arremessos", "lado": 0, "anim": [0x301, 0x340]},
                 {"nome": "Recebendo: Arremesso", "grupo": "Defesa e dano", "lado": 1, "anim": [0x30B]}]
        keep, gone = R2.drop_dead_throws(clips)
        self.assertEqual(gone, ["Arremesso para a frente (MP)"])
        self.assertEqual(len(keep), 3)


class Compare(unittest.TestCase):
    def test_compare_with_alpha_map(self):
        mine = [{"chave": "a", "lado": 0, "anim": [0x32C, 0x330, 0x330, 0x32D]},
                {"chave": "b", "lado": 0, "anim": [0x32C, 0x331, 0x332, 0x331, 0x32D]},
                {"chave": "c", "lado": 0, "anim": [0x32C, 0x340, 0x32D]},
                {"chave": "a", "lado": 1, "anim": [0x32C, 0x5, 0x10E]},
                {"chave": "e", "lado": 0, "anim": [0x32C, 0x350, 0x351]}]
        want = [{"chave": "a", "lado": 0, "anim": [0x32C, 0x330, 0x32D]},
                {"chave": "b", "lado": 0, "anim": [0x32C, 0x331, 0x332, 0x32D]},
                {"chave": "c", "lado": 0, "anim": [0x32C, 0x341, 0x32D]},
                {"chave": "d", "lado": 0, "anim": [0x32C, 0x350]},
                {"chave": "a", "lado": 1, "anim": [0x5]},
                {"chave": "e", "lado": 0, "anim": [0x351, 0x350]},
                {"chave": "cmd51", "lado": 0, "anim": [0x360]}]
        out = R2.compare_with_alpha_map(mine, want, rest={0x32C, 0x32D})
        self.assertEqual(out["iguais"], ["a"])
        self.assertEqual(out["so_bordas"], ["b", "a"])                 # 'b' repete um id; 'a' (lado 1) tem uma animacao a mais
        self.assertEqual(out["mesmos_ids"], ["e"])
        self.assertEqual([d["chave"] for d in out["diferentes"]], ["c"])
        self.assertEqual(out["diferentes"][0]["previsto"], [0x341])
        self.assertEqual(out["ausentes"], ["d"])
        self.assertEqual(out["sem_chave"], ["cmd51"])

    def test_contains(self):
        self.assertTrue(R2.contains([1, 2, 3, 4], [2, 3]))
        self.assertFalse(R2.contains([1, 2, 3, 4], [2, 4]))
        self.assertFalse(R2.contains([1], []))


if __name__ == "__main__":
    unittest.main()
