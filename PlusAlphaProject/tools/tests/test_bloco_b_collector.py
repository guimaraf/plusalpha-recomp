import json
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bloco_b_collector as C  # noqa: E402
import overlay_native as ON  # noqa: E402


def poll(frame, per_pc=(), scene=1, mode=5, p1=12, p2=15, cd=(), fn=(), t=None):
    return {"t": t or frame, "frame": frame, "scene": scene, "mode": mode, "p1": p1, "p2": p2,
            "per_pc": [{"pc": hex(pc), "hits": h, "insns": i} for pc, h, i in per_pc],
            "dirty": {"insns_run": 1}, "dispatch": {"miss_total": 0, "static_hits": 5},
            "cd_new": list(cd), "fn_entries": list(fn)}


class ClassifyTests(unittest.TestCase):
    def test_classes(self):
        self.assertEqual(C.classify_pc(0x80000C88), ("bios_baixa", None))
        self.assertEqual(C.classify_pc(0x00000C88), ("bios_baixa", None))  # fisico normaliza
        self.assertEqual(C.classify_pc(0xBFC00180), ("bios_rom", None))
        self.assertEqual(C.classify_pc(0x801AB1F4)[0], "quarentena")
        self.assertEqual(C.classify_pc(0x801AB237)[0], "quarentena")
        self.assertEqual(C.classify_pc(0x801AB238)[0], "exe")        # hi exclusivo
        self.assertEqual(C.classify_pc(0x801AB2C0)[0], "quarentena")
        self.assertEqual(C.classify_pc(0x801AB2F0)[0], "exe")
        self.assertEqual(C.classify_pc(0x8015547C)[0], "exe")
        self.assertEqual(C.classify_pc(0x80045440), ("overlay", "PL_1"))
        self.assertEqual(C.classify_pc(0x8008CE04), ("overlay", "PL_2"))
        self.assertEqual(C.classify_pc(0x800D6424), ("overlay", "MODES"))
        self.assertEqual(C.classify_pc(0x80018800), ("overlay", "BONUS"))
        self.assertEqual(C.classify_pc(0x80020800), ("overlay", "OPTS"))
        self.assertEqual(C.classify_pc(0x80011000)[0], "outro")

    def test_wait_ranges_and_dest(self):
        self.assertTrue(C.in_wait_range(0x8015547C))
        self.assertTrue(C.in_wait_range(0x801555A4))
        self.assertFalse(C.in_wait_range(0x801555A8))
        self.assertFalse(C.in_wait_range(0x801AB200))   # quarentena nao e alvo em espera
        self.assertTrue(C.in_wait_range(0x801AB380))
        self.assertEqual(C.region_of_dest(0x80043000), "PL_1")
        self.assertEqual(C.region_of_dest(0x800D6400), "MODES")
        self.assertIsNone(C.region_of_dest(0x80101000))

    def test_arm_defaults_and_clusters(self):
        self.assertLessEqual(len(C.DEFAULT_ARM), 32)
        self.assertEqual(len(set(C.DEFAULT_ARM)), len(C.DEFAULT_ARM))
        self.assertIn(0x8015547C, C.DEFAULT_ARM)
        self.assertIn(0x801AB180, C.DEFAULT_ARM)
        cl = C.merge_clusters(C.DEFAULT_ARM)
        self.assertEqual(len(cl), 3)
        self.assertEqual(cl[0][0], 0x8015547C)
        with self.assertRaises(ValueError):
            C.parse_arm_list(",".join(hex(0x80100000 + 4 * i) for i in range(33)))
        self.assertEqual(C.parse_arm_list("0x8015547C, 0x801AB180"), [0x8015547C, 0x801AB180])

    def test_read_only_whitelist(self):
        for bad in ("press", "set_input", "input_route_append", "pause", "write_ram", "savestate"):
            self.assertNotIn(bad, C.READ_ONLY_CMDS)
            with self.assertRaises(PermissionError):
                C.ro_cmd(1, bad)
        # nenhum nome de input na lista
        for n in C.READ_ONLY_CMDS:
            self.assertNotIn("input", n)
            self.assertNotIn("press", n)


