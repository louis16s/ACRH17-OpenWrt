from pathlib import Path
import runpy
import unittest

stamp = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scripts/fast_version.py'))['stamp']


class FastVersionTests(unittest.TestCase):
    def test_rollover_and_upstream_revision(self):
        for distro in ('OpenWrt', 'ImmortalWrt'):
            old = '24.10-SNAPSHOT-20261229-0018'
            desc = f'{distro} {old} 014b4eb'
            files = {
                'etc/openwrt_version': '014b4eb\n',
                'etc/openwrt_release': f"DISTRIB_RELEASE='{old}'\nDISTRIB_DESCRIPTION='{desc}'\nDISTRIB_REVISION='r0-014b4eb'\n",
                'etc/banner': f' {distro} {old}, 014b4eb\n',
                'usr/lib/os-release': f'VERSION_ID="{old.lower()}"\nOPENWRT_RELEASE="{desc}"\nOPENWRT_BUILD_DATE="123"\n',
            }
            version = stamp(files, '2026-12-31T16:01:00Z', 'b' * 40)
            self.assertEqual(version, '24.10-SNAPSHOT-20270101-0001')
            self.assertIn("DISTRIB_REVISION='r0-014b4eb'", files['etc/openwrt_release'])
            self.assertIn(f'{distro} {version} bbbbbbb', files['etc/openwrt_release'])
            self.assertIn(f'{version}, bbbbbbb', files['etc/banner'])
            self.assertEqual(files['etc/openwrt_version'], 'bbbbbbb\n')
            self.assertIn(version.lower(), files['usr/lib/os-release'])
            self.assertIn('OPENWRT_BUILD_DATE="1798732860"', files['usr/lib/os-release'])

    def test_reject_unstamped_base(self):
        with self.assertRaises(ValueError):
            stamp({'etc/openwrt_release': "DISTRIB_RELEASE='unknown'"}, '2026-01-01T00:00:00Z', 'a' * 40)
