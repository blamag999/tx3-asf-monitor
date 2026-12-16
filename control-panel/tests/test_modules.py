import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import panel_modules as m
import home_server
import nas


class Modules(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state = patch.object(m, "STATE", Path(tmp.name) / "modules.json")
        state.start()
        self.addCleanup(state.stop)

    def test_setup_preserves_owner_preferences(self):
        m.provision("10.1.2.3", "02:00:00:00:00:03", 23)
        m.provision("10.1.2.5")
        self.assertEqual(m.read()["network"]["ip"], "10.1.2.3")
        self.assertEqual(m.STATE.stat().st_mode & 0o777, 0o600)
        with patch.object(nas.socket, "socket") as sock:
            nas.wake()
            self.assertEqual(sock.return_value.__enter__.return_value.sendto.call_args.args[1], ("10.1.3.255", 9))

    def test_bad_input(self):
        for key, value in [("ip","127.0.0.1"),("ip","8.8.8.8"),("mac","ff:ff:ff:ff:ff:ff"),
                           ("prefix",31),("ssh_port",True),("router","x"),("tail_ip","1.2.3.4")]:
            cfg = m.read()
            cfg["network"][key] = value
            with self.assertRaises(ValueError):
                m.save(cfg)

    def test_hidden_off_and_broken(self):
        cfg = m.read()
        for mode in ("hidden","off","on"):
            cfg["modes"]["nas"] = mode
            m.save(cfg)
            self.assertEqual(m.enabled("nas"), mode != "off")
        m.STATE.write_text("{")
        self.assertFalse(m.enabled("nas"))
        with self.assertRaises(ValueError):
            m.save(cfg)

    def test_disabled_collectors(self):
        with patch.object(home_server,"collect_tailscale") as ts, patch.object(home_server,"collect_cr8806") as router:
            home_server.collect_home_server(lambda: {}, None, lambda _:False)
            ts.assert_not_called()
            router.assert_not_called()

    def test_job_mapping(self):
        self.assertEqual(m.job_module({"action":"service","args":{"unit":"asf.service"}}),"asf")
        self.assertEqual(m.job_module({"action":"rclone-save"}),"backup")
        self.assertIsNone(m.job_module({"action":"system-reboot"}))
