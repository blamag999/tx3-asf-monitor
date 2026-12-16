from contextlib import nullcontext
import json
import sys
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import asf
import collector
import metrics


class CollectorTests(unittest.TestCase):
    def test_local_collection_does_not_upload(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "monitor.json"
            state = Path(directory) / "state.json"
            config.write_text(json.dumps(dict(device="test-host", interface="enp1s0", url="", secret="")))
            with patch.object(collector, "CONFIG", config), patch.object(collector, "STATE", state), \
                    patch.object(metrics, "collect", return_value=({"cpu": 75}, {"cpu": 100})), \
                    patch.object(asf, "collect", return_value={}), \
                    patch("socket.create_connection", side_effect=OSError), \
                    patch("urllib.request.urlopen") as upload:
                collector.main()
                upload.assert_not_called()
            self.assertEqual(json.loads(state.read_text())["latest"]["metrics"]["cpu"], 75)

    def test_dns_targets_and_probe(self):
        self.assertEqual(collector.dns_targets({"interface": "eth0", "dns_host": "192.168.31.11"}), ["192.168.31.11"])
        ip_payload = json.dumps([{"addr_info": [
            {"scope": "link", "local": "169.254.1.2"},
            {"scope": "global", "local": "192.168.31.11"},
        ]}])
        with patch("subprocess.check_output", return_value=ip_payload):
            self.assertEqual(collector.dns_targets({"interface": "eth0"}), ["192.168.31.11", "127.0.0.1"])

        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "monitor.json"
            state = Path(directory) / "state.json"
            config.write_text(json.dumps(dict(device="tx3", interface="eth0", url="", secret="")))
            seen = []

            def connect(addr, timeout=1):
                seen.append(addr)
                if addr == ("192.168.31.11", 53):
                    return nullcontext()
                raise OSError

            with patch.object(collector, "CONFIG", config), patch.object(collector, "STATE", state), \
                    patch.object(metrics, "collect", return_value=({"cpu": 10}, {})), \
                    patch.object(asf, "collect", return_value={}), \
                    patch("subprocess.check_output", return_value=ip_payload), \
                    patch("socket.create_connection", side_effect=connect):
                collector.main()
            self.assertEqual(seen, [("192.168.31.11", 53)])
            self.assertEqual(json.loads(state.read_text())["latest"]["metrics"]["dnsAvailable"], 1)

            seen.clear()

            def connect_fallback(addr, timeout=1):
                seen.append(addr)
                if addr == ("127.0.0.1", 53):
                    return nullcontext()
                raise OSError

            with patch.object(collector, "CONFIG", config), patch.object(collector, "STATE", state), \
                    patch.object(metrics, "collect", return_value=({"cpu": 10}, {})), \
                    patch.object(asf, "collect", return_value={}), \
                    patch("subprocess.check_output", return_value=ip_payload), \
                    patch("socket.create_connection", side_effect=connect_fallback):
                collector.main()
            self.assertEqual(seen, [("192.168.31.11", 53), ("127.0.0.1", 53)])
            self.assertEqual(json.loads(state.read_text())["latest"]["metrics"]["dnsAvailable"], 1)

            with patch.object(collector, "CONFIG", config), patch.object(collector, "STATE", state), \
                    patch.object(metrics, "collect", return_value=({"cpu": 10}, {})), \
                    patch.object(asf, "collect", return_value={}), \
                    patch("subprocess.check_output", side_effect=OSError), \
                    patch("socket.create_connection", side_effect=OSError):
                collector.main()
            self.assertEqual(json.loads(state.read_text())["latest"]["metrics"]["dnsAvailable"], 0)

            config.write_text(json.dumps(dict(device="tx3", interface="eth0", dns_host="8.8.8.8", url="", secret="")))
            with patch.object(collector, "CONFIG", config):
                with self.assertRaises(SystemExit):
                    collector.main()

    def test_metrics(self):
        self.assertEqual(metrics.memory('MemTotal: 100 kB\nMemAvailable: 20 kB'), (102400, 81920))
        self.assertEqual(metrics.memory(''), (None, None))
        a = metrics.cpu_ticks('cpu 2 1 3 6 0 0 0 0 2 0')
        self.assertEqual(metrics.utilization(a, (20, 8)), 75)
        self.assertIsNone(metrics.utilization(a, a))

    def test_resets(self):
        for old, new, boot in [(9, 2, True), (1, 2, False), (None, 2, True), (1, None, True)]:
            self.assertIsNone(metrics.delta(old, new, boot))
        self.assertEqual(metrics.delta(2, 5, True), 3)
        self.assertEqual(metrics.delta(5, 5, True), 0)

    def test_asf(self):
        game = dict(AppID=7, GameName='Game', CardsRemaining=3, HoursPlayed=2, Wallet='private')
        farmer = dict(GamesToFarm=[game], CurrentGamesFarming=[dict(game, CardsRemaining=2)],
                      TimeRemaining='00:15:00', Paused=False, NowFarming=True)
        record = dict(CardsFarmer=farmer, IsConnectedAndLoggedOn=True, SteamID='private')
        with patch.object(asf,'fetch',side_effect=[{'Version':'6.3.11.7','GlobalConfig':'private'},
                                                    {'one':record,'two':record}]):
            sample = asf.collect('')
        self.assertEqual([b['BotName'] for b in sample['bots']], ['one', 'two'])
        self.assertEqual(sample['bots'][0]['remaining'], 2)
        self.assertNotIn('private',json.dumps(sample))
        self.assertIsNone(asf.label('bot 192.0.2.1'))
        self.assertIsNone(asf.bot({})['remaining'])
        with patch.object(asf,'fetch',return_value=None):
            self.assertIsNone(asf.collect('')['bots'])

    def test_asf_projection_fits_array_string_and_cell_bounds(self):
        game = dict(AppID=7, GameName='X' * 512, CardsRemaining=3, HoursPlayed=2)
        self.assertIsNone(asf.games([game] * (asf.MAX_GAMES_PER_ARRAY + 1)))
        self.assertIsNone(asf.bot({'CardsFarmer': {'TimeRemaining': '1' * 33}})['TimeRemaining'])
        record = {'CardsFarmer': {'GamesToFarm': [game] * 100, 'CurrentGamesFarming': []}}
        with patch.object(asf, 'fetch', side_effect=[{'Version': '1' * 33 + '.0.1'}, {'test': record}]):
            self.assertEqual(asf.collect(''), {'Version': None, 'ProcessStartTime': None, 'bots': None})

    def test_optional_failures_and_pending_repair_leave_core_values(self):
        probe = SimpleNamespace(fetch_summary=lambda **_: {'api_ok': True, 'running': True,
                                'queries': float('inf'), 'blocked_percent': 101, 'latency_ms': float('nan')})
        with patch.dict(sys.modules, {'adguard': probe}):
            values = collector.adguard_metrics()
        self.assertEqual(values['aghRunning'], 1)
        self.assertNotIn('aghQueries', values)
        self.assertNotIn('aghPercent', values)
        self.assertNotIn('aghLatency', values)
        probe.fetch_summary = lambda **_: {'api_ok': False}
        with patch.dict(sys.modules, {'adguard': probe}):
            self.assertEqual(collector.adguard_metrics(), {})
        probe.fetch_summary = lambda **_: json.loads('malformed')
        with patch.dict(sys.modules, {'adguard': probe}):
            self.assertEqual(collector.adguard_metrics(), {})
        item = {'device': 'fixture', 'id': 'fixture', 'metrics': {'cpu': 20,
                'aghQueries': 2.0, 'aghLatency': float('inf'), 'aghPercent': 105}}
        collector.repair_pending_adguard(item)
        collector.envelope(item, 'a' * 64, 1)
        self.assertEqual(item['metrics'], {'cpu': 20, 'aghQueries': 2.0})
