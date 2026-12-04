"""Read-only ASF telemetry, using the monitor IPC allowlist."""
# Keep the IPC field allowlist in sync with monitor/asf.py.
import os
from pathlib import Path
import json
import math
import re
import urllib.request

from home_server import format_dotnet_timespan


class LocalOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(path, password):
    headers = {'Authentication': password} if password else {}
    request = urllib.request.Request('http://127.0.0.1:1242/Api/' + path, headers=headers)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), LocalOnly())
    try:
        with opener.open(request, timeout=1.5) as response:
            raw = response.read(8_000_001)
            if len(raw) > 8_000_000:
                return None
            data = json.loads(raw)
        if data.get('Success') is True and isinstance(data.get('Result'), dict):
            return data['Result']
    except (OSError, ValueError, AttributeError):
        pass


def text_field(value, pattern):
    if isinstance(value, str) and re.fullmatch(pattern, value):
        return value


def label(value):
    if not isinstance(value, str) or len(value) > 512:
        return None
    if re.search(r'[\x00-\x1f]|(?:\d{1,3}\.){3}\d{1,3}|\d{17}|(?:[a-f\d]{0,4}:){2,}|STEAM_\d:|\[U:\d:', value, re.I):
        return None
    return value


def boolean(value):
    return value if type(value) is bool else None


def games(records):
    if not isinstance(records, list):
        return None
    result = []
    for game in records:
        if not isinstance(game, dict) or type(game.get('AppID')) is not int:
            return None
        cards, hours = game.get('CardsRemaining'), game.get('HoursPlayed')
        result.append(dict(AppID=game['AppID'], GameName=label(game.get('GameName')),
                           CardsRemaining=cards if type(cards) is int and cards >= 0 else None,
                           HoursPlayed=hours if type(hours) in (float, int) and math.isfinite(hours)
                           and hours >= 0 else None))
    return result


def bot(record):
    farmer = record.get('CardsFarmer') if isinstance(record.get('CardsFarmer'), dict) else {}
    current = games(farmer.get('CurrentGamesFarming'))
    queue = games(farmer.get('GamesToFarm'))
    cards = {}
    for game in (queue or []) + (current or []):
        cards[game['AppID']] = game['CardsRemaining']
    remaining = sum(cards.values()) if current is not None and queue is not None and all(
        type(n) is int for n in cards.values()) else None
    raw_eta = text_field(farmer.get('TimeRemaining'), r'[\d.:]+')
    return dict(BotName=label(record.get('BotName')), IsConnectedAndLoggedOn=boolean(record.get('IsConnectedAndLoggedOn')),
                NowFarming=boolean(farmer.get('NowFarming')), Paused=boolean(farmer.get('Paused')),
                TimeRemaining=raw_eta, TimeRemainingFormatted=format_dotnet_timespan(raw_eta),
                CurrentGamesFarming=current, GamesToFarm=queue, remaining=remaining)


def collect(password):
    info = fetch('ASF', password) or {}
    records = fetch('Bot/ASF', password)
    return dict(Version=text_field(info.get('Version'), r'\d+(\.\d+){2,3}'),
                ProcessStartTime=text_field(info.get('ProcessStartTime'), r'\d{4}-\d\d-\d\dT[\d:.+Z-]+'),
                bots=None if records is None else [bot(dict(r, BotName=r.get('BotName', name)))
                                                  for name, r in records.items() if isinstance(r, dict)])


def panel_summary():
    """Read only the dedicated IPC credential, never the monitor upload secret."""
    directory = os.environ.get("CREDENTIALS_DIRECTORY")
    try:
        password = (Path(directory) / "asf-ipc").read_text() if directory else None
    except OSError:
        password = None
    return collect(password)
