"""Exercise UCI list expansion and package exclusion checks."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

class DefaultsTests(unittest.TestCase):
    def test_footstrap_is_the_default_and_legacy_argon_is_migrated(self):
        text = (ROOT / 'files/etc/uci-defaults/90-acrh17').read_text()
        migration = text.index("uci -q set luci.main.mediaurlbase='/luci-static/footstrap'")
        guard = text.index('uci -q set network.lan.ipaddr=')
        self.assertLess(migration, guard)
        self.assertIn("= '/luci-static/argon'", text[:guard])
        self.assertIn("uci -q set luci.main.mediaurlbase='/luci-static/footstrap'", text[guard:])
        config = (ROOT / 'configs/acrh17.config').read_text()
        self.assertIn('CONFIG_PACKAGE_luci-theme-footstrap=y', config)
        self.assertNotIn('CONFIG_PACKAGE_luci-theme-argon=y', config)
        sources = (ROOT / 'sources.env').read_text()
        self.assertIn('FOOTSTRAP_COMMIT=031940ac6de9fc566986c6c3524a479e6b41badd', sources)
        self.assertIn('FOOTSTRAP_VERSION=0.14.17', sources)
        prepare = (ROOT / 'scripts/prepare.sh').read_text()
        self.assertIn('patch-footstrap-version.py', prepare)
        self.assertIn('footstrap-source/luci-theme-footstrap package/', prepare)
        self.assertNotIn('luci-theme-argon', prepare)

    def test_firmware_matrix_keeps_only_the_two_campus_distributions(self):
        build = (ROOT / '.github/workflows/build.yml').read_text()
        fast = (ROOT / '.github/workflows/fast-image.yml').read_text()
        self.assertIn("('openwrt-campus', 'codex/openwrt-24.10'", build)
        self.assertIn("('immortalwrt-campus', 'codex/immortalwrt-24.10'", build)
        self.assertEqual(build.count("('openwrt-campus',"), 1)
        self.assertEqual(build.count("('immortalwrt-campus',"), 1)
        self.assertNotIn('singlewan', build + fast)
        release = (ROOT / '.github/workflows/release.yml').read_text()
        for workflow in (build, fast):
            self.assertIn('uses: ./.github/workflows/release.yml', workflow)
            self.assertIn('matrix: ${{ needs.resolve.outputs.matrix }}', workflow)
        self.assertIn("needs.image.result == 'success' && (github.event_name == 'push' || inputs.variant == 'both')", fast)
        self.assertIn('Expected one RT-ACRH17 sysupgrade image for $variant', release)
        defaults = (ROOT / 'files/etc/uci-defaults/90-acrh17').read_text()
        self.assertIn('for service in watchcat ddns mwan3; do', defaults)


    def test_immortal_defaults_use_only_the_mbedtls_provider(self):
        config = (ROOT / 'configs/acrh17.config').read_text()
        self.assertIn('# CONFIG_PACKAGE_libustream-openssl is not set', config)
        prepare = (ROOT / 'scripts/prepare.sh').read_text()
        self.assertIn(' *immortalwrt*) python3 "$PROJECT/scripts/patch-immortal-ssl-default.py" include/target.mk ;;', prepare)

    def test_smartdns_is_enabled_on_ipv4_only_listener(self):
        text = (ROOT / 'files/etc/uci-defaults/90-acrh17').read_text()
        self.assertIn("uci -q set smartdns.@smartdns[0].enabled='1'", text)
        self.assertIn("uci -q set smartdns.@smartdns[0].port='6053'", text)
        self.assertIn("uci -q set smartdns.@smartdns[0].ipv6_server='0'", text)

    def test_fresh_dns_cache_and_rc_order(self):
        text = (ROOT / 'files/etc/uci-defaults/90-acrh17').read_text()
        install = text.split('uci -q set network.lan.ipaddr=', 1)[1]
        self.assertIn("uci -q set dhcp.@dnsmasq[0].cachesize='256'", install)
        self.assertIn("uci -q set smartdns.@smartdns[0].cache_size='1024'", install)
        self.assertIn("uci -q delete 'dhcp.@dnsmasq[0].min_cache_ttl'", install)
        self.assertNotRegex(install, r'(?m)^\s*/etc/init.d/\w+ (?:start|restart|reload)\b')
        self.assertEqual(install.count("uci -q commit system"), 1)
        self.assertEqual(install.count("uci -q commit luci"), 1)

    def test_fresh_install_hardening(self):
        text = (ROOT / 'files/etc/uci-defaults/90-acrh17').read_text()
        body = text[text.index("uci -q set network.lan.ipaddr="):text.index("uci -q set ua3f.enabled")]
        mock = """uci() {
    case "$2" in
        delete) return 1 ;;
        set|add_list) echo "$3" ;;
    esac
}
passwd() { cat >/dev/null; }
"""
        lines = subprocess.run(['sh', '-c', mock + body], check=True,
                               capture_output=True, text=True).stdout.splitlines()
        for setting in ('dropbear.@dropbear[0].Interface=lan',
                        'dropbear.@dropbear[0].PasswordAuth=off',
                        'dropbear.@dropbear[0].RootPasswordAuth=off',
                        'uhttpd.main.listen_https=192.168.5.1:443',
                        'uhttpd.main.redirect_https=1',
                        'firewall.lan_dns.proto=tcp udp',
                        'firewall.lan_dns.target=DNAT',
                        'firewall.no_plain_dns.dest=wan',
                        'firewall.no_plain_dns.target=REJECT',
                        'firewall.no_direct_smartdns.dest_port=6053'):
            self.assertIn(setting, lines)
        for name, host, fallback in (('tencent_doh_primary', 'doh.pub', 0),
                                     ('aliyun_doh_primary', 'dns.alidns.com', 1),
                                     ('aliyun_doh_secondary', 'dns.alidns.com', 1)):
            self.assertIn(f'smartdns.{name}.type=https', lines)
            self.assertIn(f'smartdns.{name}.tls_host_verify={host}', lines)
            self.assertIn(f'smartdns.{name}.fallback={fallback}', lines)

    def test_each_existing_uplink_receives_all_probe_targets(self):
        text = (ROOT / 'files/etc/uci-defaults/90-acrh17').read_text()
        block = text.split('if [ -x /etc/init.d/mwan3 ]; then\n', 1)[1].split('\nfi\n', 1)[0]
        mock = '''uci() {
shift
case "$1:$2" in
get:acrh17.settings.mwan3_interface) echo 'wan wanb usbwan';;
get:acrh17.settings.mwan3_probe_ip) echo '223.5.5.5 119.29.29.29 114.114.114.114';;
show:mwan3.usbwan) return 1;;
get:*.family) echo ipv4;;
add_list:*) echo "$2";;
esac
}
'''
        result = subprocess.run(['sh', '-c', mock + block], text=True, capture_output=True, check=True)
        self.assertEqual(set(result.stdout.splitlines()), {
            f'mwan3.{interface}.track_ip={ip}' for interface in ('wan', 'wanb')
            for ip in ('223.5.5.5', '119.29.29.29', '114.114.114.114')})

    def test_ntp_final_defaults(self):
        script = ROOT / 'files/etc/uci-defaults/zz-acrh17-ntp'
        self.assertGreater(script.name, '99-default-settings-chinese')
        mock = """
