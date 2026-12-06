import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class VillageRule(unittest.TestCase):
    def test_threshold_and_largest(self):
        from seft.villages import village_mws
        rows = village_mws({'a': 5.0, 'b': 60.0, 'c': 20.0, 'd': 15.0}, 0.10)
        self.assertEqual([r[0] for r in rows], ['b', 'c', 'd'])          # a holds 5%: dropped
        self.assertTrue(rows[0][3])                                       # largest flagged
        rows = village_mws({'a': 8.0, 'b': 7.0, 'c': 85.0}, 0.10)
        self.assertEqual([r[0] for r in rows], ['c'])
        rows = village_mws({'a': 9.0, 'b': 9.0, 'c': 9.0, 'd': 9.0, 'e': 9.0, 'f': 9.0, 'g': 9.0, 'h': 9.0,
                            'i': 9.0, 'j': 9.0, 'k': 9.0}, 0.10)
        self.assertEqual(len(rows), 1)                                    # none reaches 10%: the largest only


@unittest.skipUnless(
    (ROOT / 'data' / 'store' / 'village' / 'static' / 'state=jharkhand' / 'district=godda' / 'basantrai.parquet').exists()
    or (ROOT / 'data' / 'raw' / 'jharkhand' / 'godda' / 'basantrai' / 'village_geometries.json.gz').exists(),
    'Godda village outlines not cached')
class VillageAnalyse(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from core_seft import Session
        cls.s = Session(data_dir=ROOT / 'data', knowledge_dir=ROOT / 'knowledge', log=lambda *a, **k: None)

    def test_analyse(self):
        r = self.s.analyse('village', state='Jharkhand', district='Godda', uid=357120, fetch=False)
        self.assertEqual(r.kind, 'village')
        self.assertTrue(r.intro_note.startswith('Kapeta'))
        self.assertGreaterEqual(len(r.mws), 1)
        self.assertTrue(all(m['share'] >= 0.10 for m in r.mws[1:]))
        self.assertTrue(r.mws[0]['largest'])
        self.assertTrue(all(m.get('intro_note') for m in r.mws))
        self.assertIn('#v-godda-357120', r.identity['atlas'])
        self.assertTrue(r.outline)

    def test_development(self):
        r = self.s.analyse('village', state='Jharkhand', district='Godda', uid=357120, fetch=False)
        dev = r.villages[0]['development']
        self.assertEqual(dev['n_themes'], 21)
        self.assertTrue(all(t['rating'] in ('low', 'medium', 'high') for g in dev['groups'] for t in g['themes']))
        self.assertEqual(len(dev['gaps']), sum(t['rating'] == 'low' for g in dev['groups'] for t in g['themes']))
        self.assertIn('Mission Antyodaya rates', r.intro_note)
        self.assertTrue(any(a['far'] for a in dev['access']) == bool(dev['far']))

    def test_report_bundle(self):
        b = self.s.report('village', state='Jharkhand', district='Godda', uid=357120, fetch=False)
        self.assertIn('index.html', b.pages)
        mws = [k for k in b.pages if k.startswith('mws_')]
        self.assertEqual(len(mws), len(b.pages) - 1)
        cover = b.pages['index.html']
        self.assertEqual({l['href'] for l in cover['links'][1:]}, set(mws))
        m = cover['chapters'][0]['maps'][0]
        self.assertEqual(len(m['features']), len(mws))
        page = b.pages[mws[0]]
        self.assertEqual(page['links'][0]['href'], 'index.html')
        rows = [v for ch in page['chapters'] for v in ((ch.get('villages_table') or {}).get('rows') or [])]
        if any(str(v.get('id')) == '357120' for v in rows):
            self.assertTrue(any(v.get('href') == 'index.html' for v in rows))


if __name__ == '__main__':
    unittest.main()
