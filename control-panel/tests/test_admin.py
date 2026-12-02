import json
import os
import socket
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import admin
import helper


class AdminTest(unittest.TestCase):
    def test_protected_units_and_no_extra_arguments(self):
        for unit, operation in (("ssh.service", "stop"), ("tailscaled.service", "restart"),
                                ("tx3-backup.timer", "disable"), ("asf.service", "--force")):
            with self.subTest(unit=unit, operation=operation), self.assertRaises(ValueError):
                admin.validate({"action": "service", "confirm": True,
                                "args": {"unit": unit, "operation": operation}})
        with self.assertRaises(ValueError):
            admin.validate({"action": "backup-sync"})
        with self.assertRaises(ValueError):
            admin.validate({"action": "ntp", "confirm": True, "args": {"value": "yes"}})
        command, _ = admin.validate({"action": "service", "confirm": True,
                                     "args": {"unit": "asf.service", "operation": "restart"}})
        self.assertEqual(command, [admin.SYSTEMCTL, "restart", "asf.service"])

    def test_hostname_and_timezone_are_single_bounded_arguments(self):
        for action, value in (("hostname", "--help"), ("hostname", "tx3; reboot"),
                              ("timezone", "../../etc/passwd"), ("timezone", "/etc/passwd")):
            with self.subTest(action=action, value=value), self.assertRaises(ValueError):
                admin.validate({"action": action, "confirm": True, "args": {"value": value}})
        command, _ = admin.validate({"action": "timezone", "confirm": True,
                                     "args": {"value": "Asia/Ho_Chi_Minh"}})
        self.assertEqual(command[-1], "Asia/Ho_Chi_Minh")

    def test_apt_plan_refuses_upgrade_or_collateral_removal(self):
        plan = {"action": "package-plan", "args": {"package": "tree", "operation": "install"}}
        with patch.object(admin.subprocess, "run") as run:
            run.return_value = SimpleNamespace(stdout=b"Inst tree [2.0] (2.1 Bookworm)\n")
            self.assertFalse(admin.execute(plan)["allowed"])
            run.return_value = SimpleNamespace(stdout=b"Remv tree [2.0]\nRemv openssh-server [1.0]\n")
            with self.assertRaises(ValueError):
                admin.execute({"action": "package-remove", "confirm": True, "args": {"package": "tree"}})
            self.assertEqual(run.call_count, 2)
        with self.assertRaises(ValueError):
            admin.validate({"action": "package-install", "confirm": True, "args": {"package": "openssh-server"}})

    def test_helper_checks_peer_for_admin_and_result_is_structured(self):
        request = {"action": "backup-verify"}
        for uid, expected in ((os.getuid() + 1, b"denied\n"), (os.getuid(), b"{}\n")):
            peer, connection = socket.socketpair()
            with peer, connection, patch.object(helper, "execute", return_value={}) as execute:
                peer.sendall(json.dumps(request).encode() + b"\n")
                helper.handle(connection, uid)
                self.assertEqual(peer.recv(32), expected)
                if uid == os.getuid():
                    execute.assert_called_once_with(request)
                else:
                    execute.assert_not_called()
