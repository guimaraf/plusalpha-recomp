"""Metrica de cobertura: testes com fixtures sinteticas (sem disco real)."""
import importlib.util
import zlib
from pathlib import Path
import unittest

SPEC = importlib.util.spec_from_file_location(
    'coverage_metric', Path(__file__).resolve().parents[1] / 'coverage_metric.py')
cm = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cm)


def excl_doc(items, lo='0x80100000', hi='0x80100100'):
    return {'exe': {'text_lo': lo, 'text_hi': hi},
            'exclusions': [{'lo': a, 'hi': b, 'category': c, 'reason': 'x'}
                           for a, b, c in items]}


class RangesTest(unittest.TestCase):
    def test_duplicate_ranges_count_once_legacy_double(self):
        funcs, ranges = cm.parse_ranges(
            '# c\nF 80100000\nF 80100000\nR 80100000 10\nR 80100000 10\nR 80100010 8\n')
        self.assertEqual({0x80100000}, funcs)
        words = cm.covered_word_set(ranges, 0x80100000, 0x80100100)
        self.assertEqual(6, len(words))
        self.assertEqual(10, sum(ln // 4 for _, ln in ranges))


class DispatchTest(unittest.TestCase):
    def test_ignores_extern_comments_and_pair_table(self):
        text = (
            'extern void func_80100000(CPUState* cpu);\n'
            '/* {0x80100004u, 0x0u, 1u, 1u, func_80100004}, */\n'
            '    {0x80100008u, 0x80100008u},\n'
            '    {0x8010000Cu, 0x00000000u, 0u, 1u, func_8010000C},\n')
        self.assertEqual({0x8010000C}, cm.parse_dispatch(text))


class ExclusionTest(unittest.TestCase):
    def test_overlap_rejected(self):
        doc = excl_doc([('0x80100000', '0x80100020', 'padding'),
                        ('0x80100010', '0x80100030', 'dados')])
        with self.assertRaises(cm.ExclusionError):
            cm.load_exclusions(doc)

    def test_outside_text_and_bad_category_rejected(self):
        with self.assertRaises(cm.ExclusionError):
            cm.load_exclusions(excl_doc([('0x80100000', '0x80100200', 'dados')]))
        with self.assertRaises(cm.ExclusionError):
            cm.load_exclusions(excl_doc([('0x80100000', '0x80100010', 'outra')]))

    def test_coverage_inside_exclusion_detected(self):
        t_lo, t_hi, excl = cm.load_exclusions(
            excl_doc([('0x80100000', '0x80100010', 'padding')]))
        m = cm.exe_metrics({1}, [(0x80100008, 16)], {0x80100020}, t_lo, t_hi, excl)
        self.assertEqual(2, m['covered_in_exclusions']['padding'])
        self.assertEqual(64 - 4, m['code_words'])
        self.assertEqual(2, m['covered_words'])  # 0x80100010 e 0x80100014


class CheckTest(unittest.TestCase):
    @staticmethod
    def report(cov=10, ent=5, ov_cov=100, ov_ent=7):
        return {'exe': {'covered_words': cov, 'dispatch_entries': 3, 'functions': 2,
                        'covered_in_exclusions': {'dados': 0}},
                'overlays': {'files': [{'name': 'A', 'covered_words': ov_cov,
                                        'entries': ov_ent}]}}

    def test_regressions_detected_and_equal_or_greater_passes(self):
        base = cm.baseline_from(self.report())
        self.assertEqual([], cm.check(self.report(), base, False))
        self.assertEqual([], cm.check(self.report(cov=11, ov_cov=101, ov_ent=8), base, False))
        errs = cm.check(self.report(cov=9), base, False)
        self.assertTrue(any('exe.covered_words' in e for e in errs))
        errs = cm.check(self.report(ov_cov=99, ov_ent=6), base, False)
        self.assertEqual(2, len(errs))
        self.assertEqual([], cm.check(self.report(ov_cov=1, ov_ent=1), base, True))

    def test_coverage_in_exclusions_fails(self):
        r = self.report()
        r['exe']['covered_in_exclusions'] = {'dados': 1}
        self.assertTrue(cm.check(r, cm.baseline_from(self.report()), False))


class VariantMatchTest(unittest.TestCase):
    def test_match_mismatch_and_outside_window(self):
        base = 0x1000
        data = bytes(range(256)) * 4  # 1024 bytes
        r1, r2 = (0x1000, 16), (0x1100, 8)
        good = zlib.crc32(data[0x100:0x108], zlib.crc32(data[0:16]))
        v_ok = {'ranges': [r1, r2], 'crc': good, 'entry': 0x80001000}
        v_bad = {'ranges': [r1, r2], 'crc': good ^ 1, 'entry': 0x80001000}
        v_out = {'ranges': [(0x1400, 8)], 'crc': 0, 'entry': 0x80001400}
        hit, miss = cm.match_variants([v_ok, v_bad, v_out], data, base)
        self.assertEqual([v_ok], hit)
        self.assertEqual([v_bad], miss)
        m = cm.overlay_metrics([v_ok, v_bad, v_out], [('F', 1, data, base)])
        row = m['files'][0]
        self.assertEqual(6, row['covered_words'])
        self.assertEqual((1, 1, 1), (row['variants_matched'], row['crc_mismatch'],
                                     row['entries']))
        self.assertEqual(2, m['total']['unmatched'])

    def test_extent_denominator_clips_coverage_and_labels_rows(self):
        base = 0x1000
        data = bytes(range(256)) * 4
        r_in, r_out = (0x1100, 16), (0x1200, 16)
        v_in = {'ranges': [r_in], 'crc': zlib.crc32(data[0x100:0x110]), 'entry': 0x80001100}
        v_out = {'ranges': [r_out], 'crc': zlib.crc32(data[0x200:0x210]), 'entry': 0x80001200}
        files = [('E', 1, data, base), ('F', 2, data, base)]
        m = cm.overlay_metrics([v_in, v_out], files, {'E': (0x1100, 0x40)})
        e, f = m['files']
        self.assertEqual(('extent', 16, 4), (e['denominator'], e['size_words'], e['covered_words']))
        self.assertEqual(256, e['file_size_words'])
        self.assertEqual(('file', 256, 8), (f['denominator'], f['size_words'], f['covered_words']))

    def test_load_extents_reads_only_extent_images(self):
        import json, tempfile
        profile = {'images': [
            {'method': 'fixed_address_files', 'files': ['OVL3/BONUS.OVL']},
            {'method': 'fixed_address_extents', 'extents': [
                {'file': 'OVL3/MOV.OVL', 'address': '0x800E76A0', 'size': 5732}]}]}
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'overlays.json'
            path.write_text(json.dumps(profile))
            self.assertEqual({'OVL3/MOV.OVL': (0xE76A0, 5732)}, cm.load_extents(path))
            self.assertEqual({}, cm.load_extents(Path(d) / 'missing.json'))
            self.assertEqual({}, cm.load_extents(None))

    def test_latest_build_overlays_by_name(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.assertIsNone(cm.latest_build_overlays(root))
            for name, sub in (('build-auto-20260101-000000', 'retained-overlays'),
                              ('build-auto-20260102-000000', 'static-overlays'),
                              ('build-auto-20260103-000000', None)):
                (root / name).mkdir()
                if sub:
                    (root / name / sub).mkdir()
                    (root / name / sub / 'overlays_static.c').write_text('')
            self.assertEqual(root / 'build-auto-20260102-000000/static-overlays/overlays_static.c',
                             cm.latest_build_overlays(root))

    def test_parse_overlays_static_entry_mapping(self):
        text = (
            'static const uint32_t psx_ov_static_ranges_00000[] = { 0x00001000u, 0x10u };\n'
            'static const uint32_t psx_ov_static_ranges_00001[] = { 0x00001000u, 0x10u };\n'
            'static const PsxOvVariant psx_ov_variants[2] = {\n'
            '    { psx_ov_static_ranges_00000, 1u, 0x11111111u, f0 },\n'
            '    { psx_ov_static_ranges_00001, 1u, 0x22222222u, f1 },\n};\n'
            'static const PsxOvEntry psx_ov_entries[1] = {\n'
            '    { 0x80001000u, 0u, 2u },\n};\n')
        vs = cm.parse_overlays_static(text)
        self.assertEqual([0x80001000] * 2, [v['entry'] for v in vs])
        self.assertEqual([(0x1000, 0x10)], vs[0]['ranges'])


class CodeDenominatorTest(unittest.TestCase):
    @staticmethod
    def fixture():
        base = 0x1000
        data = bytes(range(256)) * 4
        # cobre 0x1010..0x1020 (dentro do codigo) e 0x1100..0x1108 (fora do codigo)
        v_in = {'ranges': [(0x1010, 16)], 'crc': zlib.crc32(data[0x10:0x20]), 'entry': 1}
        v_out = {'ranges': [(0x1100, 8)], 'crc': zlib.crc32(data[0x100:0x108]), 'entry': 2}
        return [v_in, v_out], [('F', 1, data, base), ('G', 2, data, base)]

    def test_code_metric_per_file_total_and_outside(self):
        vs, files = self.fixture()
        m = cm.overlay_metrics(vs, files, None, {'F': [(0x1008, 0x1018), (0x1020, 0x1028)]})
        f, g = m['files']
        self.assertEqual((6, 2, 33.3333, 4), (f['code_words'], f['code_covered_words'],
                                           f['code_pct'], f['covered_outside_code']))
        self.assertNotIn('code_words', g)
        c = m['total']['code']
        self.assertEqual((1, 1, 6, 2, 4), (c['files'], c['files_without_map'], c['code_words'],
                                           c['covered_words'], c['covered_outside_code']))
        # metrica oficial inalterada: arquivo inteiro, 6 palavras cobertas
        self.assertEqual((256, 6), (f['size_words'], f['covered_words']))
        self.assertEqual(512, m['total']['size_words'])

    def test_without_map_keeps_legacy_output(self):
        vs, files = self.fixture()
        a = cm.overlay_metrics(vs, files)
        b = cm.overlay_metrics(vs, files, None, {})
        self.assertEqual(a, b)
        self.assertNotIn('code', a['total'])
        self.assertFalse(any('code_words' in r for r in a['files']))

    def test_emit_excludes_data_gaps_and_load(self):
        import json, tempfile
        fx = {'coberto': [['0x10', '0x20', 4], ['0x28', '0x30', 2]],
              'codigo_nao_coberto': [['0x20', '0x28', 2]], 'incerto': []}
        cmap = {'arquivos': {'OVL/X_1.OVL': {'base': '0x43000', 'faixas': fx},
                             'OVL/Y_1.OVL': {'base': '0x43000', 'faixas': {
                                 'coberto': [['0x10', '0x18', 2], ['0x20', '0x30', 4]],
                                 'codigo_nao_coberto': [], 'incerto': []}}}}
        doc = cm.build_overlay_code_map(cmap)
        self.assertEqual(2, doc['schema'])
        self.assertEqual([['0x43010', '0x43030']], doc['files']['OVL/X_1.OVL']['ranges'])
        self.assertEqual([['0x43010', '0x43018'], ['0x43020', '0x43030']],
                         doc['files']['OVL/Y_1.OVL']['ranges'])
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'm.json'
            path.write_text(json.dumps(doc))
            self.assertEqual([(0x43010, 0x43018), (0x43020, 0x43030)],
                             cm.load_overlay_code_map(path)['OVL/Y_1.OVL'])
            self.assertEqual({}, cm.load_overlay_code_map(Path(d) / 'nada.json'))
            path.write_text(json.dumps({'schema': 1, 'files': {}}))
            with self.assertRaises(cm.InputMissing):
                cm.load_overlay_code_map(path)


if __name__ == '__main__':
    unittest.main()