class CollectorTests(unittest.TestCase):
    def test_new_pc_events_and_delta(self):
        c = C.Collector(arm=[0x8015547C])
        c.set_mark("M1 Ryu")
        snap, ev = c.ingest(poll(100, [(0x80000C88, 10, 100), (0x80101234, 2, 20), (0x80045440, 1, 5)]))
        types = [e["type"] for e in ev]
        self.assertEqual(types.count("pc_novo"), 2)  # BIOS baixa nao gera evento
        self.assertEqual(snap["pcs_novos"], 3)
        self.assertEqual(snap["marca"], "M1 Ryu")
        # mesmo contador cumulativo: nada novo, sem evento
        snap2, ev2 = c.ingest(poll(160, [(0x80000C88, 10, 100), (0x80101234, 2, 20), (0x80045440, 1, 5)]))
        self.assertEqual(snap2["pcs_novos"], 0)
        self.assertEqual([e for e in ev2 if e["type"] == "pc_novo"], [])
        # contador sobe: delta, nao reconta
        c.ingest(poll(220, [(0x80101234, 5, 50)]))
        rec = [r for r in c.pcs.values() if r["pc"] == "0x80101234"][0]
        self.assertEqual((rec["hits"], rec["insns"]), (5, 50))

    def test_aggregation_by_mark_and_exclusions(self):
        c = C.Collector()
        c.set_mark("M1 Ryu")
        c.ingest(poll(10, [(0x80000C88, 1, 1), (0x801AB200, 3, 30), (0x80101234, 2, 20)]))
        c.set_mark("M1 Ken")
        c.ingest(poll(20, [(0x80000C88, 2, 2), (0x801AB200, 3, 30), (0x80101234, 4, 40), (0x80155480, 1, 7)]))
        s = c.summary()
        fora = s["pcs_fora_bios_quarentena"]
        pcs = {r["pc"] for r in fora["lista"]}
        self.assertEqual(pcs, {"0x80101234", "0x80155480"})   # BIOS e quarentena fora
        self.assertEqual(fora["por_arquivo"]["EXE"]["pcs"], 2)
        self.assertEqual(s["pcs_distintos_por_classe"]["quarentena"], 1)
        self.assertEqual(s["pcs_distintos_por_classe"]["bios_baixa"], 1)
        ryu, ken = s["por_marca"]["M1 Ryu"], s["por_marca"]["M1 Ken"]
        self.assertEqual(ryu["pcs_interpretados_por_arquivo"]["EXE"], {"pcs": 1, "insns": 20})
        self.assertEqual(ken["pcs_interpretados_por_arquivo"]["EXE"], {"pcs": 2, "insns": 20 + 7})
        self.assertEqual(ken["pcs_novos_nesta_marca"], ["EXE|0x80155480"])
        self.assertIn("0x80155480", s["pcs_interpretados_em_faixa_de_espera"])
        cand = [x for x in s["candidatos_F3L"] if x["pc"] == "0x80155480"][0]
        self.assertTrue(cand["em_espera"])
        self.assertEqual(cand["marcas"], ["M1 Ken"])

    def test_overlay_attribution_by_id_and_by_cd(self):
        c = C.Collector()
        _, ev = c.ingest(poll(5, [(0x80045440, 1, 5)], p1=12))
        r = list(c.pcs.values())[0]
        self.assertEqual(r["arquivo"], "OVL/PL0C_1.OVL (inferido do id em RAM)")
        self.assertEqual(r["p1"], "Ryu")

        class FakeIso:
            def lookup(self, lba):
                return {1000: "OVL/PL0D_1.OVL", 2000: "OVL3/MC_I.OVL"}.get(lba)
        c2 = C.Collector(iso=FakeIso())
        _, ev = c2.ingest(poll(5, [(0x80045440, 1, 5), (0x800D6424, 1, 9)], p1=12,
                               cd=[{"lba": 1000, "dest": "0x80043000", "size": 2048},
                                   {"lba": 2000, "dest": "0x800D6400", "size": 2048}]))
        files = {r["pc"]: r["arquivo"] for r in c2.pcs.values()}
        self.assertEqual(files["0x80045440"], "OVL/PL0D_1.OVL")   # CD vence o id em RAM
        self.assertEqual(files["0x800D6424"], "OVL3/MC_I.OVL")
        self.assertEqual(len([e for e in ev if e["type"] == "overlay"]), 2)
        # mesma carga de novo: sem evento de troca
        _, ev2 = c2.ingest(poll(6, [], cd=[{"lba": 1000, "dest": "0x80043000", "size": 2048}]))
        self.assertEqual([e for e in ev2 if e["type"] == "overlay"], [])

    def test_data_dma_into_overlay_ranges_is_ignored(self):
        class FakeIso:
            def lookup(self, lba):
                return {1: "TEX/EFFT.PAC", 2: "PL/P0D.PAC", 3: "OVL2/PL0D_2.OVL", 4: "OVL3/MC_I.OVL"}[lba]
        c = C.Collector(iso=FakeIso())
        _, ev = c.ingest(poll(1, cd=[{"lba": 1, "dest": "0x80043000"}, {"lba": 2, "dest": "0x8008CA00"},
                                     {"lba": 3, "dest": "0x80043000"},   # OVL2 em regiao PL_1: ignorado
                                     {"lba": 3, "dest": "0x8008CA00"}, {"lba": 4, "dest": "0x800D6400"}]))
        self.assertEqual({k: v["file"] for k, v in c.region_file.items()},
                         {"PL_2": "OVL2/PL0D_2.OVL", "MODES": "OVL3/MC_I.OVL"})
        # quarentena nao gera pc_novo
        _, ev = c.ingest(poll(2, [(0x801AB21C, 5, 20)]))
        self.assertEqual([e for e in ev if e["type"] == "pc_novo"], [])

    def test_scene_mode_char_events(self):
        c = C.Collector()
        c.ingest(poll(1, scene=7, mode=0, p1=None, p2=None))
        _, ev = c.ingest(poll(2, scene=1, mode=5, p1=12, p2=15))
        kinds = sorted(e["type"] for e in ev)
        self.assertEqual(kinds, ["cena", "modo", "personagem", "personagem"])
        s = c.summary()
        self.assertEqual(s["personagens_em_luta"]["p1"], {"Ryu": 1})
        self.assertEqual(s["cenas_vistas"], {"1": 1, "7": 1})

    def test_fntrace_hits_by_mark_and_character(self):
        c = C.Collector(arm=[0x8015547C, 0x801AB180])
        c.set_mark("M1 Ryu")
        hit = {"seq": 9, "target": "0x8015547C", "frame": 321}
        other = {"seq": 10, "target": "0x80155490", "frame": 322}   # nao armado: ignorado
        snap, ev = c.ingest(poll(330, fn=[hit, dict(hit, seq=11, frame=400), other]))
        self.assertEqual(snap["fntrace_novos"], 2)
        h = [e for e in ev if e["type"] == "fntrace_hit"]
        self.assertEqual((h[0]["alvo"], h[0]["novos"], h[0]["p1"]), ("0x8015547C", 2, "Ryu"))
        s = c.summary()
        t = s["alvos_em_espera"]["0x8015547C"]
        self.assertEqual((t["hits"], t["first_frame"], t["last_frame"]), (2, 321, 400))
        self.assertEqual(t["marcas"], {"M1 Ryu": 2})
        self.assertEqual(s["alvos_em_espera_com_hit"], ["0x8015547C"])
        self.assertEqual(s["alvos_em_espera"]["0x801AB180"]["hits"], 0)


