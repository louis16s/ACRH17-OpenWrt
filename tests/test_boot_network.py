from pathlib import Path
import subprocess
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
