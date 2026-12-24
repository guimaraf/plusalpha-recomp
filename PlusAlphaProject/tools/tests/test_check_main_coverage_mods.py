"""Stale generated sources must not pass as a build whose mods work."""
import importlib.util
from pathlib import Path
import unittest

SPEC = importlib.util.spec_from_file_location(
    'check_main_coverage', Path(__file__).resolve().parents[1] / 'check_main_coverage.py')
coverage = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(coverage)
CONFIG = '[recompiler]\nmod_instruction_sites = ["0x80178E38", "0x80172F94"]\n'


class ModSiteTests(unittest.TestCase):
    def test_all_sites_across_files(self):
        self.assertEqual(coverage.missing_mod_sites(
            ['psx_mod_instruction(cpu, 0x80178E38u, 0xA0220000u);',
             'psx_mod_instruction(cpu, 0x80172F94u, 0xA02239C0u);'], CONFIG), set())

    def test_comment_or_plain_code_is_not_a_hook(self):
        self.assertEqual(coverage.missing_mod_sites(
            ['/* 0x80178E38: 0xA0220000 */ psx_mod_instruction(cpu, 0x80172F94u, 0u);'],
            CONFIG), {0x80178E38})


if __name__ == '__main__':
    unittest.main()
