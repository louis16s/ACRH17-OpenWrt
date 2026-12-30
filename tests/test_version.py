from pathlib import Path
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/firmware-version.py'
WORKFLOW = (ROOT / '.github/workflows/build.yml').read_text()

# The shape include/version.mk has upstream, quoted so a rewording is a failure.
VERSION_MK = """\
VERSION_NUMBER:=$(call qstrip,$(CONFIG_VERSION_NUMBER))
VERSION_NUMBER:=$(if $(VERSION_NUMBER),$(VERSION_NUMBER),24.10-SNAPSHOT)

VERSION_CODE:=$(call qstrip,$(CONFIG_VERSION_CODE))
VERSION_CODE:=$(if $(VERSION_CODE),$(VERSION_CODE),$(REVISION))
"""


def workflow_step(label):
    body = WORKFLOW.split('      - ' + label + '\n', 1)[1].split('\n      - ', 1)[0]
    return textwrap.dedent(body.split('        run: |\n', 1)[1])


class BuildClockTests(unittest.TestCase):
    def test_workflow_attempt_drives_version_and_both_make_invocations(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ('openwrt/include', 'logs', 'artifacts'):
                (root / name).mkdir(parents=True)
            (root / 'scripts').symlink_to(SCRIPT.parent)
            (root / 'openwrt/include/version.mk').write_text(VERSION_MK)
            output = root / 'output'
            env = dict(os.environ, GITHUB_REPOSITORY='owner/project', GITHUB_RUN_ID='42',
                       GITHUB_RUN_ATTEMPT='2', GITHUB_OUTPUT=str(output))
            gh = """
            gh() {
                [[ "$*" == "api repos/owner/project/actions/runs/42/attempts/2 --jq .run_started_at" ]] || return 1
                echo 2026-12-29T16:18:05Z
            }
            """
            subprocess.run(['bash', '-ec', gh + workflow_step('id: stamp')],
                           env=env, cwd=root, check=True, stdout=subprocess.DEVNULL)
            stamp = dict(line.split('=', 1) for line in output.read_text().splitlines())
            self.assertEqual(stamp, {'version': '20261230-0018', 'epoch': '1798561085'})
            env.update(VERSION_STAMP=stamp['version'], BUILD_EPOCH=stamp['epoch'], VARIANT_SHA='123abcd' + '0' * 33)
            build = """
            nproc() { echo 4; }
            make() { echo "$*" >> ../calls; [[ "$1" == -j1 ]]; }
            """
            subprocess.run(['bash', '-ec', build + workflow_step('name: Compile firmware')],
                           env=env, cwd=root / 'openwrt', check=True)
            args = ('V=s CONFIG_VERSION_NUMBER=24.10-SNAPSHOT-20261230-0018 '
                    'CONFIG_VERSION_CODE=123abcd SOURCE_DATE_EPOCH=1798561085')
            self.assertEqual((root / 'calls').read_text().splitlines(), ['-j4 ' + args, '-j1 ' + args])
            self.assertEqual((root / 'artifacts/version.txt').read_text(),
                             'version=24.10-SNAPSHOT-20261230-0018\nrevision=123abcd\nsource_date_epoch=1798561085\n')


class FirmwareVersionTests(unittest.TestCase):
    def run_script(self, body, stamp='20260913-2359'):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'version.mk'
            path.write_text(body, encoding='utf-8')
            return subprocess.run([sys.executable, str(SCRIPT), str(path), stamp],
                                  capture_output=True, text=True)

    def test_appends_the_stamp_to_the_upstream_fallback(self):
        result = self.run_script(VERSION_MK)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual('24.10-SNAPSHOT-20260913-2359', result.stdout.strip())

    def test_rejects_a_rewritten_fallback(self):
        result = self.run_script('VERSION_NUMBER:=$(CONFIG_VERSION_NUMBER)\n')
        self.assertEqual(1, result.returncode)
        self.assertIn('expected one VERSION_NUMBER fallback', result.stderr)

    def test_rejects_two_fallbacks(self):
        result = self.run_script(VERSION_MK + VERSION_MK)
        self.assertEqual(1, result.returncode)
        self.assertIn('found 2', result.stderr)

    def test_rejects_a_stamp_that_is_not_a_build_time(self):
        result = self.run_script(VERSION_MK, stamp='2026-09-13 23:59')
        self.assertEqual(1, result.returncode)
        self.assertIn('YYYYMMDD-HHMM', result.stderr)

    def test_requires_both_arguments(self):
        result = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True)
        self.assertEqual(1, result.returncode)
        self.assertIn('usage:', result.stderr)


if __name__ == '__main__':
    unittest.main()
