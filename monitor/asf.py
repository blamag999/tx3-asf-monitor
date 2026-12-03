"""Construct an explicit telemetry allowlist from the loopback IPC."""
import json
import re
import urllib.request


MAX_RESPONSE_BYTES = 8_000_000
MAX_BOTS = 256
MAX_GAMES_PER_ARRAY = 512
MAX_ASF_CELL = 49_000
MAX_SAFE_INTEGER = (1 << 53) - 1


class LocalOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(path, password):
    headers = {'Authentication': password} if password else {}
    request = urllib.request.Request('http://127.0.0.1:1242/Api/' + path, headers=headers)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), LocalOnly())
    try:
        with opener.open(request, timeout=6) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            return None
        data = json.loads(raw)
        if data.get('Success') is True and isinstance(data.get('Result'), dict):
            return data['Result']
    except (OSError, ValueError, AttributeError, RecursionError):
        pass


def text_field(value, limit, pattern):
    if isinstance(value, str) and len(value) <= limit and re.fullmatch(pattern, value, re.ASCII):
        return value


def label(value):
    if not isinstance(value, str) or len(value) > 512:
        return None
    try:
        if len(value.encode('utf-16-le')) > 1024:
            return None
    except UnicodeEncodeError:
        return None
    if re.search(r'[\x00-\x1f]|(?:\d{1,3}\.){3}\d{1,3}|\d{17}|(?:[a-f\d]{0,4}:){2,}|STEAM_\d:|\[U:\d:', value, re.I):
        return None
    return value


def boolean(value):
    return value if type(value) is bool else None


def count(value):
    return type(value) is int and 0 <= value <= MAX_SAFE_INTEGER


def games(records):
    if not isinstance(records, list) or len(records) > MAX_GAMES_PER_ARRAY:
        return None
    result = []
    for game in records:
        if not isinstance(game, dict) or not count(game.get('AppID')):
            return None
        cards, hours = game.get('CardsRemaining'), game.get('HoursPlayed')
        result.append(dict(AppID=game['AppID'], GameName=label(game.get('GameName')),
                           CardsRemaining=cards if count(cards) else None,
                           HoursPlayed=hours if type(hours) in (float, int)
                           and 0 <= hours <= MAX_SAFE_INTEGER else None))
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
    return dict(BotName=label(record.get('BotName')), IsConnectedAndLoggedOn=boolean(record.get('IsConnectedAndLoggedOn')),
                NowFarming=boolean(farmer.get('NowFarming')), Paused=boolean(farmer.get('Paused')),
                TimeRemaining=text_field(farmer.get('TimeRemaining'), 32, r'[\d.:]+'), CurrentGamesFarming=current,
                GamesToFarm=queue, remaining=remaining if count(remaining) else None)


def collect(password):
    info = fetch('ASF', password) or {}
    records = fetch('Bot/ASF', password)
    result = dict(
        Version=text_field(info.get('Version'), 32, r'\d+(\.\d+){2,3}'),
        ProcessStartTime=text_field(info.get('ProcessStartTime'), 64, r'\d{4}-\d\d-\d\dT[\d:.+Z-]+'),
        bots=None,
    )
    if records is None or len(records) > MAX_BOTS:
        return result
    # Count ASCII bytes incrementally, matching the signed envelope serializer.
    size = len(json.dumps(result, separators=(',', ':'))) - len('null') + len('[]')
    bots = []
    for name, record in records.items():
        if not isinstance(record, dict):
            continue
        entry = bot(dict(record, BotName=record.get('BotName', name)))
        size += len(json.dumps(entry, separators=(',', ':'))) + bool(bots)
        if size > MAX_ASF_CELL:
            return result
        bots.append(entry)
    result['bots'] = bots
    return result
