#!/usr/bin/env python3
"""Testes da parte pura de xc_probe.py (sem jogo)."""
import os
import socket
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import xc_probe as X  # noqa: E402


class ParseSpecTest(unittest.TestCase):
    def test_variants_and_costume(self):
        for key, cid in (("01H", 0x01), ("08B", 0x08), ("0CS", 0x0C), ("19E", 0x19)):
            spec = X.parse_spec(key)
            self.assertEqual((spec["id"], spec["variant"], spec["costume"]), (cid, X.VARIANTS[key], None))
        self.assertEqual(X.parse_spec("01h:2")["costume"], 2)

    def test_plain_ids(self):
        self.assertEqual(X.parse_spec("0E"), {"key": "0E", "id": 0x0E, "variant": None, "costume": None})
        self.assertEqual(X.parse_spec("1")["key"], "01")

    def test_invalid(self):
        for bad in ("1A", "0CX", "01H:4", "", "zz"):
            with self.assertRaises(ValueError):
                X.parse_spec(bad)

    def test_every_costume_has_a_known_button(self):
        for side in X.COSTUME_BUTTON:
            self.assertEqual(sorted(side), [1, 2, 3])
            self.assertTrue(set(side.values()) <= set(X.AS.BUTTON_BITS))


class ScriptTest(unittest.TestCase):
    def test_defaults(self):
        s = X.normalize_script([{"nome": "a", "p1": [[5, ["LP"], 4]]}])[0]
        self.assertEqual((s["estado"], s["p2"], s["dist"], s["quadros"], s["fotos"], s["olhar"]),
                         ("luta", [], None, 64, [], ["p1", "p2"]))

    def test_frames_cover_inputs_and_photos(self):
        s = X.normalize_script([{"nome": "a", "p1": [[5, [], 40]], "quadros": 10, "fotos": [90, 5, 5]}])[0]
        self.assertEqual((s["quadros"], s["fotos"]), (91, [5, 90]))

    def test_invalid_steps(self):
        good = {"nome": "a"}
        for bad in ([], [{}], [good, good], [dict(good, estado="x")], [dict(good, p1=[[0, [], 1]])],
                    [dict(good, p1=[[5, ["ZZ"], 1]])], [dict(good, p1=[[5, [], 0]])], [dict(good, olhar=["p3"])],
                    [dict(good, dist=-1)], [dict(good, extra=1)]):
            with self.assertRaises(ValueError, msg=bad):
                X.normalize_script(bad)

    def test_moves_script_is_valid_and_complete(self):
        steps = X.normalize_script(X.moves_script())
        names = {s["nome"] for s in steps}
        normals = {f"{p}_{b}" for p in ("pe", "agachado", "ar") for b in ("LP", "MP", "HP", "LK", "MK", "HK")}
        self.assertTrue(normals <= names)
        self.assertTrue({"cmd_6HP", "236LP", "236HK", "623HP", "421HP_contra", "236236P", "236236K",
                         "ar_214214P", "ar_214214PPP", "arremesso_ar_2MP", "parado", "agachar"} <= names)
        self.assertEqual(sum(n.startswith("arremesso_") for n in names), 9)
        self.assertEqual(len({X.safe_name(n) for n in names}), len(names))
        self.assertTrue(all(s["fotos"] and len(s["fotos"]) == 3 for s in steps))
        counter = next(s for s in steps if s["nome"] == "421HP_contra")
        self.assertTrue(counter["p2"] and counter["estado"] == "barra")

    def test_side_two_has_its_own_buttons(self):
        self.assertEqual(X.pad_word(0, 6, ["HP", "HK"], 1), X.AS.buttons_word(["right", "l1", "r1"]))
        self.assertEqual(X.pad_word(1, 6, ["HP", "HK"], -1), X.AS.buttons_word(["left", "r1", "r2"]))


