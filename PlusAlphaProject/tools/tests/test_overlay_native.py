import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import overlay_native as ON  # noqa: E402

REAL_AUDIT = TOOLS.parent / "build-auto-f30b" / "static-overlays" / "AOT_STATIC_AUDIT.json"
P1A, P1B = "OVL/PL0C_1.OVL", "OVL/PL0D_1.OVL"
P2A = "OVL2/PL0C_2.OVL"


def V(entry, recipe):
    return {"entry": entry, "crc": "0x0", "matched_recipe": recipe}


def tmpdir():
    root = TOOLS.parents[1] / ".tmp"
    return tempfile.TemporaryDirectory(dir=str(root) if root.is_dir() else None)


def small_map():
    v = [V("0x80043000", "012-OVL/PL0C_1.OVL"), V("0x80043010", "012-OVL/PL0C_1.OVL"),
         V("0x80043000", "013-OVL/PL0D_1.OVL"),
         V("0x8008CA00", "038-OVL2/PL0C_2.OVL"), V("0x8008CA10", "038-OVL2/PL0C_2.OVL"),
         V("0x800E76A0", "057-OVL3/MOV.OVL@800E76A0+1664"),
         V("0x800E76A0", "058-OVL3/QUES.PAC@800E64D8+3134"),
         V("0x800E7700", "058-OVL3/QUES.PAC@800E64D8+3134"),
         V("0x80018DE0", "052-OVL3/BONUS.OVL")]
    return ON.EntryMap(v, files=["OVL/PL11_1.OVL"], sha256="aaa")


