import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nas


class NasTest(unittest.TestCase):
    def test_wake_packet(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mac"
            path.write_text("02:11:22:33:44:55\n")
            with patch.object(nas, "MAC_FILE", path), patch.object(nas.socket, "socket") as factory:
                nas.wake()
                sock = factory.return_value.__enter__.return_value
                sock.sendto.assert_called_once_with(b"\xff"*6 + bytes.fromhex("021122334455")*16,
                                                    ("192.168.31.255", 9))
            path.write_text("ff:ff:ff:ff:ff:ff")
            with patch.object(nas, "MAC_FILE", path):
                with self.assertRaises(ValueError):
                    nas.wake()

    def test_shutdown_restricted(self):
        with tempfile.TemporaryDirectory() as directory:
            key = Path(directory) / "key"
            hosts = Path(directory) / "hosts"
            key.touch()
            hosts.touch()
            with patch.object(nas, "KEY", key), patch.object(nas, "KNOWN_HOSTS", hosts), \
                 patch.object(nas.subprocess, "run") as run:
                run.return_value.returncode = 0
                nas.shutdown()
                command = run.call_args.args[0]
                self.assertIn("StrictHostKeyChecking=yes", command)
                self.assertEqual(command[-2:], ["nas-control@192.168.31.159", "poweroff"])
                self.assertEqual(run.call_args.kwargs["timeout"], 5)
                run.return_value.returncode = 255
                with self.assertRaises(ValueError):
                    nas.shutdown()

    def test_unreachable_is_not_confirmed_poweroff(self):
        with patch.object(nas.socket,"create_connection",side_effect=OSError):
            self.assertFalse(nas.status()["reachable"])


class NasApiTest(unittest.TestCase):
    def setUp(self):
        gate = patch.object(nas.panel_modules, "enabled", return_value=True)
        gate.start()
        self.addCleanup(gate.stop)

    def handler(self, payload):
        import server
        handler = object.__new__(server.Handler)
        handler.path = "/api/nas"
        handler.valid_host = MagicMock(return_value=True)
        handler.request_origin = MagicMock(return_value="https://panel")
        handler.headers = MagicMock()
        handler.headers.get_all.side_effect = lambda key: {
            "Origin": ["https://panel"], "X-CSRF-Token": ["csrf"]}.get(key)
        handler.session = MagicMock(return_value=("token", "csrf"))
        handler.server = MagicMock()
        handler.server.panel.sessions = {"token": (0, "csrf", "https://panel", "operator")}
        handler.body = MagicMock(return_value=payload)
        handler.reject = MagicMock()
        handler.reply = MagicMock()
        return handler

    def test_requires_session_csrf_authorization_and_strict_payload(self):
        import server
        for payload, change, auth, expected in [
            ({"action":"wake","confirmed":True}, "session", True, 401),
            ({"action":"wake","confirmed":True}, "csrf", True, 403),
            ({"action":"wake","confirmed":True}, "", False, 403),
            ({"action":"wake","confirmed":1}, "", True, 400),
            ({"action":"shutdown","confirmed":True,"host":"other"}, "", True, 400),
        ]:
            handler = self.handler(payload)
            if change == "session":
                handler.session.return_value = (None, None)
            if change == "csrf":
                handler.headers.get_all.side_effect = lambda key: ["https://panel"] if key == "Origin" else ["bad"]
            with patch.object(server,"account_request",return_value=auth), patch.object(nas,"wake") as wake, patch.object(nas,"shutdown") as shutdown:
                handler.do_POST()
                handler.reject.assert_called_once_with(expected)
                wake.assert_not_called()
                shutdown.assert_not_called()

    def test_authorized_action_logs_result(self):
        import server
        handler = self.handler({"action":"wake","confirmed":True})
        with patch.object(server,"account_request",return_value=True), patch.object(nas,"wake") as wake, patch.object(server.cmdlog,"record") as log:
            handler.do_POST()
            wake.assert_called_once_with()
            log.assert_called_once()
            handler.reply.assert_called_once_with(200, {"accepted": True})