uci() {
case "$2:$3" in
get:system.ntp.server) echo "$old" ;;
get:system.ntp.dhcp_interface) echo "$iface" ;;
*) echo "$2 $3" ;;
esac
}
"""
        domains = 'ntp.tencent.com ntp1.aliyun.com ntp.ntsc.ac.cn cn.ntp.org.cn'
        peers = '121.199.69.55 203.107.6.88 8.149.241.96 ' + domains
        openwrt = ' '.join(f'{i}.openwrt.pool.ntp.org' for i in range(4))
        immortal = 'time.apple.com time1.google.com time.cloudflare.com pool.ntp.org'
        replace = ['delete system.ntp.server'] + [
            'add_list system.ntp.server=' + x for x in peers.split()]
        wan = ['add_list system.ntp.dhcp_interface=wan']
        for old, iface, writes in [
            (domains, '', replace + wan), (openwrt, '', replace + wan),
            (immortal, '', replace + wan), ('121.199.69.55 ' + domains, '', replace + wan),
            ('120.25.108.11 ntp.aliyun.com ntp.tencent.com pool.ntp.org', '', replace + wan),
            (domains, 'wan2', replace), ('time.lan', '', []), ('', '', []),
            (peers, '', wan), (peers, 'wan', []),
        ]:
            result = subprocess.run(['sh', '-c', mock + script.read_text()], text=True,
                                    env={'old': old, 'iface': iface}, capture_output=True, check=True)
            self.assertEqual(result.stdout.splitlines(), writes + (['commit system'] if writes else []), old)

    def test_wifi_keys_by_band(self):
        text = (ROOT / 'files/etc/uci-defaults/90-acrh17').read_text()
        body = text[text.index('for iface in $(uci show wireless'):text.index('uci -q commit wireless')]
        mock = """
