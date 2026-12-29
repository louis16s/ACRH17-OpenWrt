import subprocess
import tempfile
import unittest
from pathlib import Path


class TurboAccPatchTests(unittest.TestCase):
    def test_removes_unavailable_modules_but_keeps_supported_options(self):
        source = """PKG_CONFIG_DEPENDS:= \\
\tCONFIG_PACKAGE_$(PKG_NAME)_INCLUDE_BBR_CCA \\
\tCONFIG_PACKAGE_$(PKG_NAME)_INCLUDE_OFFLOADING \\
\tCONFIG_PACKAGE_$(PKG_NAME)_INCLUDE_SHORTCUT_FE \\
\tCONFIG_PACKAGE_$(PKG_NAME)_INCLUDE_SHORTCUT_FE_CM \\
\tCONFIG_PACKAGE_$(PKG_NAME)_INCLUDE_SHORTCUT_FE_DRV \\
\tCONFIG_PACKAGE_$(PKG_NAME)_INCLUDE_NFT_FULLCONE
LUCI_DEPENDS:= \\
\t+PACKAGE_$(PKG_NAME)_INCLUDE_BBR_CCA:kmod-tcp-bbr \\
\t+PACKAGE_$(PKG_NAME)_INCLUDE_OFFLOADING:kmod-nft-offload \\
\t+PACKAGE_$(PKG_NAME)_INCLUDE_SHORTCUT_FE:kmod-fast-classifier \\
\t+PACKAGE_$(PKG_NAME)_INCLUDE_SHORTCUT_FE_CM:kmod-shortcut-fe-cm \\
\t+PACKAGE_$(PKG_NAME)_INCLUDE_SHORTCUT_FE_DRV:kmod-shortcut-fe-drv \\
\t+PACKAGE_$(PKG_NAME)_INCLUDE_NFT_FULLCONE:kmod-nft-fullcone
define Package/x/config
config PACKAGE_$(PKG_NAME)_INCLUDE_OFFLOADING
\tbool \"Include Flow Offload\"
config PACKAGE_$(PKG_NAME)_INCLUDE_SHORTCUT_FE
\tbool \"Include Shortcut-FE\"
config PACKAGE_$(PKG_NAME)_INCLUDE_SHORTCUT_FE_CM
\tbool \"Include Shortcut-FE CM\"
config PACKAGE_$(PKG_NAME)_INCLUDE_SHORTCUT_FE_DRV
\tbool \"Include Shortcut-FE ECM\"
config PACKAGE_$(PKG_NAME)_INCLUDE_NFT_FULLCONE
\tbool \"Include NFT FULLCONE\"
config PACKAGE_$(PKG_NAME)_INCLUDE_BBR_CCA
\tbool \"Include BBR CCA\"
endef
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "Makefile"
            path.write_text(source)
            subprocess.run(["python3", "scripts/patch-turboacc.py", str(path)], check=True)
            result = path.read_text()
        self.assertNotIn("SHORTCUT_FE", result)
        self.assertNotIn("NFT_FULLCONE", result)
        self.assertIn("INCLUDE_OFFLOADING", result)
        self.assertIn("INCLUDE_BBR_CCA", result)
        self.assertIn("kmod-nft-offload", result)
        self.assertRegex(result, r"(?m)^\t\+PACKAGE_\$\(PKG_NAME\)_INCLUDE_OFFLOADING:kmod-nft-offload$")
        self.assertNotIn("kmod-nft-offload \\\nLUCI_PKGARCH", result)


class Ua3fMwan3PatchTests(unittest.TestCase):
    RULE = 'cmd := exec.Command("ip", "rule", "add", "fwmark", fwmark, "table", routeTable)\n'
    INJECT_RULE = 'fmt.Sprintf("mark %d", base.SO_INJECT_MARK),\n'

    def _root(self, directory):
        root = Path(directory) / "UA3F"
        (root / "internal/netfilter").mkdir(parents=True)
        (root / "internal/server/tproxy").mkdir(parents=True)
        (root / "internal/server/redirect").mkdir(parents=True)
        (root / "internal/netfilter/firewall.go").write_text(self.RULE * 4)
        for rel in ("internal/server/tproxy/nftables.go", "internal/server/redirect/nftables.go"):
            (root / rel).write_text(
                '\t\t\tfmt.Sprintf("mark %d", s.so_mark),\n'
                '\t\t\tfmt.Sprintf("mark {%s}", mark),\n'
                '\t\t\t"mark", s.tproxyFwMark,\n'
                '\t\t\t"mark set", s.tproxyFwMark,\n'
                + (self.INJECT_RULE if rel.endswith("tproxy/nftables.go") else "")
            )
        for mode in ('nfqueue', 'desync', 'netlink'):
            directory = root / 'internal/server' / mode
            directory.mkdir(parents=True)
            (directory / 'nftables.go').write_text(self.INJECT_RULE)
        for mode in ('nfqueue', 'desync', 'netlink', 'tproxy', 'redirect'):
            (root / 'internal/server' / mode / 'iptables.go').write_text(
                '"--mark", strconv.Itoa(base.SO_INJECT_MARK),\n')
        (root / 'internal/server/nfqueue/nfqueue_linux.go').write_text(
            'func (s *Server) getNextMark(packet *common.Packet, result *common.RewriteDecision) (setMark bool, mark uint32) {\n'
            '\tmark, found := packet.GetCtMark()\n}\n')
        return root

    def test_confines_ua3f_marks_to_the_low_16_bits(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self._root(directory)
            subprocess.run(["python3", "scripts/patch-ua3f-mwan3.py", str(root)], check=True)
            rule = (root / "internal/netfilter/firewall.go").read_text()
            tproxy = (root / "internal/server/tproxy/nftables.go").read_text()
            redirect = (root / "internal/server/redirect/nftables.go").read_text()

        # mwan3 keeps its id bits in 0x3f000000; every UA3F ip-rule lookup must
        # compare only the low half, and the rule needs an explicit priority so
        # that TPROXY delivery precedes mwan3's 1001+ uplink policies.
        self.assertNotIn('"fwmark", fwmark,', rule)
        self.assertEqual(rule.count('"priority", "100", "fwmark", fwmark+"/0xffff", "table", routeTable'), 4)
        for source in (tproxy, redirect):
            # matches must be masked...
            self.assertIn('fmt.Sprintf("mark & 0xffff == %d", s.so_mark)', source)
            self.assertIn('fmt.Sprintf("mark & 0xffff == {%s}", mark)', source)
            self.assertIn('"mark & 0xffff ==", s.tproxyFwMark', source)
            # ...and assignments must preserve whatever mwan3 already set.
            self.assertIn('"mark set (mark & 0xffff0000) |", s.tproxyFwMark', source)
            self.assertNotIn('fmt.Sprintf("mark %d", s.so_mark)', source)
            self.assertNotIn('"mark set", s.tproxyFwMark', source)
        self.assertIn('fmt.Sprintf("mark & 0xffff == %d", base.SO_INJECT_MARK)', tproxy)

    def test_refuses_source_that_lost_the_expected_constructs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self._root(directory)
            (root / "internal/server/tproxy/nftables.go").write_text("package tproxy\n")
            result = subprocess.run(["python3", "scripts/patch-ua3f-mwan3.py", str(root)],
                                    capture_output=True)
        self.assertNotEqual(result.returncode, 0)



class ImmortalSSLDefaultPatchTests(unittest.TestCase):
    def test_replaces_immortal_openssl_default_and_is_idempotent(self):
        slash = chr(92)
        source = "\n".join(("DEFAULT_PACKAGES += " + slash, "\tlibustream-openssl " + slash, "\tbase-files")) + "\n"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'target.mk'
            path.write_text(source)
            command = ['python3', 'scripts/patch-immortal-ssl-default.py', str(path)]
            subprocess.run(command, check=True, capture_output=True)
            subprocess.run(command, check=True, capture_output=True)
            result = path.read_text()
        self.assertIn("\tlibustream-mbedtls " + slash + "\n", result)
        self.assertNotIn('libustream-openssl', result)

    def test_rejects_unrecognized_target_defaults(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'target.mk'
            path.write_text('DEFAULT_PACKAGES +=\n\tbusybox\n')
            result = subprocess.run(['python3', 'scripts/patch-immortal-ssl-default.py', str(path)],
                                    capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Unexpected ImmortalWrt target defaults', result.stderr)


class FootstrapVersionPatchTests(unittest.TestCase):
    def test_pins_release_version_after_copying_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'Makefile').write_text('PKG_NAME:=luci-theme-footstrap\nLUCI_NAME:=luci-theme-footstrap\n')
            result = subprocess.run(['python3', 'scripts/patch-footstrap-version.py', str(root), '0.14.17'],
                                    capture_output=True)
            makefile = (root / 'Makefile').read_text()
        self.assertEqual(result.returncode, 0)
        self.assertIn('PKG_VERSION:=0.14.17', makefile)

    def test_rejects_unexpected_version_or_package_layout(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'Makefile').write_text('PKG_NAME:=luci-theme-footstrap\nPKG_VERSION:=0.1.0\n')
            result = subprocess.run(['python3', 'scripts/patch-footstrap-version.py', str(root), '0.14.17'],
                                    capture_output=True)
        self.assertNotEqual(result.returncode, 0)


class SmartDnsPatchTests(unittest.TestCase):
    def test_default_and_explicit_device_lists(self):
        patch = Path(__file__).resolve().parents[1] / 'scripts/smartdns-loopback.patch'
        old = ('\t[ ! -z "$devices" ] && devices="$devices lo"\n'
               '\t[ -z "$devices" ] && devices="-"\n')
        with tempfile.TemporaryDirectory() as tmp:
            init = Path(tmp) / 'package/openwrt/files/etc/init.d/smartdns'
            init.parent.mkdir(parents=True)
            init.write_text('devices="$1"\n' + old + 'echo "$devices"\n')
            subprocess.run(['patch', '-p1', '-i', str(patch)], cwd=tmp, check=True,
                           capture_output=True)
            for devices, expected in [('', '-'), ('lo', 'lo'), ('br-lan', 'br-lan lo'),
                                      ('lo br-lan', 'lo br-lan'), ('br-lan lo', 'br-lan lo'),
                                      ('wlo', 'wlo lo')]:
                with self.subTest(devices=devices):
                    result = subprocess.check_output(['sh', str(init), devices], text=True)
                    self.assertEqual(result.strip(), expected)

    def test_service_state_is_only_committed_on_change_or_migration(self):
        scripts = Path(__file__).resolve().parents[1] / 'scripts'
        for variant in ('openwrt', 'immortalwrt'):
            patch = (scripts / f'smartdns-state-{variant}.patch').read_text()
            body = '\n'.join(line[1:] for line in patch.splitlines()[3:] if line.startswith('+'))
            prelude = """
uci() {
    case "$*" in
        'commit smartdns') echo commit ;;
        '-q batch') cat >/dev/null ;;
    esac
}
old_port=6053
old_enabled=1
old_auto_set_dnsmasq=0
port=6053
enabled=1
auto_set_dnsmasq=0
redirect=
uci_batch=
"""
            for change in ('', 'port=6153', 'enabled=0', 'auto_set_dnsmasq=1',
                           'redirect=none; uci_batch=migrating'):
                with self.subTest(variant=variant, change=change):
                    output = subprocess.check_output(['sh', '-c', prelude + change + '\n' + body], text=True)
                    self.assertEqual(output.splitlines(), ['commit'] if change else [])


if __name__ == "__main__":
    unittest.main()