def native_map():
    v = lambda e, r: {"entry": e, "crc": "0x0", "matched_recipe": r}  # noqa: E731
    return ON.EntryMap([v("0x80043000", "012-OVL/PL0C_1.OVL"), v("0x80043010", "012-OVL/PL0C_1.OVL"),
                        v("0x80043000", "013-OVL/PL0D_1.OVL"),
                        v("0x8008CA10", "038-OVL2/PL0C_2.OVL"),
                        v("0x800E76A0", "057-OVL3/MOV.OVL@800E76A0+1664"),
                        v("0x800E76A0", "058-OVL3/QUES.PAC@800E64D8+3134")], sha256="s")


class NativeIntegrationTests(unittest.TestCase):
    def test_overlay_static_entries_is_read_only_cmd(self):
        self.assertIn("overlay_static_entries", C.READ_ONLY_CMDS)

    def test_ingest_tracks_native_and_reports(self):
        c = C.Collector()
        c.native = ON.NativeTracker(native_map())
        c.set_mark("M1 Ryu")
        s1, e1 = c.ingest(dict(poll(1, p1=12, p2=12), native_hits={}))
        s2, e2 = c.ingest(dict(poll(2, p1=12, p2=12), native_hits={0x80043010: 4, 0x8008CA10: 1}))
        self.assertEqual(s2["nativo_observadas"], 2)
        self.assertEqual(s2["nativo_hits_novos"], 5)
        ev = [e for e in e2 if e["type"] == "nativo_novas"]
        self.assertEqual(len(ev), 1)
        self.assertEqual(ev[0]["novas"], {"OVL/PL0C_1.OVL": 1, "OVL2/PL0C_2.OVL": 1})
        # sem entradas novas: sem evento
        _, e3 = c.ingest(dict(poll(3, p1=12, p2=12), native_hits={0x80043010: 6, 0x8008CA10: 1}))
        self.assertEqual([e for e in e3 if e["type"] == "nativo_novas"], [])
        # residente provado pela RAM atribui a entrada compartilhada
        c.ingest(dict(poll(4, p1=12, p2=12), native_hits={0x80043000: 2, 0x80043010: 6, 0x8008CA10: 1},
                      residents={"PL_1": {"OVL/PL0C_1.OVL"}}))
        sm = c.summary()
        self.assertEqual(sm["nativo"]["arquivos"]["OVL/PL0C_1.OVL"]["entradas_observadas"], 2)
        self.assertEqual(sm["nativo"]["audit_sha256"], "s")
        self.assertEqual(c.native_status(), "nativo P1 2/2 P2 1/1")
        # campos antigos continuam
        self.assertIn("pcs_fora_bios_quarentena", sm)

    def test_no_native_keeps_summary_and_snapshot(self):
        c = C.Collector()
        snap, _ = c.ingest(poll(1))
        self.assertNotIn("nativo_observadas", snap)
        self.assertNotIn("nativo", c.summary())
        self.assertIsNone(c.native_status())

    def test_without_probe_shared_entries_are_never_attributed(self):
        c = C.Collector()
        c.native = ON.NativeTracker(native_map())
        c.ingest(dict(poll(1, p1=12, p2=12), native_hits={}))
        c.ingest(dict(poll(2, p1=12, p2=12), native_hits={0x80043000: 2}))      # PL0C ou PL0D
        n = c.summary()["nativo"]
        self.assertEqual(n["entradas_observadas_total"], 0)
        self.assertEqual(n["ambiguas"]["entradas"], 1)


