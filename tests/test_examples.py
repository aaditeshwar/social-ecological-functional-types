"""The example tehsils kept in git: config/examples.json, the .gitignore whitelist, the example geometry and the
--examples restriction of the locations files stay consistent."""
import json, re, unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

class Examples(unittest.TestCase):
    def setUp(self):
        from seft.util import examples
        self.ex = examples()

    def test_whitelist_matches(self):
        from seft.util import slug
        want = {f'data/raw/{slug(s)}/{slug(d)}/{slug(t)}/' for (s, d), ts in self.ex.items() for t in ts}
        lines = (REPO / '.gitignore').read_text().splitlines()
        have = {l[1:] for l in lines if l.startswith('!data/raw/') and l.count('/') == 5}
        self.assertEqual(want, have)

    def test_store_whitelist_matches(self):
        from seft.util import slug
        tables = [('mws', 'static'), ('mws', 'annual'), ('mws', 'sub-annual'),
                  ('waterbody', 'static'), ('waterbody', 'annual'),
                  ('village', 'static'), ('tehsil', 'static'), ('links', 'mws_village')]
        want = set()
        for (s, d), ts in self.ex.items():
            for t in ts:
                for ent, table in tables:
                    want.add(f'data/store/{ent}/{table}/state={slug(s)}/district={slug(d)}/{slug(t)}.parquet')
        lines = (REPO / '.gitignore').read_text().splitlines()
        have = {l[1:] for l in lines if l.startswith('!data/store/') and l.endswith('.parquet')}
        self.assertEqual(want, have)

    def test_geometry_covers_examples(self):
        from seft.util import gs_slug
        geo = json.loads((REPO / 'data' / 'geo' / 'geometry_examples.json').read_text())
        want = {f'{gs_slug(d)}/{gs_slug(t)}' for (s, d), ts in self.ex.items() for t in ts}
        self.assertEqual(want, set(geo))

    def test_examples_in_every_locations_file(self):
        from seft.util import load_json
        for f in ('locations.json', 'waterbody/locations.json'):
            cfg = load_json(REPO / 'config' / f)
            listed = {(d['state'], d['district'], t) for d in cfg['districts'] for t in d['tehsils']}
            for (s, d), ts in self.ex.items():
                for t in ts: self.assertIn((s, d, t), listed, f)

    def test_restrict(self):
        from seft.util import load_locations, set_examples, with_role
        tok = set_examples(True)
        try:
            cfg = load_locations(REPO / 'config' / 'locations.json')
        finally:
            set_examples(False)
        got = {(d['state'], d['district']): d['tehsils'] for d in cfg['districts']}
        self.assertEqual({k: sorted(v) for k, v in got.items()}, {k: sorted(v) for k, v in self.ex.items()})
        self.assertTrue(all('pools' in d['roles'] for d in cfg['districts']))   # examples overlap the pools sample
        full = load_locations(REPO / 'config' / 'locations.json')
        self.assertGreater(len(full['districts']), len(cfg['districts']))

    def test_pools_provenance(self):
        from seft.util import load_json
        prov = load_json(REPO / 'knowledge' / 'pools.json')['provenance']
        for part in ('mws', 'waterbody'):
            p = prov[part]
            self.assertEqual(sorted(p['tehsils']), sorted(p['districts']))
            self.assertTrue(all(re.match(r'\d{4}-\d{2}-\d{2}$', x) for v in p['fetched'].values() for x in v))
            for (s, d), ts in self.ex.items():          # the examples are part of both pools samples
                self.assertTrue(set(ts) <= set(p['tehsils'][d]))

    def test_no_contact_details_stored(self):
        from seft.fetch import _strip_secrets
        row = {'organization_name': 'x', 'email': 'a@b.c', 'contact_person': 'P', 'nested': [{'kml_url': 'u', 'k': 1}]}
        self.assertEqual(_strip_secrets(row), {'organization_name': 'x', 'nested': [{'k': 1}]})

if __name__ == '__main__':
    unittest.main()
