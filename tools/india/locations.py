"""Write config/india/<state>.json: every tehsil CoRE Stack serves, grouped by district (needs CORE_STACK_API_KEY).

    python tools/india/locations.py                      # all states
    python tools/india/locations.py --states "Goa,Kerala"

Uses /api/v2/get_dataset_coverage (the list of states) and /api/v2/list_tehsils (the tehsils of a state, with their
micro-watershed counts and dataset flags). Tehsils without micro-watersheds are left out. Each district entry has
the role 'coverage': the pan-India atlas is scored with the published pools (knowledge/pools.json) and changes
no pool or ground-truth sample. Commit the files so that act4d and other machines fetch the same list.
"""
import argparse, datetime
from common import CONFIG, dump_json, slug, split_list

COVERAGE_DATASET = 'surfacewaterbodies_annual'


def _api(path, params):
    from seft.fetch import _get, _key, API_BASE
    r = _get(f'{API_BASE}/api/v2/{path}/', params, headers={'X-API-Key': _key()})
    body = r.json() if hasattr(r, 'json') else r
    if isinstance(body, dict) and body.get('status') not in (None, 'success'):
        raise SystemExit(f"{path}: {body.get('error_message') or body}")
    return body


def states():
    d = _api('get_dataset_coverage', {'dataset': COVERAGE_DATASET})['data']
    return [s['state'] for s in d['states'] if s.get('available_tehsils')]


def tehsils(state):
    rows, params = [], {'state': state}
    while True:
        body = _api('list_tehsils', params)
        data = body.get('data') or {}
        rows += data.get('tehsils') or []
        nxt = body.get('next_cursor') or data.get('next_cursor')
        if not nxt:
            return rows
        params = {'state': state, 'cursor': nxt}


def build_state(state, log=print):
    by = {}
    for r in tehsils(state):
        if not r.get('mws_count'):
            continue
        by.setdefault(r['district'], []).append(r)
    districts = []
    for d in sorted(by):
        ts = sorted(by[d], key=lambda r: r['tehsil'])
        ds = [r.get('datasets') or {} for r in ts]
        districts.append({'state': state, 'district': d, 'tehsils': [r['tehsil'] for r in ts], 'roles': ['coverage'],
                          'mws_count': sum(r['mws_count'] for r in ts),
                          'waterbody_tehsils': [r['tehsil'] for r, f in zip(ts, ds) if f.get(COVERAGE_DATASET, True)]})
    doc = {'state': state, 'listed': str(datetime.date.today()), 'source': 'CoRE Stack /api/v2/list_tehsils',
           'districts': districts}
    dump_json(doc, CONFIG / f'{slug(state)}.json', compact=False)
    log(f"{state}: {len(districts)} districts, {sum(len(d['tehsils']) for d in districts)} tehsils, "
        f"{sum(d['mws_count'] for d in districts)} MWS")
    return doc


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--states', help='comma-separated state names (default: every state with data)')
    a = ap.parse_args(argv)
    names = split_list(a.states) or states()
    summary = []
    for s in names:
        try:
            doc = build_state(s)
        except SystemExit as e:
            print(f'{s}: FAILED {e}'); continue
        summary.append({'state': s, 'file': f'{slug(s)}.json', 'districts': len(doc['districts']),
                        'tehsils': sum(len(d['tehsils']) for d in doc['districts']),
                        'mws_count': sum(d['mws_count'] for d in doc['districts'])})
    old = {x['state']: x for x in ((__import__('common').load_json(CONFIG / 'index.json') or {}).get('states') or [])}
    old.update({x['state']: x for x in summary})
    rows = sorted(old.values(), key=lambda x: x['state'])
    dump_json({'listed': str(datetime.date.today()), 'states': rows,
               'totals': {k: sum(r[k] for r in rows) for k in ('districts', 'tehsils', 'mws_count')}},
              CONFIG / 'index.json', compact=False)
    print('totals:', {k: sum(r[k] for r in rows) for k in ('districts', 'tehsils', 'mws_count')})


if __name__ == '__main__':
    main()
