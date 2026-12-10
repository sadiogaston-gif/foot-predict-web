import sys
sys.path.insert(0, 'backend')
from worldcup26 import fetch_all_leagues_fixtures, LEAGUE_SLUG_TO_CODE

print("=== Test fetch_all_leagues_fixtures ===")
results = fetch_all_leagues_fixtures(limit_per_league=10)
print(f"Total ligues avec fixtures: {len(results)}")
total_fixtures = 0
for code, fixtures in results.items():
    if fixtures:
        total_fixtures += len(fixtures)
        print(f"  {code}: {len(fixtures)} fixtures")
        # Show first fixture
        f = fixtures[0]
        print(f"    Example: {f.get('homeTeam')} vs {f.get('awayTeam')} - {f.get('utcTime')}")

print(f"\nTotal fixtures: {total_fixtures}")