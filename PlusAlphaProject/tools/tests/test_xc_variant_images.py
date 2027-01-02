"""Testes de tools/xc_variant_images.py: imagens de codigo das variantes Sagat, Evil Sakura, Hayate, Blanka e Kairi, e da Pullum com o patch, para o AOT.

Os testes de cabecalho nao precisam de disco. As conferencias das imagens precisam de disc-a (so le o disco;
o disco do EX2 nao e usado) e sao puladas sem ele."""
import hashlib
import struct
import sys
import unittest
import zlib
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOOLS), str(TOOLS / "tests")]

import xc_variant_images as X  # noqa: E402

CUE = TOOLS.parent / "disc-a" / "Street Fighter EX Plus Alpha (USA).cue"


class HeaderParsing(unittest.TestCase):
    def test_arrays_structs_and_defines(self):
        H = X.load_headers()
        self.assertEqual(len(H["throw"]["sg_block_side1"]), 435)
        self.assertEqual(H["throw"]["SG_BLOCK_BASE_SIDE2"], 0x80096200)
        self.assertEqual(H["throw"]["sg_patches_side1"][0], [0x80043408, 0x8004C860, 0x800479B0])
        self.assertEqual(len(H["special"]["sp_block_side2"]), 910)
        self.assertEqual(H["super"]["su_area2_side1"][:3], [0x80046C20, 588, 0x80047970])
        self.assertEqual(len(H["super"]["su_block3_side2"]), 557)
        self.assertEqual(len(H["voice"]["sv_block_side1"]), 70)
        self.assertEqual(H["voice"]["SV_DATA_OFF"], 0x120)
        self.assertEqual(len(H["es"]["es_ops_side1"]), 681)
        self.assertEqual(H["es"]["es_ops_side1"][0][:2], [X.ES_COPY, 0])

    def test_parse_rejects_nothing_silently(self):
        text = "static const uint32_t a[3] = {0x1u, 2u, 0xFFFFFFFFu};\n#define B 0x10u\n"
        path = Path(__file__).with_name("_tmp_header.h")
        try:
            path.write_text(text, encoding="utf-8")
            self.assertEqual(X.parse_header(path), {"B": 16, "a": [1, 2, 0xFFFFFFFF]})
        finally:
            path.unlink(missing_ok=True)


def have_disc():
    return CUE.with_suffix(".bin").is_file() or CUE.is_file()


