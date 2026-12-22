import json, collections, os
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
B = ROOT / 'reports/baseline'
R = Path(os.environ.get('FEMU_OUT', ROOT)) / 'reports'
def erc(f):
    d = json.load(open(f)); return [x for s in d['sheets'] for x in s['violations']]
def show(name, a, b, key):
    ca, cb = collections.Counter(map(key, a)), collections.Counter(map(key, b))
    print(f'{name}: baseline {len(a)}  now {len(b)}')
    for k in sorted(set(ca) | set(cb)):
        if ca[k] != cb[k]: print(f'   {k}: {ca[k]} -> {cb[k]}')
show('ERC', erc(B / 'erc.json'), erc(R / 'erc.json'), lambda x: (x['severity'], x['type']))
da, db = json.load(open(B / 'drc.json')), json.load(open(R / 'drc.json'))
show('DRC', da['violations'], db['violations'], lambda x: (x['severity'], x['type']))
print('unconnected: %d -> %d' % (len(da['unconnected_items']), len(db['unconnected_items'])))
show('parity', da['schematic_parity'], db['schematic_parity'], lambda x: x['type'])
