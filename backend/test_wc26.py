import sys
sys.path.insert(0, 'backend')
from worldcup26 import fetch_fixtures, fetch_standings, LEAGUE_SLUG_TO_CODE

print('=== Test fixtures La Liga (scheduled) ===')
fixtures = fetch_fixtures('esp.1', status='scheduled', limit=5)
print('Total:', len(fixtures))
for f in fixtures:
    home = f.get('homeTeam')
    away = f.get('awayTeam')
    utc = f.get('utcTime')
    status = f.get('status')
    print(f'  {home} vs {away} - {utc} - Status: {status}')

print()
print('=== Test standings Premier League ===')
standings = fetch_standings('eng.1')
print('Total:', len(standings))
for s in standings[:5]:
    team = s.get('team', {}).get('name') if isinstance(s.get('team'), dict) else s.get('team')
    pts = None
    for stat in s.get('stats', []):
        if stat.get('name') == 'points':
            pts = stat.get('displayValue')
            break
    rank = None
    for stat in s.get('stats', []):
        if stat.get('name') == 'rank':
            rank = stat.get('displayValue')
            break
    print(f'  {rank}. {team} - Pts: {pts}')