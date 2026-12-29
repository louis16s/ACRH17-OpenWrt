"""Run the actual release shell with a local stand-in for GitHub."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import textwrap
import unittest

WORKFLOW = Path(__file__).resolve().parents[1] / '.github/workflows/release.yml'
SCRIPT = textwrap.dedent(WORKFLOW.read_text().split('        run: |\n', 1)[1])
MOCK = """
gh() {
    case "$2" in
        view)
            if [[ "$*" == *isDraft* ]]; then return 1; fi
            (cd uploaded && ls -1)
            if [[ "$EXTRA" == yes ]]; then echo unexpected.zip; fi ;;
        create) mkdir uploaded ;;
        upload)
            shift 3
            while [[ "$1" != --repo ]]; do cp "$1" uploaded/ || return 1; shift; done ;;
        edit) touch published ;;
        *) return 1 ;;
    esac
}
"""


@unittest.skipUnless(shutil.which('jq') and shutil.which('sha256sum'), 'requires jq and sha256sum')
class ReleaseTests(unittest.TestCase):
    def exercise(self, prefix, fault='', real=None):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            matrix, names = [], []
            for distro in ('openwrt', 'immortalwrt'):
                variant = distro + '-campus'
                artifact = root / 'release-input' / f'{prefix}-{variant}-42'
                name = distro + '-ipq40xx-generic-asus_rt-ac42u-squashfs-sysupgrade.bin'
                names.append(variant + '-' + name)
                if real:
                    artifact.parent.mkdir(exist_ok=True)
                    artifact.symlink_to(real / {'openwrt': 'OpenWrt', 'immortalwrt': 'ImmortalWrt'}[distro])
                    sha = (artifact / 'project-commit.txt').read_text().strip()
                else:
                    artifact.mkdir(parents=True)
                    sha = hashlib.sha256(distro.encode()).hexdigest()[:40]
                    (artifact / name).write_text(variant)
                    (artifact / 'extra.log').write_text('ignore')
                    (artifact / 'project-commit.txt').write_text(sha)
                    (artifact / 'version.txt').write_text(f'version=24.10-SNAPSHOT-20261229-2338\nrevision={sha[:7]}\n')
                    digest = hashlib.sha256(variant.encode()).hexdigest()
                    (artifact / 'sha256sums').write_text(f'{digest} *{name}\n')
                matrix.append(dict(id=variant, sha=sha))
            if fault == 'missing':
                matrix.pop()
            if fault == 'checksum':
                (artifact / name).write_text('changed')
            if fault == 'timestamp':
                (artifact / 'version.txt').write_text(f'version=24.10-SNAPSHOT-20261229-0001\nrevision={sha[:7]}\n')
            env = dict(PATH=os.environ['PATH'], BUILD_MATRIX=json.dumps(dict(include=matrix)),
                       GITHUB_RUN_ID='42', GITHUB_REPOSITORY='test/project', GITHUB_SHA=sha,
                       ARTIFACT_PREFIX=prefix, EXTRA='yes' if fault == 'extra' else 'no')
            result = subprocess.run(['bash', '-c', MOCK + SCRIPT], cwd=root, env=env,
                                    text=True, capture_output=True)
            self.assertEqual((root / 'published').exists(), not fault, result.stderr)
            if fault:
                self.assertNotEqual(result.returncode, 0)
                return
            self.assertEqual(result.returncode, 0, result.stderr)
            out = root / 'uploaded'
            self.assertEqual(sorted(p.name for p in out.iterdir()), sorted(names + ['sha256sums']))
            self.assertEqual(sorted((out / 'sha256sums').read_text().splitlines()),
                             sorted(hashlib.sha256((out / n).read_bytes()).hexdigest() + '  ' + n for n in names))

    def test_both_workflows(self):
        for prefix in ('RT-ACRH17', 'fast-firmware'):
            self.exercise(prefix)

    def test_incomplete_or_inconsistent_release_is_blocked(self):
        for fault in ('missing', 'checksum', 'timestamp', 'extra'):
            with self.subTest(fault=fault):
                self.exercise('fast-firmware', fault)