uci() {
case "$1:$2:$3" in
show:wireless:) echo wireless.ap=wifi-iface ;;
-q:get:wireless.ap.device) echo radio0 ;;
-q:get:wireless.radio0.band) echo "$test_band" ;;
-q:set:wireless.ap.key=*) echo "$3" ;;
esac
}
"""
        for band, key in [('2g', 'louis16s'), ('5g', 'password')]:
            result = subprocess.run(['sh', '-c', mock + body], env={'test_band': band},
                                    text=True, capture_output=True, check=True)
            self.assertEqual(result.stdout.strip(), 'wireless.ap.key=' + key)

    def test_unused_services_are_disabled_ahead_of_the_guard(self):
        # /etc/rc.d appears in no keep.d entry and nand_do_upgrade deletes and
        # recreates the rootfs_data volume, so a disable done here is lost on
        # every upgrade while the guard below returns early. watchcat would then
        # ping 8.8.8.8 every 6h and force a reboot, so the disables must sit
        # ahead of the guard to be re-applied whenever this script reappears.
        text = (ROOT / 'files/etc/uci-defaults/90-acrh17').read_text()
        before_guard = text.split("uci -q set network.lan.ipaddr=", 1)[0]
        with tempfile.TemporaryDirectory() as d:
            Path(d, 'init.d').mkdir()
            for service in ('watchcat', 'ddns', 'mwan3', 'smartdns', 'ua3f'):
                script = Path(d, 'init.d', service)
                script.write_text(f'echo "{service} $1"\n')
                script.chmod(0o755)
            mock = 'chmod() { :; }\nuci() { :; }\nawk() { return 0; }\n'
            body = '\n'.join(before_guard.replace('/etc/init.d/', './init.d/').splitlines()[1:])
            result = subprocess.run(['sh', '-c', mock + body], cwd=d,
                                    text=True, capture_output=True, check=True)
        disabled = {line.split()[0] for line in result.stdout.splitlines()
                    if line.endswith(' disable')}
        self.assertEqual(disabled, {'watchcat', 'ddns', 'mwan3'})

    def test_p910nd_driver_blobs_survive_upgrade(self):
        # The p910nd hotplug script appends /opt/p910nd_drivers to
        # /etc/sysupgrade.conf, but that file is itself in no keep.d entry, so
        # the entry is cleared by the first upgrade and the blobs are dropped by
        # the next one. Keep the directory directly.
        keep = (ROOT / 'files/lib/upgrade/keep.d/acrh17').read_text()
        # sysupgrade strips comments and blank lines before calling find, so the
        # path has to survive that filter.
        listed = {line for line in keep.splitlines()
                  if line.strip() and not line.startswith('#')}
        self.assertIn('/opt/p910nd_drivers', listed)

    def test_excluded_package_cannot_reappear(self):
        with tempfile.TemporaryDirectory() as d:
            requested, resolved = Path(d) / 'requested', Path(d) / 'resolved'
            requested.write_text('# CONFIG_PACKAGE_mwan3 is not set\n')
            resolved.write_text('CONFIG_PACKAGE_mwan3=y\n')
            result = subprocess.run(['python3', str(ROOT / 'scripts/verify-config.py'), str(requested), str(resolved)], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Excluded package selected: mwan3', result.stderr)

    def test_build_cache_is_enabled(self):
        config = (ROOT / 'configs/acrh17.config').read_text()
        self.assertIn('CONFIG_DEVEL=y', config)
        self.assertIn('CONFIG_CCACHE=y', config)

    def test_required_build_and_feature_symbols_cannot_disappear(self):
        for symbol in ('CONFIG_IB', 'CONFIG_IB_STANDALONE', 'CONFIG_CCACHE',
                       'CONFIG_LUCI_LANG_zh_Hans',
                       'CONFIG_PACKAGE_luci-app-turboacc_INCLUDE_OFFLOADING'):
            with self.subTest(symbol=symbol), tempfile.TemporaryDirectory() as d:
                requested, resolved = Path(d) / 'requested', Path(d) / 'resolved'
                requested.write_text(symbol + '=y\n')
                resolved.write_text('')
                result = subprocess.run(['python3', str(ROOT / 'scripts/verify-config.py'), str(requested), str(resolved)], capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(symbol, result.stderr)

    def test_factory_wifi_modes_are_set_by_band(self):
        text = (ROOT / 'files/etc/uci-defaults/90-acrh17').read_text()
        self.assertIn('2g) uci -q set wireless."$radio".htmode=\'HT20\'', text)
        self.assertIn('5g) uci -q set wireless."$radio".htmode=\'VHT80\'', text)

    def test_ua3f_factory_mode_is_nfqueue(self):
        text = (ROOT / 'files/etc/uci-defaults/90-acrh17').read_text()
        factory = text.index('uci -q set network.lan.ipaddr=')
        commit = text.index('uci -q commit ua3f')
        self.assertIn("uci -q set ua3f.main.server_mode='NFQUEUE'", text[factory:commit])

    def test_retained_installation_skips_factory_defaults(self):
        text = (ROOT / 'files/etc/uci-defaults/90-acrh17').read_text()
        guard = text.split("uci -q set network.lan.ipaddr=", 1)[0]
        for marker, password in ((1, 0), (0, 1), (0, 0)):
            mock = """chmod() { :; }
uci() { case "$1:$2:$3" in -q:get:acrh17.settings.defaults_applied) echo MARKER;; esac; }
awk() { return PASSWORD; }
""".replace('MARKER', str(marker)).replace('PASSWORD', '0' if password else '1')
            result = subprocess.run(['sh', '-c', mock + guard + '\necho APPLY_FACTORY_DEFAULTS'], capture_output=True, text=True, check=True)
            self.assertEqual('APPLY_FACTORY_DEFAULTS' in result.stdout, not (marker or password))