class EntryMapTests(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(ON.normalize_recipe("057-OVL3/MOV.OVL@800E76A0+1664"), "OVL3/MOV.OVL")
        self.assertEqual(ON.normalize_recipe("058-OVL3/QUES.PAC@800E64D8+3134"), "OVL3/QUES.PAC")
        self.assertEqual(ON.normalize_recipe("000-OVL/PL00_1.OVL"), "OVL/PL00_1.OVL")

    def test_maps(self):
        em = small_map()
        self.assertEqual(em.files_of(0x80043000), {P1A, P1B})
        self.assertEqual(em.files_of(0x00043000), {P1A, P1B})        # fisico normaliza
        self.assertEqual(em.entries_of("OVL3/QUES.PAC"), {0x800E76A0, 0x800E7700})
        self.assertEqual(em.entries_of("OVL/PL11_1.OVL"), set())      # arquivo sem variante existe
        self.assertEqual(em.n_variants, 9)
        self.assertEqual(em.n_entries, 7)

    def test_pair_report(self):
        v = [V("0x80043000", "012-OVL/PL0C_1.OVL"), V("0x8008CA00", "038-OVL2/PL0C_2.OVL"),
             V("0x80043010", "013-OVL/PL0D_1.OVL"), V("0x8008CA20", "039-OVL2/PL0D_2.OVL")]
        ok, bad = ON.EntryMap(v).pair_report()
        self.assertEqual(list(ok), ["PL0C"])
        self.assertEqual(bad["PL0D"]["so_no_P2"], 1)

    @unittest.skipUnless(REAL_AUDIT.is_file(), "audit real ausente")
    def test_real_audit(self):
        em = ON.EntryMap.load(REAL_AUDIT)
        self.assertEqual(len(em.files), 59)
        self.assertEqual(em.n_entries, 18196)
        self.assertEqual(em.n_variants, 50794)
        self.assertEqual(sum(1 for f in em.files if em.entries_of(f)), 51)
        ok, bad = em.pair_report()
        self.assertEqual(bad, {})
        self.assertEqual(len(ok), 26)
        self.assertEqual(sum(1 for f1, _ in ok.values() if em.entries_of(f1)), 22)
        self.assertEqual(em.entries_of("OVL3/MOV.OVL") & em.entries_of("OVL3/QUES.PAC") != set(), True)

    def test_regions_match_collector(self):
        import bloco_b_collector as C
        self.assertEqual(ON.REGIONS, C.REGIONS)


class FakeServer:
    def __init__(self, hits, cap=1024):
        self.hits, self.cap, self.calls = hits, cap, 0

    def __call__(self, cmd, **kw):
        assert cmd == "overlay_static_entries"
        self.calls += 1
        lo = ON.parse_hex(kw["addr_lo"]) & 0x1FFFFFFF
        hi = ON.parse_hex(kw["addr_hi"]) & 0x1FFFFFFF
        lim = min(kw.get("limit", 64), self.cap)
        sel = sorted(((a, h) for a, h in self.hits.items() if lo <= (a & 0x1FFFFFFF) < hi),
                     key=lambda t: -t[1])
        return {"ok": True, "range_hit_entries": len(sel),
                "top": [{"addr": f"0x{a:08X}", "variants": 1, "hits": h} for a, h in sel[:lim]]}


class QueryTests(unittest.TestCase):
    def test_recursive_split_complete(self):
        hits = {0x80043000 + 4 * i: 1 + i for i in range(3000)}
        srv = FakeServer(hits)
        got = ON.query_hits(srv, 0x80018800, 0x80101000)
        self.assertEqual(got, hits)
        self.assertGreater(srv.calls, 1)

    def test_small_limit_deep_recursion(self):
        hits = {0x80043000 + 4 * i: 5 for i in range(100)}
        self.assertEqual(ON.query_hits(FakeServer(hits), 0x80043000, 0x80044000, limit=8), hits)

    def test_errors(self):
        with self.assertRaises(ON.OverlayNativeError):
            ON.query_hits(lambda c, **k: {"ok": False, "error": "unknown command"})
        # servidor que nunca devolve tudo: termina com erro claro
        bad = lambda c, **k: {"ok": True, "range_hit_entries": 5, "top": []}  # noqa: E731
        with self.assertRaises(ON.OverlayNativeError):
            ON.query_hits(bad, 0x80043000, 0x80043010)


class TrackerTests(unittest.TestCase):
    def res(self, pl1=(), modes=()):
        return {"PL_1": set(pl1), "PL_2": set(), "MODES": set(modes), "BONUS": set(), "OPTS": set()}

    def test_unique_and_deltas(self):
        t = ON.NativeTracker(small_map())
        r = t.ingest({0x80018DE0: 10, 0x8008CA00: 3}, self.res(), 1, "M1")
        self.assertEqual(r["hits_novos"], 13)
        self.assertEqual(r["novas"], {"OVL3/BONUS.OVL": 1, P2A: 1})
        r = t.ingest({0x80018DE0: 14, 0x8008CA00: 3}, self.res(), 2, "M1")
        self.assertEqual(r["hits_novos"], 4)
        self.assertEqual(r["novas"], {})
        # contador menor: processo novo, usa o valor cheio
        r = t.ingest({0x80018DE0: 2}, self.res(), 3, "M2")
        self.assertEqual(r["hits_novos"], 2)
        s = t.summary()
        self.assertEqual(s["arquivos"]["OVL3/BONUS.OVL"]["hits"], 10 + 4 + 2)
        self.assertEqual(s["arquivos"]["OVL3/BONUS.OVL"]["atribuicao"], {"unica": 16})

    def test_resident_and_ambiguous(self):
        t = ON.NativeTracker(small_map())
        t.ingest({}, self.res(pl1=[P1A]), 1, "M1")            # primeiro poll: so estabelece residentes
        t.ingest({0x80043000: 7}, self.res(pl1=[P1A]), 2, "M1")
        s = t.summary()
        self.assertEqual(s["arquivos"][P1A]["observadas"], ["0x80043000"])
        self.assertEqual(s["arquivos"][P1A]["atribuicao"], {"residente": 7})
        self.assertEqual(s["arquivos"][P1B]["entradas_observadas"], 0)
        # residente fora dos candidatos -> ambigua
        t2 = ON.NativeTracker(small_map())
        t2.ingest({}, self.res(pl1=["OVL/PL99_1.OVL"]), 1, "M")
        t2.ingest({0x80043000: 2}, self.res(pl1=["OVL/PL99_1.OVL"]), 2, "M")
        a = t2.summary()["ambiguas"]
        self.assertEqual((a["entradas"], a["hits"]), (1, 2))
        self.assertEqual(a["lista"][0]["candidatos"], [P1A, P1B])
        self.assertEqual(t2.observed_total(), 0)

    def test_first_poll_is_ambiguous(self):
        t = ON.NativeTracker(small_map())
        t.ingest({0x80043000: 4}, self.res(pl1=[P1A]), 1, "M")
        self.assertEqual(t.observed_total(), 0)
        self.assertEqual(t.summary()["ambiguas"]["entradas"], 1)

    def test_resident_swap_between_polls(self):
        t = ON.NativeTracker(small_map())
        t.ingest({}, self.res(pl1=[P1A]), 1, "M")
        # A -> B entre polls; os dois sao candidatos: ambigua
        t.ingest({0x80043000: 5}, self.res(pl1=[P1B]), 2, "M")
        self.assertEqual(t.observed_total(), 0)
        self.assertEqual(t.summary()["ambiguas"]["hits"], 5)
        # A -> B quando so B e candidato (0x80043000 tem A e B; use o de A so: entrada 0x80043010 e unica)
        t.ingest({0x80043000: 5, 0x80043010: 1}, self.res(pl1=[P1B]), 3, "M")
        self.assertEqual(t.summary()["arquivos"][P1A]["atribuicao"], {"unica": 1})
        # estavel em B: atribui a B
        t.ingest({0x80043000: 9, 0x80043010: 1}, self.res(pl1=[P1B]), 4, "M")
        self.assertEqual(t.summary()["arquivos"][P1B]["observadas"], ["0x80043000"])

    def test_modes_shared_region(self):
        t = ON.NativeTracker(small_map())
        both = self.res(modes=["OVL3/MOV.OVL", "OVL3/QUES.PAC"])
        t.ingest({}, both, 1, "M")
        t.ingest({0x800E76A0: 3, 0x800E7700: 2}, both, 2, "M")   # 76A0 ambigua; 7700 so QUES
        s = t.summary()
        self.assertEqual(s["arquivos"]["OVL3/QUES.PAC"]["observadas"], ["0x800E7700"])
        self.assertEqual(s["ambiguas"]["entradas"], 1)
        # so MOV residente: 76A0 vira de MOV
        only = self.res(modes=["OVL3/MOV.OVL"])
        t.ingest({0x800E76A0: 6, 0x800E7700: 2}, only, 3, "M")   # mudou (both -> only): uniao ainda ambigua
        t.ingest({0x800E76A0: 9, 0x800E7700: 2}, only, 4, "M")
        self.assertEqual(t.summary()["arquivos"]["OVL3/MOV.OVL"]["observadas"], ["0x800E76A0"])

    def test_marks_and_characters(self):
        t = ON.NativeTracker(small_map())
        t.ingest({}, self.res(), 0, "M0")
        t.ingest({0x80043010: 1}, self.res(), 1, "M1 Ryu")        # unica de PL0C_1
        t.ingest({0x80043010: 2, 0x8008CA10: 1}, self.res(), 2, "M2")   # P2 em +0x49A00
        s = t.summary()
        self.assertEqual(s["por_marca"], {"M1 Ryu": {P1A: 1}, "M2": {P2A: 1}})
        ch = s["personagens"]["PL0C"]
        self.assertEqual((ch["entradas_total"], ch["entradas_observadas"]), (2, 1))   # mesma entrada nos dois lados
        self.assertEqual(ch["observadas_p1"], ["0x80043010"])


class MergeTests(unittest.TestCase):
    def sess(self, hits_list, sha="aaa"):
        em = small_map()
        em.sha256 = sha
        t = ON.NativeTracker(em)
        for i, h in enumerate(hits_list):
            t.ingest(h, {"PL_1": {P1A}}, i, "M")
        return t.summary()

    def test_union_and_sum(self):
        a = self.sess([{}, {0x80043010: 2, 0x80018DE0: 1}])
        b = self.sess([{}, {0x8008CA00: 4, 0x80018DE0: 3}])
        em = small_map()
        m = ON.merge_summaries(em, [a, b])
        self.assertEqual(m["arquivos"]["OVL3/BONUS.OVL"]["hits"], 4)
        self.assertEqual(m["arquivos"][P1A]["observadas"], ["0x80043010"])
        self.assertEqual(m["arquivos"][P2A]["observadas"], ["0x8008CA00"])
        ch = m["personagens"]["PL0C"]
        self.assertEqual(ch["observadas_p1"], ["0x80043000", "0x80043010"])
        miss = ON.missing_report(em, m)
        self.assertEqual(miss["personagens"]["PL0C"], [])
        self.assertEqual(miss["arquivos"][P1A], ["0x80043000"])

    def test_different_audit_refused(self):
        a, b = self.sess([{}]), self.sess([{}], sha="bbb")
        with self.assertRaises(ON.OverlayNativeError):
            ON.merge_summaries(small_map(), [a, b])
        with self.assertRaises(ON.OverlayNativeError):     # audit informado diferente das sessoes
            ON.merge_summaries(small_map(), [self.sess([{}], sha="zzz")])

    def test_cli(self):
        with tmpdir() as d:
            d = Path(d)
            audit = d / "audit.json"
            audit.write_text(json.dumps({"variants": [V("0x80018DE0", "052-OVL3/BONUS.OVL")],
                                         "image_coverage": [{"name": "052-OVL3/BONUS.OVL"}]}), encoding="utf-8")
            em = ON.EntryMap.load(audit)
            t = ON.NativeTracker(em)
            t.ingest({0x80018DE0: 2}, {}, 1, "M")
            (d / "s1").mkdir()
            (d / "s1" / "resumo.json").write_text(json.dumps({"nativo": t.summary()}), encoding="utf-8")
            out, miss = d / "soma.json", d / "falta.json"
            rc = ON.main(["merge", "--no-disc", "--audit", str(audit), "--out", str(out), "--missing", str(miss), str(d / "s1")])
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(out.read_text())["arquivos"]["OVL3/BONUS.OVL"]["entradas_observadas"], 1)
            self.assertEqual(json.loads(miss.read_text())["arquivos"]["OVL3/BONUS.OVL"], [])
            audit2 = d / "audit2.json"
            audit2.write_text(audit.read_text().replace("052", "053"), encoding="utf-8")
            self.assertEqual(ON.main(["merge", "--no-disc", "--audit", str(audit2), "--out", str(out), str(d / "s1")]), 1)


