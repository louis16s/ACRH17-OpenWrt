from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1] / 'files/etc'


class BootNetworkTests(unittest.TestCase):
    def test_factory_channels(self):
        text = (ROOT / 'uci-defaults/90-acrh17').read_text()
        body = text[text.index('for radio in $(uci show wireless'):text.index('for iface in $(uci show wireless')]
        mock = """uci() {
case "$1:$2:$3" in
show:wireless:) echo wireless.radio0=wifi-device; echo wireless.radio1=wifi-device ;;
-q:get:wireless.radio0.band) echo 5g ;;
-q:get:wireless.radio1.band) echo 2g ;;
-q:set:*.channel=*|-q:set:*.htmode=*) echo "$3" ;;
esac
}
"""
        result = subprocess.check_output(['sh', '-c', mock + body], text=True)
        self.assertEqual(result.splitlines(), [
            'wireless.radio0.channel=auto', 'wireless.radio0.htmode=VHT80',
            'wireless.radio1.channel=auto', 'wireless.radio1.htmode=HT20'])

    def test_ntp_retry(self):
        def hook(kind):
            script = (ROOT / 'hotplug.d' / kind / '95-acrh17-time').read_text()
            return script.replace('/var/run/', './').replace('/etc/init.d/sysntpd', 'service_mock')

        mock = """service_mock() {
case "$1" in
enabled) test "$state" != disabled ;;
running) test "$state" != stopped ;;
restart) echo restart ;;
esac
}
"""
        for state, action, interface, synced, count in [
            ('running', 'ifup', 'wan', '', 1),
            ('running', 'ifup', 'wan', 'step', 0),
            ('running', 'ifup', 'wan', 'stratum', 0),
            ('disabled', 'ifup', 'wan', '', 0),
            ('stopped', 'ifup', 'wan', '', 0),
            ('running', 'ifup', 'lan', '', 0),
            ('running', 'ifdown', 'wan', '', 0),
        ]:
            with self.subTest(state=state, action=action, interface=interface, synced=synced), tempfile.TemporaryDirectory() as d:
                body = mock + f'ACTION={synced}\n' + hook('ntp')
                body += f'ACTION={action}\nINTERFACE={interface}\nstate={state}\n' + hook('iface') * 2
                self.assertEqual(subprocess.check_output(['sh', '-c', body], cwd=d, text=True),
                                 'restart\n' * count)
