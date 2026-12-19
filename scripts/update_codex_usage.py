"""Export only aggregate token counters; never export conversation content."""
import json, datetime, os
from pathlib import Path
root = Path(__file__).resolve().parents[1]
source = Path(os.environ.get('CODEX_HOME', str(Path.home()/'.codex')))
totals = dict(input_tokens=0, cached_input_tokens=0, output_tokens=0, total_tokens=0)
sessions = 0
daily = {}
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
                date = event.get('timestamp', '')[:10]
                if date:
                    daily[date] = daily.get(date, 0) + increment
            if usage and (latest is None or usage.get('total_tokens',0) >= latest.get('total_tokens',0)):
                latest = usage
    if latest:
        sessions += 1
        for key in totals: totals[key] += latest.get(key,0)
data = dict(**totals, sessions=sessions, updated_at=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'), scope='Local Codex history on this computer')
today = datetime.datetime.now(datetime.timezone.utc).date()
start = datetime.date(today.year, 1, 1)
end = datetime.date(today.year + 1, 1, 1)
data['year'] = today.year
data['days'] = [{'date': (start+datetime.timedelta(days=i)).isoformat(), 'count': daily.get((start+datetime.timedelta(days=i)).isoformat(), 0), 'future': start+datetime.timedelta(days=i) > today} for i in range((end-start).days)]
(root/'data/codex-usage.json').write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
print('Exported aggregate counters from',sessions,'sessions')
