"""recomplauncher.json must only name mods, options and resources that ship."""
import json
from pathlib import Path
import tomllib
import unittest

PROJECT = Path(__file__).resolve().parents[2]


class LauncherProfileTests(unittest.TestCase):
    def setUp(self):
        self.profile = json.loads((PROJECT / 'recomplauncher.json').read_text(encoding='utf-8'))
        self.manifests = {}
        for path in (PROJECT / 'mods/preloaded/packages').glob('*/*/manifest.toml'):
            manifest = tomllib.loads(path.read_text(encoding='utf-8'))
            self.manifests[manifest['id']] = manifest

    def mod_args(self):
        args = list(self.profile['start']['args'])
        for setting in self.profile['settings']:
            if setting.get('in') == 'args':
                for choice in setting['choices']:
                    args += choice['args']
        return [a for a in args if a.startswith('--mod')]

    def test_mod_arguments_match_the_shipped_manifests(self):
        args = self.mod_args()
        self.assertTrue(args)
        for arg in args:
            with self.subTest(arg=arg):
                flag, target, value = arg.split('=', 2)
                ids = target.split('/')
                manifest = self.manifests[ids[0]]
                self.assertIn(ids[1], [f['id'] for f in manifest['feature']])
                if flag == '--mod':
                    self.assertEqual(len(ids), 2)
                    self.assertIn(value, ('on', 'off'))
                    continue
                self.assertEqual(len(ids), 3)
                kind = {'--mod-option': 'option', '--mod-resource': 'resource'}[flag]
                entry = next(e for e in manifest[kind]
                             if e['feature'] == ids[1] and e['id'] == ids[2])
                if kind == 'option':
                    self.assertIn(value, [c['value'] for c in entry['choice']])

    def test_every_port_mod_has_a_setting(self):
        offered = {tuple(a.split('=')[1].split('/')) for a in self.mod_args()
                   if a.startswith('--mod=')}
        shipped = {(m['id'], f['id']) for m in self.manifests.values() for f in m['feature']}
        self.assertEqual(offered, shipped)

    def test_first_choice_leaves_the_game_launcher_in_charge(self):
        for setting in self.profile['settings']:
            if setting.get('in') == 'args':
                self.assertEqual(setting['choices'][0]['args'], [], setting['id'])

    def test_optional_input_is_a_single_argument(self):
        for item in self.profile['inputs']:
            if item.get('optional'):
                token = '{input:%s}' % item['id']
                uses = [a for a in self.profile['start']['args'] if token in a]
                self.assertEqual(len(uses), 1)
                self.assertNotEqual(uses[0], token)


if __name__ == '__main__':
    unittest.main()