def mips(*ws):
    return b"".join(struct.pack("<I", w & 0xFFFFFFFF) for w in ws)


class ResidentProbeTest(unittest.TestCase):
    """Tres arquivos na mesma base; B tem o mesmo codigo de A e so difere nos dados."""
    BASE = 0x80043000
    F = [f"OVL/PL{i:02X}_1.OVL" for i in range(3)]

    def setUp(self):
        code_a = mips(*range(1, 65))
        code_c = mips(*range(101, 165))
        self.images = {self.F[0]: (self.BASE, b"A" * 64 + code_a), self.F[1]: (self.BASE, b"B" * 64 + code_a),
                       self.F[2]: (self.BASE, b"C" * 64 + code_c)}
        self.code = {f: [(self.BASE + 64, self.BASE + 64 + 256)] for f in self.F}
        e = f"0x{self.BASE + 64:08X}"
        self.em = ON.EntryMap([{"entry": e, "matched_recipe": "000-" + self.F[0]},
                               {"entry": e, "matched_recipe": "002-" + self.F[2]}], self.F, "s")
        self.probe = ON.ResidentProbe(self.em, self.images, self.code)

    def ram(self, f):
        data = self.images[f][1]
        return lambda a, n: data[a - self.BASE:a - self.BASE + n]

    def test_identical_code_is_aliased_to_the_file_with_variants(self):
        self.assertEqual(self.em.aliases, {self.F[1]: self.F[0]})
        self.assertEqual(self.em.entries_of(self.F[1]), self.em.entries_of(self.F[0]))
        self.assertEqual(self.probe.unresolved, [])

    def test_residents_follow_ram_contents(self):
        self.assertEqual(self.probe.residents(self.ram(self.F[0])), {"PL_1": {self.F[0]}})
        self.assertEqual(self.probe.residents(self.ram(self.F[1])), {"PL_1": {self.F[0]}})
        self.assertEqual(self.probe.residents(self.ram(self.F[2])), {"PL_1": {self.F[2]}})
        self.assertEqual(self.probe.residents(lambda a, n: bytes(n)), {})

    def test_hits_under_the_alias_count_for_the_canonical_file_once(self):
        tr = ON.NativeTracker(self.em)
        tr.ingest({}, {"PL_1": {self.F[1]}})
        tr.ingest({self.BASE + 64: 5}, {"PL_1": {self.F[1]}})
        s = tr.summary()
        self.assertEqual(tr.progress(self.F[1]), (1, 1))
        self.assertEqual(s["arquivos"][self.F[0]]["hits"], 5)
        self.assertNotIn(self.F[1], s["arquivos"])
        self.assertEqual(s["codigo_identico"], {self.F[1]: self.F[0]})


class NaturalEntriesTest(unittest.TestCase):
    def test_starts_and_returns_are_natural_and_inner_blocks_are_not(self):
        base = 0x80043000
        jal, jalr, jr_ra, nop, op = 0x0C000000, 0x0040F809, 0x03E00008, 0, 0x24020001
        data = mips(op, jal, op, op, op, jalr, op, op, jr_ra, op, nop, nop, op, op)
        ents = {base + 4 * i for i in (0, 3, 4, 7, 12, 13)}
        got = ON.natural_entries(ents, base, data, [(base, base + len(data))])
        # 0 = inicio da faixa; 3 = apos jal; 7 = apos jalr; 12 = inicio apos jr ra e padding
        self.assertEqual(sorted((a - base) // 4 for a in got), [0, 3, 7, 12])


if __name__ == "__main__":
    unittest.main()
