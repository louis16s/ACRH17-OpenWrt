from pathlib import Path
import hashlib
import io
import subprocess
import shutil
import tarfile
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/verify-artifacts.py'

class ArtifactTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'configs').mkdir()
        (self.root / 'configs/acrh17.config').write_text('CONFIG_PACKAGE_ua3f=y\n')
        self.image = self.root / 'openwrt-asus_rt-ac42u-squashfs-sysupgrade.bin'
        with tarfile.open(self.image, 'w') as archive:
            for name, body in [('CONTROL', b'BOARD=asus_rt-ac42u\n'), ('kernel', b'kernel'), ('root', b'hsqsROOT')]:
                info = tarfile.TarInfo('sysupgrade-asus_rt-ac42u/' + name)
                info.size = len(body)
                archive.addfile(info, io.BytesIO(body))
        (self.root / 'openwrt-asus_rt-ac42u.manifest').write_text('ua3f - 3.6.0\nlibustream-mbedtls20201210 - 1\n')
        # A repository index is not the list of packages in the image.
        (self.root / 'Packages.manifest').write_text('Package: unrelated\n')
        (self.root / 'sha256sums').write_text(hashlib.sha256(self.image.read_bytes()).hexdigest() + '  ' + self.image.name + '\n')

    def verify(self):
        return subprocess.run(['python3', str(SCRIPT), str(self.root), '--sysupgrade-only'], cwd=self.root, capture_output=True, text=True)

    def test_device_manifest_selected_even_with_package_index(self):
        self.assertEqual(self.verify().returncode, 0)

    def test_corrupt_image_rejected(self):
        with self.image.open('ab') as stream:
            stream.write(b'corruption')
        result = self.verify()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('checksum mismatch', result.stderr)

    def test_duplicate_checksum_entry_rejected(self):
        checksums = self.root / 'sha256sums'
        checksums.write_text(checksums.read_text() * 2)
        result = self.verify()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Duplicate image checksum entry', result.stderr)

    def test_conflicting_ssl_providers_rejected(self):
        with (self.root / 'openwrt-asus_rt-ac42u.manifest').open('a') as stream:
            stream.write('libustream-openssl20201210 - 1\n')
        result = self.verify()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('libustream', result.stderr)

    def test_excluded_ssl_provider_rejected_even_when_it_is_the_only_provider(self):
        (self.root / 'configs/acrh17.config').write_text(
            'CONFIG_PACKAGE_ua3f=y\n# CONFIG_PACKAGE_libustream-openssl is not set\n')
        manifest = self.root / 'openwrt-asus_rt-ac42u.manifest'
        manifest.write_text(manifest.read_text().replace('mbedtls', 'openssl'))
        result = self.verify()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Excluded package installed: libustream-openssl', result.stderr)


@unittest.skipUnless(shutil.which('mksquashfs') and shutil.which('unsquashfs'),
                     'squashfs-tools required for image content checks')
class PackagedFilesTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.uu = self.root / 'package/uuplugin/files'
        self.overlay = self.root / 'files'
        self.version = self.root / 'version.txt'
        self.version.write_text('version=24.10-SNAPSHOT-20261230-0018\nrevision=123abcd\n')
        files = {
            'etc/openwrt_release': "DISTRIB_RELEASE='24.10-SNAPSHOT-20261230-0018'\n",
            'etc/openwrt_version': '123abcd\n',
            'etc/banner': 'test banner',
            'usr/lib/os-release': 'test version',
            'etc/uci-defaults/90-acrh17': 'test defaults',
            'lib/upgrade/uuplugin.sh': 'test hook',
        }
        for name, data in files.items():
            for base in (self.root / 'tree', self.uu if name.startswith('lib/') else self.overlay):
                (base / name).parent.mkdir(parents=True, exist_ok=True)
                (base / name).write_text(data)
        rootfs = self.root / 'squashfs'
        subprocess.run(['mksquashfs', self.root / 'tree', rootfs, '-noappend',
                        '-processors', '1', '-no-progress'], check=True, capture_output=True)
        image = self.root / 'test-asus_rt-ac42u-squashfs-sysupgrade.bin'
        with tarfile.open(image, 'w') as archive:
            archive.add(rootfs, arcname='sysupgrade-asus_rt-ac42u/root')

    def verify(self, *args):
        return subprocess.run(['python3', str(SCRIPT.with_name('verify-ui.py')), 'files', '.', *args],
                              cwd=self.root, capture_output=True, text=True)

    def test_full_build_detects_stale_backend_and_wrong_stamp(self):
        args = ('--full-version', 'version.txt')
        for name in ('etc/openwrt_release', 'etc/openwrt_version', 'etc/banner', 'usr/lib/os-release'):
            (self.overlay / name).unlink()
        result = self.verify(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        (self.uu / 'lib/upgrade/uuplugin.sh').write_text('updated hook')
        self.assertIn('Packaged file mismatch: lib/upgrade/uuplugin.sh', self.verify(*args).stderr)
        self.version.write_text('version=old\nrevision=123abcd\n')
        self.assertIn('does not match version.txt', self.verify(*args).stderr)

    def test_fast_build_detects_stale_defaults_and_missing_version(self):
        result = self.verify()
        self.assertEqual(result.returncode, 0, result.stderr)
        (self.overlay / 'etc/uci-defaults/90-acrh17').write_text('updated defaults')
        self.assertIn('Packaged file mismatch: etc/uci-defaults/90-acrh17', self.verify().stderr)
        (self.overlay / 'etc/banner').unlink()
        self.assertIn('Missing firmware version override', self.verify().stderr)
