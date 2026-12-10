import sys
sys.path.insert(0, 'backend')
from worldcup26 import fetch_leagues, fetch_fixtures, LEAGUE_SLUG_TO_CODE

print("=== Test ligues ===")
leagues = fetch_leagues()
print("Total ligues:", len(leagues))
for l in leagues[:10]:
    slug = l.get('slug')
    code = LEAGUE_SLUG_TO_CODE.get(slug, '??')
    name = l.get('name')
    country = l.get('country')
    matches = l.get('coverage', {}).get('matches')
    print(f"  {slug} -> {code} : {name} ({country}) - matches: {matches}")

print()
print("=== Test fixtures La Liga ===")
fixtures = fetch_fixtures('esp.1', status='scheduled', limit=5)
for f in fixtures:
    home = f.get('homeTeam', {}).get('name') if isinstance(f.get('homeTeam'), dict) else f.get('homeTeam')
    away = f.get('awayTeam', {}).get('name') if isinstance(f.get('awayTeam'), dict) else f.get('awayTeam')
    print(f"  {home} vs {away} - {f.get('utcTime')}")

print()
print("=== Test standings Premier League ===")
from worldcup26 import fetch_standings
standings = fetch_standings('eng.1')
for s in standings[:5]:
    print(f"  {s.get('position')} - {s.get('team', {}).get('name')} - Pts: {s.get('points')}")