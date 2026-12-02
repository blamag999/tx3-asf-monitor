import unittest
from unittest.mock import patch
from lan_tools import magic_packet, neighbors

class LanToolsTests(unittest.TestCase):
    def test_packet(self):
        self.assertEqual(magic_packet("02:11:22:33:44:55"),
                         bytes.fromhex("ff"*6 + "021122334455"*16))
    def test_invalid(self):
        for mac in ("bad", "ff:ff:ff:ff:ff:ff", "00:00:00:00:00:00"):
            with self.subTest(mac=mac), self.assertRaises(ValueError):
                magic_packet(mac)
    @patch("lan_tools.subprocess.check_output")
    def test_neighbors(self, command):
        command.return_value = b'[{"dst":"192.168.1.2","lladdr":"02:11:22:33:44:55","state":["STALE"]},{"dst":"192.168.1.3","state":["FAILED"]}]'
        self.assertEqual(len(neighbors("eth0")), 1)
        command.assert_called_once_with(
            ["ip", "-j", "neigh", "show", "dev", "eth0"], timeout=3)