class FakeArgs:
    def __init__(self, **kw):
        self.port = 1
        self.arm = None
        self.no_arm = False
        self.no_native = False
        self.build_dir = None
        self.interval = 2.0
        self.__dict__.update(kw)


class RunnerTests(unittest.TestCase):
    def _runner(self, d, **kw):
        return C.Runner(FakeArgs(**kw), Path(d), None)

    def _record(self, entries=1):
        sent = []

        def fake(port, name, **kw):
            if name not in C.READ_ONLY_CMDS:
                raise PermissionError(name)
            sent.append(name)
            if name == "frame":
                return {"ok": True, "frame": 5}
            if name == "read_ram":
                return {"ok": True, "hex": "01"}
            if name == "cd_read_log":
                return {"ok": True, "total": 0, "entries": []}
            if name == "overlay_static_entries":
                return {"ok": True, "range_hit_entries": 1, "entries": entries, "range_variants": 1,
                        "top": [{"addr": "0x80043010", "variants": 1, "hits": 3}]}
            return {"ok": True}
        return sent, fake

    def test_no_arm_never_touches_fntrace(self):
        with tempfile.TemporaryDirectory() as d:
            r = self._runner(d, no_arm=True)
            sent, fake = self._record()
            old = C.ro_cmd
            C.ro_cmd = fake
            try:
                r.arm_fntrace()
                r.poll()
            finally:
                C.ro_cmd = old
                r.close()
            self.assertEqual([n for n in sent if n.startswith("fntrace")], [])
            self.assertIn("frame", sent)

    def test_native_off_without_audit_and_poll_with_audit(self):
        with tempfile.TemporaryDirectory() as d:
            r = self._runner(d, build_dir=Path(d) / "nada")
            r.setup_native()
            self.assertFalse(r.native_on)
            r.close()
            ev = [json.loads(x) for x in (Path(d) / "eventos.jsonl").read_text().splitlines()]
            self.assertEqual(ev[0]["type"], "aviso")
        with tempfile.TemporaryDirectory() as d:
            bd = Path(d) / "b" / "static-overlays"
            bd.mkdir(parents=True)
            (bd / "AOT_STATIC_AUDIT.json").write_text(json.dumps(
                {"variants": [{"entry": "0x80043010", "matched_recipe": "012-OVL/PL0C_1.OVL"}]}), encoding="utf-8")
            out = Path(d) / "o"
            out.mkdir()
            r = C.Runner(FakeArgs(build_dir=Path(d) / "b"), out, None)
            r.setup_native()
            self.assertTrue(r.native_on)
            sent, fake = self._record()
            old = C.ro_cmd
            C.ro_cmd = fake
            try:
                p = r.poll()
            finally:
                C.ro_cmd = old
            self.assertEqual(p["native_hits"], {0x80043010: 3})
            self.assertIn("overlay_static_entries", sent)
            # jogo de outra build: desliga em vez de atribuir errado
            r.native_checked = False
            C.ro_cmd = self._record(entries=2)[1]
            try:
                self.assertNotIn("native_hits", r.poll())
            finally:
                C.ro_cmd = old
            self.assertFalse(r.native_on)
            r.close()
            # --no-native desliga
            r2 = C.Runner(FakeArgs(build_dir=Path(d) / "b", no_native=True), out, None)
            r2.setup_native()
            self.assertFalse(r2.native_on)
            r2.close()

    def test_wait_for_port(self):
        calls = {"n": 0}

        def ping():
            calls["n"] += 1
            if calls["n"] < 3:
                raise ConnectionRefusedError()
        self.assertTrue(C.wait_for_port(1, 10, ping=ping, sleep=lambda s: None))
        self.assertEqual(calls["n"], 3)
        t = [0.0]

        def clock():
            t[0] += 1.0
            return t[0]

        def never():
            raise ConnectionRefusedError()
        with self.assertRaises(TimeoutError):
            C.wait_for_port(1, 3, ping=never, sleep=lambda s: None, clock=clock)


