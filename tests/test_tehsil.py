"""Session.tehsil_entities (one call for every unit of one kind in a tehsil) and
Session.fetch_registries (registries downloaded from GitHub, here from a fake listing)."""
import json, shutil, tempfile, unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


class TehsilCalls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from core_seft import Session
        cls.tmp = Path(tempfile.mkdtemp())
        src = REPO / 'data' / 'raw' / 'jharkhand' / 'godda' / 'basantrai'
        if not (src / 'swb_layers.json.gz').exists():
            raise unittest.SkipTest('Basantrai cache not present')
        shutil.copytree(src, cls.tmp / 'raw' / 'jharkhand' / 'godda' / 'basantrai')
        (cls.tmp / 'geo').mkdir(); shutil.copy(REPO / 'data' / 'geo' / 'geometry_examples.json', cls.tmp / 'geo')
        cls.s = Session(data_dir=cls.tmp, knowledge_dir=REPO / 'knowledge', log=None)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_mws(self):
        M = self.s.tehsil_entities('mws', state='Jharkhand', district='Godda', tehsil='Basantrai', fetch=False)
        self.assertEqual(M['kind'], 'mws'); self.assertEqual(M['n'], len(M['entities'])); self.assertTrue(M['entities'])
        r = next(x for x in M['entities'] if x['uid'] == '12_313813')
        one = self.s.analyse('mws', state='Jharkhand', district='Godda', tehsil='Basantrai', uid='12_313813', fetch=False)
        self.assertEqual(r['intro_note'], one.intro_note)
        self.assertEqual([o['id'] for o in r['observed_stresses']], [o['id'] for o in one.observed_stresses])
        self.assertEqual(M['n_home'], sum(x['in_tehsil'] == 'home' for x in M['entities']))
        self.assertTrue(all(x['tehsil'] == 'Basantrai' for x in M['entities'] if x['in_tehsil'] == 'home'))
        self.assertIn('dom_label', r['note_fields']); self.assertIn('stress_text', r['note_fields'])
        self.assertTrue(all('intensity' in p and 'signals_on' in p for p in r['pathways']))
        self.assertTrue(all(o['band'] for o in r['observed_stresses'] if o['posterior'] is not None))
        json.dumps(M)

    def test_villages(self):
        V = self.s.tehsil_entities('village', state='Jharkhand', district='Godda', tehsil='Basantrai', fetch=False)
        self.assertTrue(V['entities'])
        v = V['entities'][0]
        one = self.s.analyse('village', state='Jharkhand', district='Godda', uid=int(v['uid']), fetch=False)
        self.assertEqual(v['intro_note'], one.intro_note)
        self.assertEqual([m['uid'] for m in v['mws']], [m['uid'] for m in one.mws])
        self.assertIn('name', v['note_fields'])
        json.dumps(V)

    def test_waterbodies(self):
        W = self.s.tehsil_entities('wb', state='Jharkhand', district='Godda', tehsil='Basantrai', fetch=False)
        L = W['entities']
        self.assertEqual(W['kind'], 'waterbody')
        self.assertTrue(L); self.assertTrue(all(w['tehsil'] == 'Basantrai' for w in L))
        self.assertGreaterEqual(L[0]['area_ha'], L[-1]['area_ha'])
        w = L[0]
        one = self.s.analyse('waterbody', state='Jharkhand', district='Godda', uid=w['uid'], fetch=False)
        self.assertEqual(w['intro_note'], one.intro_note)
        applied = [x for w in L for x in w['rules'] if x['status'] != 'not applicable']
        self.assertTrue(applied and all('intensity' in x and 'signals' in x for x in applied))
        self.assertTrue(any(x['on'] and x['public_note'] for x in applied))
        json.dumps(W)


class Registries(unittest.TestCase):
    def test_fetch_only_changed(self):
        from core_seft import registries as RG
        doc = json.dumps({'registry': {'id': 'x'}, 'interventions': []}).encode()
        calls = []

        def fake(url, timeout=60):
            calls.append(url)
            if 'api.github.com' in url:
                return json.dumps([{'type': 'file', 'name': 'x.json', 'sha': 'abc', 'size': len(doc), 'download_url': 'https://raw/x.json'},
                                   {'type': 'file', 'name': 'x.zoi.json.gz', 'sha': 'def', 'size': 9, 'download_url': 'https://raw/z'}]).encode()
            return doc
        old, RG._get = RG._get, fake
        try:
            with tempfile.TemporaryDirectory() as d:
                self.assertEqual(RG.fetch(d, log=lambda *a: None), {'x.json': 'downloaded'})
                self.assertEqual(RG.fetch(d, log=lambda *a: None), {'x.json': 'unchanged'})
                self.assertEqual(sorted(p.name for p in Path(d).iterdir()), ['source.meta', 'x.json'])
                self.assertEqual(RG.read_source(d)['files']['x.json']['sha'], 'abc')
        finally:
            RG._get = old
        self.assertEqual(sum('raw' in u for u in calls), 1)


if __name__ == '__main__':
    unittest.main()
