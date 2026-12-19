"""Export only aggregate token counters; never export conversation content."""
import json, datetime, os
from pathlib import Path
root = Path(__file__).resolve().parents[1]
source = Path(os.environ.get('CODEX_HOME', str(Path.home()/'.codex')))
totals = dict(input_tokens=0, cached_input_tokens=0, output_tokens=0, total_tokens=0)
sessions = 0
daily = {}
tz = datetime.timezone(datetime.timedelta(hours=3))  # Europe/Istanbul, matches portfolio
for f in (source/'sessions').rglob('*.jsonl'):
    latest = None
    previous = 0
    for line in f.open(encoding='utf-8'):
        try: event = json.loads(line)
        except (ValueError, UnicodeError): continue
        payload = event.get('payload', {})
        if event.get('type') == 'event_msg' and payload.get('type') == 'token_count':
            usage = (payload.get('info') or {}).get('total_token_usage')
            if usage:
                current = usage.get('total_tokens', 0)
                increment = max(0, current - previous)
                previous = current
                timestamp = event.get('timestamp', '')
                date = datetime.datetime.fromisoformat(timestamp.replace('Z', '+00:00')).astimezone(tz).date().isoformat() if timestamp else ''
                if date:
                    daily[date] = daily.get(date, 0) + increment
            if usage and (latest is None or usage.get('total_tokens',0) >= latest.get('total_tokens',0)):
                latest = usage
    if latest:
        sessions += 1
        for key in totals: totals[key] += latest.get(key,0)
data = dict(**totals, sessions=sessions, updated_at=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'), scope='Local Codex history on this computer')
# Retain the portfolio's saved daily history even after old session files disappear.
for path in [root/'data/codex-history.json', root/'data/codex-usage.json']:
    if path.exists():
        saved = json.loads(path.read_text(encoding='utf-8'))
        for day in saved.get('days', []):
            date = day['date']
            daily[date] = max(daily.get(date, 0), day.get('tokens', day.get('count', 0)))
data['timeZone'] = 'Europe/Istanbul'
data['scope'] = 'Saved portfolio history and local Codex sessions'
data['total_tokens'] = sum(daily.values())
today = datetime.datetime.now(tz).date()
start = datetime.date(today.year, 1, 1)
end = datetime.date(today.year + 1, 1, 1)
data['year'] = today.year
data['days'] = [{'date': (start+datetime.timedelta(days=i)).isoformat(), 'count': daily.get((start+datetime.timedelta(days=i)).isoformat(), 0), 'future': start+datetime.timedelta(days=i) > today} for i in range((end-start).days)]
(root/'data/codex-usage.json').write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
print('Exported aggregate counters from',sessions,'sessions')