class IsoTests(unittest.TestCase):
    def test_iso_walk_cooked(self):
        def rec(name, lba, size, flags=0):
            nm = name.encode()
            ln = 33 + len(nm) + (len(nm) % 2 == 0)
            b = bytearray(ln)
            b[0] = ln
            struct.pack_into("<I", b, 2, lba)
            struct.pack_into("<I", b, 10, size)
            b[25] = flags
            b[32] = len(nm)
            b[33:33 + len(nm)] = nm
            return bytes(b)
        img = bytearray(2048 * 40)
        pvd = bytearray(2048)
        pvd[0], pvd[1:6] = 1, b"CD001"
        pvd[156:156 + 34] = rec("\x00", 20, 2048, 2)[:34].ljust(34, b"\0")
        struct.pack_into("<I", pvd, 156 + 2, 20)
        struct.pack_into("<I", pvd, 156 + 10, 2048)
        img[16 * 2048:17 * 2048] = pvd
        root = rec("\x00", 20, 2048, 2) + rec("\x01", 20, 2048, 2) + rec("OVL", 21, 2048, 2) + rec("SLUS_005.48;1", 30, 4096)
        img[20 * 2048:20 * 2048 + len(root)] = root
        sub = rec("\x00", 21, 2048, 2) + rec("\x01", 20, 2048, 2) + rec("PL0C_1.OVL;1", 25, 6000)
        img[21 * 2048:21 * 2048 + len(sub)] = sub
        with tempfile.TemporaryDirectory(dir=str(Path(__file__).resolve().parents[3] / ".tmp")
                                         if (Path(__file__).resolve().parents[3] / ".tmp").is_dir() else None) as d:
            p = Path(d) / "t.iso"
            p.write_bytes(bytes(img))
            iso = C.IsoIndex(p)
        self.assertEqual(iso.lookup(25), "OVL/PL0C_1.OVL")
        self.assertEqual(iso.lookup(27), "OVL/PL0C_1.OVL")      # 6000 bytes = 3 setores
        self.assertEqual(iso.lookup(30), "SLUS_005.48")
        self.assertIsNone(iso.lookup(25 + 150))   # sem deslocamento MSF
        self.assertIsNone(iso.lookup(39))


if __name__ == "__main__":
    unittest.main()
