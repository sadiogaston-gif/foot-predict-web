import sys
sys.path.insert(0, 'backend')
from worldcup26 import fetch_fixtures, normalize_fixture_for_pipeline

print('=== Test conversion fuseau La Liga (SP1) ===')
fixtures = fetch_fixtures('esp.1', status='scheduled', limit=5)
for f in fixtures:
    normalized = normalize_fixture_for_pipeline(f, 'SP1')
    if normalized:
        print(f"UTC: {f.get('utcTime')} -> Local: {normalized.get('Date')} {normalized.get('Time')} | CommenceTimeUTC: {normalized.get('CommenceTimeUTC')}")

print()
print('=== Test conversion fuseau Premier League (E0) ===')
fixtures = fetch_fixtures('eng.1', status='scheduled', limit=3)
for f in fixtures:
    normalized = normalize_fixture_for_pipeline(f, 'E0')
    if normalized:
        print(f"UTC: {f.get('utcTime')} -> Local: {normalized.get('Date')} {normalized.get('Time')} | CommenceTimeUTC: {normalized.get('CommenceTimeUTC')}")

print()
print('=== Test MLS (USA) ===')
fixtures = fetch_fixtures('usa.1', status='scheduled', limit=2)
for f in fixtures:
    normalized = normalize_fixture_for_pipeline(f, 'MLS')
    if normalized:
        print(f"UTC: {f.get('utcTime')} -> Local: {normalized.get('Date')} {normalized.get('Time')} | CommenceTimeUTC: {normalized.get('CommenceTimeUTC')}")