class RecordTest(unittest.TestCase):
    def test_decode_both_sides_from_ring_regions(self):
        mem = bytearray(2 * X.STEP + 0x200)

        def put(side, name, value):
            off, fmt = X.FIELDS[name]
            struct.pack_into("<" + fmt, mem, side * X.STEP + off, value)

        want = [{}, {}]
        for side in (0, 1):
            for i, name in enumerate(X.FIELDS):
                want[side][name] = -7 - side if name in ("x", "y", "quadro") else 1 + side * 20 + i
                put(side, name, want[side][name])
        region = lambda a: bytes(mem[a - X.FIGHTER:a - X.FIGHTER + X.REGION_LEN])
        blocks = {a: region(a) for a in X.REGIONS}
        self.assertEqual(X.decode_fields(blocks, 0), want[0])
        p2 = X.decode_fields(blocks, 1)
        self.assertEqual(set(X.FIELDS) - set(p2), {"modo", "vida", "barra", "estado", "subestado"})
        base, size = X.P2_STATE
        p2.update(X.decode_fields({base: bytes(mem[base - X.FIGHTER:base - X.FIGHTER + size])}, 1))
        self.assertEqual(p2, want[1])

    def test_missing_region_is_skipped(self):
        self.assertEqual(X.decode_fields({X.REGIONS[0]: None}, 0), {})

    def test_replay_writes_by_frame_and_width(self):
        base = X.P2_STATE[0]
        phys = base & 0x1FFFFFFF
        writes = [(2, 11, phys + 4, 180, 1), (1, 11, phys + 4, 190, 1), (3, 12, phys + 4, 0x32AA, 2),
                  (4, 12, phys - 2, 0x55667788, 4)]
        out = X.replay_writes(bytes([0, 0, 0, 0, 200, 0, 0, 0]), base, writes, range(10, 14))
        self.assertEqual([b[4] for b in out], [200, 180, 0xAA, 0xAA])
        self.assertEqual(list(out[2][:2]), [0x66, 0x55])

    def test_summary(self):
        rows = {"p1": [{"anim": a, "vida": 200, "barra": 0, "x": 0, "y": y}
                       for a, y in ((1, 0), (1, -5), (2, -9), (2, 0))],
                "p2": [{"anim": 7, "vida": v} for v in (200, 180, 180, 150)]}
        r = X.summarize_step({"olhar": ["p1"]}, rows)
        self.assertEqual(r["p1"]["animacoes"], [[0, "0x001"], [2, "0x002"]])
        self.assertNotIn("animacoes", r["p2"])
        self.assertEqual((r["p2"]["vida_tirada"], r["p2"]["golpes_recebidos"], r["p2"]["quadros_do_combo"]),
                         (50, 2, 2))
        self.assertEqual(r["p1"]["y_minimo"], -9)
        self.assertFalse(r["animacao_congelada"])


class FakeSession:
    def __init__(self, port, pid, alive=True):
        self.port, self.sent = port, []
        self.proc = type("P", (), {"pid": pid, "poll": lambda _s: None if alive else 0})()

    def cmd(self, name, **kw):
        self.sent.append(name)
        return {"ok": True}


@unittest.skipUnless(sys.platform == "win32", "tabela TCP do Windows")
class PortOwnerTest(unittest.TestCase):
    """Porta efemera deste processo de teste; nenhum jogo e nenhuma conexao."""

    def setUp(self):
        self.server = socket.socket()
        self.server.bind(("127.0.0.1", 0))
        self.server.listen()
        self.port = self.server.getsockname()[1]
        self.addCleanup(self.server.close)

    def guarded(self, pid, alive=True):
        session = FakeSession(self.port, pid, alive)
        X.guard_commands(session)
        return session

    def test_listener_owner(self):
        self.assertEqual(X.listening_pids(self.port), {os.getpid()})

    def test_own_process_receives_commands(self):
        session = self.guarded(os.getpid())
        session.cmd("quit")
        self.assertEqual(session.sent, ["quit"])

    def test_foreign_port_owner_gets_nothing(self):
        session = self.guarded(os.getpid() + 1)
        with self.assertRaises(RuntimeError):
            session.cmd("quit")
        self.assertEqual(session.sent, [])

    def test_dead_game_or_free_port_gets_nothing(self):
        dead = self.guarded(os.getpid(), alive=False)
        with self.assertRaises(ConnectionError):
            dead.cmd("quit")
        waiting = self.guarded(os.getpid())
        self.server.close()
        with self.assertRaises(ConnectionError):
            waiting.cmd("ping")
        self.assertEqual(dead.sent + waiting.sent, [])


if __name__ == "__main__":
    unittest.main()
