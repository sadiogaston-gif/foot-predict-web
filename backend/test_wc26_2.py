import sys
sys.path.insert(0, 'backend')
from worldcup26 import _request
import json

# Check standings format
data = _request('/eng.1/standings', {}, allow_stale=False)
print('Standings response keys:', list(data.keys()))
if 'children' in data:
    print('children:', len(data['children']))
    for child in data['children']:
        print('  child keys:', list(child.keys()))
        if 'standings' in child:
            print('  standings keys:', list(child['standings'].keys()))
            if 'entries' in child['standings']:
                print('  entries:', len(child['standings']['entries']))
                if child['standings']['entries']:
                    e = child['standings']['entries'][0]
                    print('  entry keys:', list(e.keys()))
                    print(json.dumps(e, indent=2)[:1500])
                    break