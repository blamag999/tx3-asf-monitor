import json
import unittest
from unittest.mock import patch

import asf
import metrics


class CollectorTests(unittest.TestCase):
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
