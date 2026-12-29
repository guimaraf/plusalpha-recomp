"""recomplauncher.json must only name mods, options and resources that ship."""
import json
from pathlib import Path
import re
import tomllib
import unittest

PROJECT = Path(__file__).resolve().parents[2]
LAUNCHER_H = PROJECT.parent / 'recomp-ui/src/recomp_launcher.h'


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
                    values = ['true', 'false'] if entry['type'] == 'boolean' else [c['value'] for c in entry['choice']]
                    self.assertIn(value, values)

    def test_every_port_mod_has_a_setting(self):
        offered = {tuple(a.split('=')[1].split('/')) for a in self.mod_args()
                   if a.startswith('--mod=')}
        shipped = {(m['id'], f['id']) for m in self.manifests.values() for f in m['feature']}
        self.assertEqual(offered, shipped)

    def test_launcher_shows_the_whole_description(self):
        """The launcher copies each text into a fixed buffer and cuts the rest without notice."""
        header = LAUNCHER_H.read_text(encoding='utf-8')
        defines = dict(re.findall(r'#define (\w+) (\d+)', header))

        def room(struct):
            body = re.search(r'typedef struct %s \{(.*?)\} %s;' % (struct, struct), header, re.S).group(1)
            size = re.search(r'char description\[(\w+)\]', body).group(1)
            return int(defines.get(size, size))

        for manifest in self.manifests.values():
            texts = [('RecompLauncherCModPackage', manifest)]
            for key in ('feature', 'option', 'resource'):
                texts += [('RecompLauncherCMod' + key.capitalize(), e) for e in manifest.get(key, [])]
            for struct, entry in texts:
                with self.subTest(mod=manifest['id'], struct=struct, id=entry['id']):
                    self.assertLess(len(entry.get('description', '').encode('utf-8')), room(struct))

    def test_extra_fighters_are_named_everywhere(self):
        manifest = self.manifests['explusalpha.versus.extra-characters']
        setting = next(s for s in self.profile['settings'] if s['id'] == 'extra_characters')
        for name in ('Evil Sakura', 'Sagat', 'Hayate', 'Blanka'):
            for text in (manifest['description'], manifest['feature'][0]['description'], setting['help']):
                self.assertIn(name, text)

    def test_first_choice_leaves_the_game_launcher_in_charge(self):
        for setting in self.profile['settings']:
            if setting.get('in') == 'args':
                self.assertEqual(setting['choices'][0]['args'], [], setting['id'])

    def test_optional_input_is_a_single_argument(self):
        for item in self.profile['inputs']:
            if item.get('optional'):
                token = '{input:%s}' % item['id']
                uses = [a for a in self.profile['start']['args'] if token in a]
                self.assertTrue(uses)
                self.assertNotIn(token, uses)

    def test_the_ex2_disc_goes_to_every_mod_that_asks_for_it(self):
        want = []
        for path in sorted((PROJECT / 'mods/preloaded/packages').glob('*/*/manifest.toml')):
            manifest = tomllib.loads(path.read_text(encoding='utf-8'))
            want += ['--mod-resource=%s/%s/%s={input:ex2}' % (manifest['id'], r['feature'], r['id'])
                     for r in manifest.get('resource', []) if r['id'] == 'ex2-disc']
        self.assertEqual(sorted(a for a in self.profile['start']['args'] if '{input:ex2}' in a), sorted(want))


if __name__ == '__main__':
    unittest.main()
