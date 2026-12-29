from pathlib import Path
import json
import runpy
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/fast-base.py'


class FastBaseTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.ui = runpy.run_path(str(SCRIPT))['UI']
        for name in ['sources.env', 'configs/acrh17.config', 'scripts/prepare.sh',
                     'scripts/patch-theme.py', 'scripts/mwan3-hotplug.patch', 'package/uuplugin/Makefile',
                     'package/uuplugin/files/etc/init.d/uuplugin', 'files/etc/config/acrh17',
                     *['package/uuplugin/files/' + p for p in self.ui]]:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('original')
        subprocess.run(['git', 'init', '-q'], cwd=self.root, check=True)
        subprocess.run(['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.org',
                        'commit', '-qm', 'baseline', '--allow-empty'], cwd=self.root, check=True)
        (self.root / 'base').mkdir()
        subprocess.run([sys.executable, SCRIPT, 'stamp', 'base'], cwd=self.root, check=True)

    def stage(self):
        return subprocess.run([sys.executable, SCRIPT, 'check', 'base', 'overlay'],
                              cwd=self.root, capture_output=True, text=True)

    def test_ui_only(self):
        theme = Path('usr/share/ucode/luci/template/themes/footstrap/footer.ut')
        (self.root / 'files' / theme).parent.mkdir(parents=True)
        (self.root / 'files' / theme).write_text('theme')
        for name in self.ui:
            (self.root / 'package/uuplugin/files' / name).write_text('updated')
        result = self.stage()
        self.assertEqual(result.returncode, 0, result.stderr)
        for name in self.ui:
            self.assertEqual((self.root / 'overlay' / name).read_text(), 'updated')
        self.assertEqual((self.root / 'overlay' / theme).read_text(), 'theme')
        self.assertFalse((self.root / 'overlay/etc/init.d/uuplugin').exists())

    def test_reject_incompatible_changes(self):
        for name in json.loads((self.root / 'base/compatibility.json').read_text()):
            path = self.root / name
            with self.subTest(name=name):
                if name.startswith('package/uuplugin/files/') and name.split('/files/')[1] in self.ui:
                    path.unlink()
                else:
                    path.write_text('changed')
                self.assertIn('Full build required', self.stage().stderr)
                path.write_text('original')
        (self.root / 'files/etc/config/acrh17').unlink()
        self.assertIn('Overlay files removed', self.stage().stderr)

    def test_feed_patch_requires_new_packages(self):
        path = self.root / 'scripts/mwan3-hotplug.patch'
        path.write_text('changed')
        self.assertIn('Full build required: scripts/mwan3-hotplug.patch', self.stage().stderr)

    def test_theme_credit(self):
        footer = ROOT / 'files/usr/share/ucode/luci/template/themes/footstrap/footer.ut'
        self.assertEqual(footer.read_text().count('href="https://github.com/louis16s"'), 1)
