import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock
from types import SimpleNamespace
import zipfile

SPEC = importlib.util.spec_from_file_location('package_release',
    Path(__file__).resolve().parents[1] / 'package_release.py')
release = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(release)


class ReleaseArchiveTests(unittest.TestCase):
    def fixture(self, root):
        output = root / 'portable'
        (output / 'assets').mkdir(parents=True)
        (output / 'exPlusAlpha.exe').write_bytes(b'fake PE fixture; no compiler' * 100)
        (output / 'assets' / 'font.txt').write_text('runtime asset')
        files = {p.relative_to(output).as_posix(): release.sha256_file(p)
                 for p in output.rglob('*') if p.is_file()}
        release.manifest_path(output).write_text(json.dumps(dict(schema=1, files=files)))
        return output

    def test_zip_contains_only_staged_inventory_and_checksum_matches(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = self.fixture(root)
            (root / 'private-save.mcr').write_text('not staged')
            archive = root / 'portable.zip'
            release.create_archive(output, archive)
            with zipfile.ZipFile(archive) as zipped:
                self.assertEqual(set(zipped.namelist()), {'portable/config/',
                    'portable/exPlusAlpha.exe', 'portable/assets/font.txt'})
                self.assertIsNone(zipped.testzip())
            self.assertEqual(Path(str(archive) + '.sha256').read_text().split()[0],
                             release.sha256_file(archive))
            self.assertFalse(Path(str(archive) + '.partial').exists())

    def test_changed_binary_is_refused_before_zip_is_created(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = self.fixture(root)
            (output / 'exPlusAlpha.exe').write_bytes(b'changed')
            with self.assertRaises(ValueError):
                release.create_archive(output, root / 'portable.zip')
            self.assertFalse((root / 'portable.zip').exists())

    def test_extra_personal_settings_are_not_silently_archived(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = self.fixture(root)
            (output / 'settings.toml').write_text('personal state')
            with self.assertRaises(ValueError):
                release.create_archive(output, root / 'portable.zip')

    def test_existing_archive_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = self.fixture(root)
            archive = root / 'portable.zip'
            archive.write_bytes(b'existing release')
            with self.assertRaises(ValueError):
                release.create_archive(output, archive)
            self.assertEqual(archive.read_bytes(), b'existing release')

    def test_zip_inside_package_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            output = self.fixture(Path(directory))
            with self.assertRaises(ValueError):
                release.create_archive(output, output / 'portable.zip')

    def test_package_includes_recomplauncher_profile_in_manifest_and_zip(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            build, ucrt, output = root / 'build', root / 'ucrt', root / 'portable'
            build.mkdir()
            ucrt.mkdir()
            (build / 'CMakeCache.txt').write_text('\n'.join((
                'CMAKE_BUILD_TYPE:STRING=Release', 'PSX_DEBUG_TOOLS:BOOL=OFF',
                'PSX_SETUP_WIZARD:BOOL=OFF', 'PSX_NETPLAY:BOOL=ON',
                'BUILD_DECOUPLED_LAUNCHER:BOOL=OFF', 'PSX_RECOMP_UI:BOOL=ON',
                'PSX_STATIC_RUNTIME:BOOL=ON', 'RNET_ENABLE_ICE:BOOL=ON',
                'PSX_OVERLAY_SOURCE:STRING=aot')))
            for name in ('exPlusAlpha.exe', 'exPlusAlpha.execution.json', 'game.toml',
                         'psx_game_version.txt'):
                (build / name).write_text('fixture')
            (build / 'psx_mod_catalog_psx-runtime.txt').write_text('fixture.mod\n')
            (build / 'psx_mod_catalog_psx-runtime.excluded.txt').write_text('')
            (build / 'assets').mkdir()
            (build / 'assets' / 'bezel.png').write_text('fixture')
            (build / 'mods' / 'bundled' / 'fixture.mod').mkdir(parents=True)
            for name in ('objdump.exe', 'strip.exe'):
                (ucrt / name).touch()
            fake_spec = SimpleNamespace(loader=SimpleNamespace(exec_module=lambda module: None))
            # The real helper leaves a copy of the contract beside the program.
            fake_stage = SimpleNamespace(stage_execution=lambda exe, contract:
                Path(exe).with_name('exPlusAlpha.execution.json').write_text('contract'))
            archive = root / 'portable.zip'
            with mock.patch.object(release, 'collect_dlls', return_value=[]), \
                 mock.patch.object(release.subprocess, 'run'), \
                 mock.patch.object(release.importlib.util, 'spec_from_file_location', return_value=fake_spec), \
                 mock.patch.object(release.importlib.util, 'module_from_spec', return_value=fake_stage), \
                 mock.patch.object(release.os, 'walk', return_value=[]):
                release.package(build, output, ucrt, archive)
            profile = json.loads((output / 'recomplauncher.json').read_text(encoding='utf-8'))
            self.assertEqual(profile['start']['program'], ['exPlusAlpha.exe'])
            self.assertEqual({p.name for p in output.iterdir() if p.is_file()},
                             {'exPlusAlpha.exe', 'game.toml', 'recomplauncher.json', 'README.txt'})
            manifest = json.loads(release.manifest_path(output).read_text(encoding='utf-8'))
            self.assertEqual(manifest['files']['recomplauncher.json'],
                             release.sha256_file(output / 'recomplauncher.json'))
            with zipfile.ZipFile(archive) as zipped:
                self.assertEqual(json.loads(zipped.read('portable/recomplauncher.json')), profile)

    def test_diagnostic_cache_is_refused_without_running_tools(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            build = root / 'build'
            build.mkdir()
            (build / 'CMakeCache.txt').write_text('CMAKE_BUILD_TYPE:STRING=RelWithDebInfo\n')
            with self.assertRaisesRegex(ValueError, 'CMAKE_BUILD_TYPE'):
                release.package(build, root / 'output', root / 'ucrt')
            self.assertFalse((root / 'output').exists())

    RELEASE_CACHE = (
        'CMAKE_BUILD_TYPE:STRING=Release', 'PSX_DEBUG_TOOLS:BOOL=OFF',
        'PSX_SETUP_WIZARD:BOOL=OFF', 'PSX_NETPLAY:BOOL=ON',
        'BUILD_DECOUPLED_LAUNCHER:BOOL=OFF', 'PSX_RECOMP_UI:BOOL=ON',
        'PSX_STATIC_RUNTIME:BOOL=ON', 'RNET_ENABLE_ICE:BOOL=ON')

    def overlay_gate(self, cache_lines, **kwargs):
        """Erro de package() numa build sem arquivos: so as guardas do cache sao exercitadas."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            build = root / 'build'
            build.mkdir()
            (build / 'CMakeCache.txt').write_text('\n'.join(cache_lines))
            with self.assertRaises(ValueError) as caught:
                release.package(build, root / 'output', root / 'ucrt', **kwargs)
            self.assertFalse((root / 'output').exists())
            return str(caught.exception)

    def test_build_without_disc_overlays_is_refused_by_default(self):
        for extra in ((), ('PSX_OVERLAY_SOURCE:STRING=retained',)):
            with self.subTest(extra=extra):
                self.assertIn('PSX_OVERLAY_SOURCE=aot', self.overlay_gate(self.RELEASE_CACHE + extra))

    def test_overlay_gate_accepts_aot_and_explicit_retained(self):
        aot = self.RELEASE_CACHE + ('PSX_OVERLAY_SOURCE:STRING=aot',)
        self.assertIn('Arquivo obrigatorio ausente', self.overlay_gate(aot))
        self.assertIn('Arquivo obrigatorio ausente',
                      self.overlay_gate(self.RELEASE_CACHE, overlay_source='retained'))


if __name__ == '__main__':
    unittest.main()