@unittest.skipUnless(have_disc(), "precisa de disc-a")
class GeneratedImages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.disc = X.open_disc(CUE)
        cls.H = X.load_headers()
        cls.first = X.generate(cls.disc, cls.H)
        cls.second = X.generate(cls.disc, cls.H)

    def test_two_images_per_fighter_with_the_expected_names_and_bases(self):
        self.assertEqual(sorted(self.first), ["AKUMA_1.bin", "AKUMA_2.bin", "ALLEN_1.bin", "ALLEN_2.bin", "BLANKA_1.bin", "BLANKA_2.bin", "CHUNLI_1.bin", "CHUNLI_2.bin", "CJACK_1.bin", "CJACK_2.bin", "EVIL_RYU_1.bin", "EVIL_RYU_2.bin", "EVIL_SAKURA_1.bin", "EVIL_SAKURA_2.bin", "GUILE_1.bin", "GUILE_2.bin",
                                             "HAYATE_1.bin", "HAYATE_2.bin", "KAIRI_1.bin", "KAIRI_2.bin", "PULLUM_1.bin", "PULLUM_2.bin", "RYU_1.bin", "RYU_2.bin",
                                             "SAGAT_1.bin", "SAGAT_2.bin", "SHIN_AKUMA_1.bin", "SHIN_AKUMA_2.bin", "ZANGIEF_1.bin", "ZANGIEF_2.bin"])
        self.assertEqual(len({m["sha256"] for _b, m, _w, _c in self.first.values()}), len(X.VARIANTS))
        for name, (body, manifest, win, _cls) in self.first.items():
            self.assertEqual(manifest["load_addr"], hex(X.OVL_BASE[int(name[-5]) - 1]))
            self.assertEqual(len(body), manifest["size"])
            self.assertEqual(hashlib.sha256(body).hexdigest(), manifest["sha256"])
            self.assertTrue(0 < len(body) <= X.WINDOW and len(body) % 4 == 0)

    def test_deterministic(self):
        for name in self.first:
            self.assertEqual(self.first[name][0], self.second[name][0])
            self.assertEqual(self.first[name][1], self.second[name][1])

    def test_excluded_ranges_are_aligned_ordered_disjoint_and_hashed(self):
        for name, (body, manifest, win, _cls) in self.first.items():
            previous = win.base
            self.assertTrue(manifest["excluded_ranges"] or name[:-6] in X.SECRET_SPEED, name)    # so duas palavras trocadas: nada a excluir
            for item in manifest["excluded_ranges"]:
                start, end = int(item["start"], 16), int(item["end"], 16)
                self.assertTrue(start % 4 == 0 and end % 4 == 0 and start < end, name)
                self.assertGreaterEqual(start, previous, f"{name}: sobreposicao em {item['start']}")
                self.assertLessEqual(end, win.base + len(body))
                self.assertTrue(item["reason"].strip())
                self.assertEqual(hashlib.sha256(body[start - win.base:end - win.base]).hexdigest(), item["sha256"])
                previous = end

    def test_entries_are_aligned_unique_and_outside_excluded_ranges(self):
        for name, (body, manifest, win, _cls) in self.first.items():
            entries = [int(e, 16) for e in manifest["entries"]]
            self.assertEqual(entries, sorted(set(entries)))
            self.assertTrue(entries, name)
            ranges = [(int(r["start"], 16), int(r["end"], 16)) for r in manifest["excluded_ranges"]]
            for entry in entries:
                self.assertTrue(entry % 4 == 0 and win.base <= entry < win.base + len(body), name)
                self.assertFalse(any(lo <= entry < hi for lo, hi in ranges), f"{name}: 0x{entry:08X} excluido")
                fighter, side = name[:-4].rsplit("_", 1)
                declared = [e + X.SIDE_DELTA * (int(side) - 1) for e in X.EXTRA_ENTRIES.get(fighter, ())]
                if entry in win.written or entry in declared:
                    continue
                # Unica excecao: ponto de retorno de um desvio. A instrucao de estoque 8 bytes antes foi trocada
                # pelo plugin por um `j` para codigo novo, e a propria entrada continua sendo byte de estoque.
                hook = entry - 8
                word = struct.unpack_from("<I", body, hook - win.base)[0]
                self.assertIn(hook, win.written, f"{name}: 0x{entry:08X} nao e codigo escrito pelo plugin")
                self.assertEqual(word >> 26, 2, f"{name}: 0x{entry:08X} sem `j` do plugin 8 bytes antes")
                self.assertEqual(_cls[entry - win.base], X.STOCK, f"{name}: 0x{entry:08X}")

    def test_sagats_victory_routine_is_declared_whole(self):
        # sem estas raizes a rotina inteira caia no interpretador: o ponto de volta dos desvios a cortava antes do `jr ra`
        for side in (0, 1):
            body, manifest, win, _cls = self.first[f"SAGAT_{side + 1}.bin"]
            entries = {int(e, 16) for e in manifest["entries"]}
            table = 0x8004C594 + X.SIDE_DELTA * side - win.base
            states = struct.unpack_from("<9I", body, table)
            self.assertLessEqual({0x8004823C + X.SIDE_DELTA * side, *states}, entries)

    def test_every_non_excluded_byte_is_stock_or_plugin_written(self):
        for name, (body, manifest, win, _cls) in self.first.items():
            side = int(name[-5]) - 1
            stock = X.stock_window_bytes(self.disc, name.rsplit("_", 1)[0], side)
            excluded = [(int(r["start"], 16), int(r["end"], 16)) for r in manifest["excluded_ranges"]]
            zeroed = [(int(r["start"], 16), int(r["end"], 16)) for r in manifest["excluded_ranges"]
                      if r["reason"] in (X.REASON_STALE, X.REASON_RUNTIME)]
            for offset in range(0, len(body), 4):
                addr = win.base + offset
                if any(lo <= addr < hi for lo, hi in zeroed):
                    self.assertEqual(body[offset:offset + 4], bytes(4), f"{name}: byte nao escrito nao zerado")
                if any(lo <= addr < hi for lo, hi in excluded):
                    continue
                if addr in win.written:
                    continue
                self.assertLess(offset, len(stock), f"{name}: 0x{addr:08X} nao e do arquivo nem do plugin")
                self.assertEqual(body[offset:offset + 4], stock[offset:offset + 4])

    def test_written_words_match_the_recipe_headers(self):
        """Segunda implementacao, so com as palavras dos cabecalhos, na ordem do C (sem a classe Window)."""
        H = self.H
        for side in (0, 1):
            n = side + 1
            ref = {}
            for prefix, base_key, block_key, patch_key in (
                    ("throw", f"SG_BLOCK_BASE_SIDE{n}", f"sg_block_side{n}", f"sg_patches_side{n}"),
                    ("special", f"SP_BLOCK_BASE_SIDE{n}", f"sp_block_side{n}", f"sp_patches_side{n}")):
                for k, w in enumerate(H[prefix][block_key]):
                    ref[H[prefix][base_key] + 4 * k] = w
                for addr, value, _old in H[prefix][patch_key]:
                    ref[addr] = value
            sup = H["super"]
            for k, w in enumerate(sup[f"su_block_side{n}"]):
                ref[sup[f"SU_BLOCK_BASE_SIDE{n}"] + 4 * k] = w
            for k, w in enumerate(sup[f"su_block2_side{n}"]):
                ref[sup[f"su_area2_side{n}"][0] + 4 * k] = w
            for k, w in enumerate(sup[f"su_block3_side{n}"]):
                ref[sup[f"su_area3_side{n}"][0] + 4 * k] = w
            for addr, value, _old in sup[f"su_patches_side{n}"]:
                ref[addr] = value
            voice = H["voice"]
            for k, w in enumerate(voice[f"sv_block_side{n}"]):
                ref[voice[f"SV_BLOCK_BASE_SIDE{n}"] + 4 * k] = w
            for addr, value, _old in voice[f"sv_patches_side{n}"]:
                ref[addr] = value
            body, _manifest, win, _cls = self.first[f"SAGAT_{n}.bin"]
            runtime = range(voice[f"SV_BLOCK_BASE_SIDE{n}"] + voice["SV_DATA_OFF"],
                            voice[f"SV_BLOCK_BASE_SIDE{n}"] + voice["SV_DATA_OFF"] + voice["SV_DATA_BYTES"], 4)
            motion = (0x800445F0, 0x8008DFF0)[side]
            for addr, word in ref.items():
                self.assertEqual(struct.unpack_from("<I", body, addr - win.base)[0], word,
                                 f"SAGAT_{n}: 0x{addr:08X}")
            self.assertEqual(sorted(set(win.written) - set(ref) - set(runtime)),
                             [motion + 4 * k for k in (0, 1, 2, 5, 8)])
            for addr in runtime:
                self.assertEqual(body[addr - win.base:addr - win.base + 4], bytes(4))

    def test_ex2_patch_words_match_the_header_and_the_disc_data_is_left_out(self):
        for name, (key, p) in X.EX2_PATCHES.items():
            H = self.H[key]
            for n in (1, 2):
                body, manifest, win, _cls = self.first[f"{name}_{n}.bin"]
                base, _code, end, _copy, last = (a + X.SIDE_DELTA * (n - 1) for a in H[f"{p}_layout"])
                ref = {base + 4 * k: w for k, w in enumerate(X.ex2_patch_words(H, p, n))}     # com as tabelas lidas do disco do EX2
                rows = H[f"{p}_patches_side{n}"]
                if name == "PULLUM":                                # o Drill Purrus, no mesmo overlay
                    rows = rows + self.H["pullum"][f"pul_patches_side{n}"]
                    ref.update({self.H["pullum"][f"PUL_BLOCK_SIDE{n}"] + 4 * k: w for k, w in enumerate(self.H["pullum"][f"pul_block_side{n}"])})
                ref.update({a: w for a, w, _old in rows if a < X.PAC_BASE[n - 1] and a >= win.base})
                self.assertEqual(set(win.written), set(ref) | set(range(end, last, 4)), name)
                for addr, word in ref.items():
                    self.assertEqual(struct.unpack_from("<I", body, addr - win.base)[0], word)
                self.assertFalse(any(body[end - win.base:]))
                entries = {int(e, 16) - X.SIDE_DELTA * (n - 1) for e in manifest["entries"]}
                self.assertLessEqual(set(H[f"{p}_entries"]), entries)

    def test_chunli_words_match_the_header_and_the_disc_data_is_left_out(self):
        H = self.H["chunli"]
        for n in (1, 2):
            body, manifest, win, _cls = self.first[f"CHUNLI_{n}.bin"]
            base = H[f"CHL_BASE_SIDE{n}"]
            ref = {base + 4 * k: w for k, w in enumerate(H[f"chl_words_side{n}"])}
            ref.update({a: w for a, w, _old in H[f"chl_patches_side{n}"] if a < X.PAC_BASE[n - 1]})
            data = range(base + 4 * H["CHL_WORDS"], H[f"CHL_DATA_SIDE{n}"] + H["CHL_DATA_BYTES"], 4)
            self.assertEqual(set(win.written), set(ref) | set(data))
            for addr, word in ref.items():
                self.assertEqual(struct.unpack_from("<I", body, addr - win.base)[0], word)
            self.assertFalse(any(body[data.start - win.base:]))
            entries = {int(e, 16) - X.SIDE_DELTA * (n - 1) for e in manifest["entries"]}
            self.assertLessEqual(set(H["chl_entries"]), entries)

    def test_hayate_words_match_the_header(self):
        self.check_imported("HAYATE")

    def test_blanka_words_match_the_header(self):
        self.check_imported("BLANKA")

    def test_kairi_words_match_the_header(self):
        self.check_imported("KAIRI")

    def check_imported(self, name):
        key, p, up = X.IMPORTED[name]
        H = self.H[key]
        for side in (0, 1):
            n, delta = side + 1, X.SIDE_DELTA * side
            body, _manifest, win, _cls = self.first[f"{name}_{n}.bin"]
            ref = {}
            for k, (base, _words, _name) in enumerate(H[f"{p}_runs_side{n}"]):
                ref.update({base + 4 * j: w for j, w in enumerate(H[f"{p}_run{n}_{k}"])})
            for addr, value, _old in H[f"{p}_motion_side{n}"] + H[f"{p}_patches_side{n}"]:
                ref[addr] = value
            runtime = set(range(H[f"{up}_VOICE_AREA"] + delta, X.PAC_BASE[side], 4))
            for area in ("WAVES", "SHOCK"):
                if f"{up}_{area}_AREA" in H:
                    start = H[f"{up}_{area}_AREA"] + delta
                    runtime |= set(range(start, start + H[f"{up}_{area}_BYTES"], 4))
            self.assertFalse(runtime & set(ref))
            for addr, word in ref.items():
                self.assertEqual(struct.unpack_from("<I", body, addr - win.base)[0], word, f"{name}_{n}: 0x{addr:08X}")
            self.assertEqual(set(win.written), set(ref) | runtime)

    def test_evil_sakura_words_match_the_header_ops(self):
        H = self.H["es"]
        for side in (0, 1):
            body, _manifest, win, _cls = self.first[f"EVIL_SAKURA_{side + 1}.bin"]
            sources = [self.disc.read(p) for p in H["es_src_path"]]
            ref = {}
            lookup = lambda a: ref[a] if a in ref else struct.unpack_from("<I", win_stock, a - win.base)[0]
            win_stock = X.stock_window_bytes(self.disc, "EVIL_SAKURA", side) + bytes(X.WINDOW)
            for op, src, a, b, c, d in H[f"es_ops_side{side + 1}"]:
                if op == X.ES_COPY:
                    for k in range(0, b, 4):
                        ref[c + k] = struct.unpack_from("<I", sources[src], a + k)[0]
                elif op == X.ES_RAMCOPY:
                    for k in range(0, b, 4):
                        ref[c + k] = lookup(a + k)
                elif op in (X.ES_W32, X.ES_W32_GUARD):
                    ref[a] = b
                elif op == X.ES_REBASE:
                    for k in range(b):
                        ref[a + 8 * k] = (lookup(a + 8 * k) + c) & 0xFFFFFFFF
            inside = {a: w for a, w in ref.items() if 0 <= a - win.base < X.WINDOW}
            self.assertEqual(set(inside), set(win.written))
            for addr, word in inside.items():
                self.assertEqual(struct.unpack_from("<I", body, addr - win.base)[0], word, f"0x{addr:08X}")

    def test_recipe_tools_regenerate_the_committed_words(self):
        layouts = X.python_layouts(self.H)
        X.verify_tools_match_headers(self.H, layouts)
        import evil_sakura_recipe as ES
        files = X.es_files(self.disc)
        for side in (0, 1):
            self.assertTrue(X.es_tool_matches_header(self.H, side, ES.Recipe(side, files)))

    def test_voice_data_that_needs_the_ex2_disc_is_a_zero_placeholder(self):
        for side in (0, 1):
            n = side + 1
            body, manifest, win, _cls = self.first[f"SAGAT_{n}.bin"]
            data = self.H["voice"][f"SV_BLOCK_BASE_SIDE{n}"] + self.H["voice"]["SV_DATA_OFF"]
            ranges = [r for r in manifest["excluded_ranges"] if int(r["start"], 16) == data]
            self.assertEqual(len(ranges), 1)
            self.assertEqual(int(ranges[0]["end"], 16) - data, self.H["voice"]["SV_DATA_BYTES"])
            self.assertIn("EX2", ranges[0]["reason"])

    def test_stock_window_uses_the_sectors_the_game_reads(self):
        stock = X.stock_window_bytes(self.disc, "SAGAT", 0)
        self.assertEqual(len(stock), X.SG_OVL_READ)
        self.assertEqual(len(X.stock_window_bytes(self.disc, "EVIL_SAKURA", 1)), X.SAKURA_OVL_SIZE)

    def test_guard_failure_is_an_error(self):
        side = 0
        layouts = X.python_layouts(self.H)
        broken = {k: dict(v) for k, v in self.H.items()}
        patches = [list(p) for p in broken["throw"]["sg_patches_side1"]]
        patches[0][2] ^= 0x10                      # palavra "antiga" que o arquivo nao tem, e a nova nao e a atual
        patches[0][1] ^= 0x10
        broken["throw"]["sg_patches_side1"] = patches
        with self.assertRaisesRegex(X.GeneratorError, "guarda"):
            X.sagat_window(self.disc, side, broken, layouts)


if __name__ == "__main__":
    unittest.main()
