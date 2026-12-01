"""Saved results (seft.computed): exact round trip of the stored values, stamps that notice changed inputs, and the
Session's in-memory layer over the saved files."""
import json, os, shutil, tempfile, time, unittest
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]

class Encoding(unittest.TestCase):
    def test_round_trip(self):
        from seft import computed as CP
        from seft.expr import Namespace
        v = {'a': np.array([1.5, np.nan, 3.0]), 'i': np.array([[1, 2], [3, 4]], dtype=np.int64), 't': (1, 'x'),
             's': {2, 1}, 'k': {2017: 0.5, 2018: None}, 'n': Namespace(tree=1.0), 'f': float('nan'),
             'g': np.float64(2.5), 'tag': {'__t': 'kept'}}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'x.json.gz'; CP.dump(v, p); w = CP.load(p)
        self.assertTrue(np.array_equal(w['a'], v['a'], equal_nan=True) and w['a'].dtype == v['a'].dtype)
        self.assertTrue(np.array_equal(w['i'], v['i']) and w['i'].dtype == v['i'].dtype)
        self.assertEqual(w['t'], (1, 'x')); self.assertEqual(w['s'], {1, 2}); self.assertEqual(w['k'], {2017: 0.5, 2018: None})
        self.assertIsInstance(w['n'], Namespace); self.assertEqual(w['n'].tree, 1.0)
        self.assertTrue(w['f'] != w['f']); self.assertEqual(w['g'], 2.5); self.assertEqual(w['tag'], {'__t': 'kept'})

class Stamps(unittest.TestCase):
    def setUp(self):
        from seft.util import set_data_root
        self.tmp = Path(tempfile.mkdtemp())
        t = self.tmp / 'raw' / 'jharkhand' / 'godda' / 'basantrai'; t.mkdir(parents=True)
        (t / 'lulc_vector.json').write_text('{"tehsil": "Basantrai", "rows": []}')
        self.raw = t
        self.tok = set_data_root(self.tmp)

    def tearDown(self):
        from seft.util import set_data_root
        set_data_root(None); shutil.rmtree(self.tmp)

    def test_stale_reasons(self):
        from seft import computed as CP
        T = ['Basantrai']
        CP.write('Jharkhand', 'Godda', 'mws', T, {'x': 1}, by='test')
        self.assertEqual(CP.read('Jharkhand', 'Godda', 'mws', T), ({'x': 1}, None))
        later = time.time() + 5
        os.utime(self.raw / 'lulc_vector.json', (later, later))          # re-fetched
        v, why = CP.read('Jharkhand', 'Godda', 'mws', T)
        self.assertIsNone(v); self.assertIn('re-fetched', why)
        CP.write('Jharkhand', 'Godda', 'mws', T, {'x': 2})
        v, why = CP.read('Jharkhand', 'Godda', 'mws', T + ['Mahagama'])  # another tehsil in the cache now
        self.assertIsNone(v); self.assertIn('tehsils', why)
        st = CP.stamp('Jharkhand', 'Godda', T, 'mws')
        self.assertIn('knowledge pack', CP.why_stale(dict(st, knowledge='other'), st))
        self.assertIn('code', CP.why_stale(dict(st, code='other'), st))
        self.assertEqual(CP.cached_tehsils('Jharkhand', 'Godda', 'mws', ['Basantrai']), ['Basantrai'])
        self.assertEqual(CP.cached_tehsils('Jharkhand', 'Godda', 'waterbody', ['Basantrai']), [])

class SessionLayer(unittest.TestCase):
    """The example tehsils of Godda: computed once, saved, read back by a new Session."""
    def test_saved_and_reused(self):
        from core_seft import Session
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            for t in ('basantrai',):
                shutil.copytree(REPO / 'data' / 'raw' / 'jharkhand' / 'godda' / t, d / 'raw' / 'jharkhand' / 'godda' / t)
            (d / 'geo').mkdir(); shutil.copy(REPO / 'data' / 'geo' / 'geometry_examples.json', d / 'geo')
            s = Session(data_dir=d, knowledge_dir=REPO / 'knowledge', log=None)
            r1 = s.analyse('mws', state='Jharkhand', district='Godda', uid='12_313813', fetch=False)
            self.assertTrue((d / 'computed' / 'jharkhand' / 'godda' / 'mws.json.gz').exists())
            st = s.status('Jharkhand', 'Godda')
            self.assertEqual(st['mws']['state'], 'up to date'); self.assertTrue(st['mws']['in_memory'])
            s2 = Session(data_dir=d, knowledge_dir=REPO / 'knowledge', log=None)
            t = time.time()
            r2 = s2.analyse('mws', state='Jharkhand', district='Godda', uid='12_313813', fetch=False)
            self.assertLess(time.time() - t, 5)
            self.assertEqual(r1.observed_stresses if hasattr(r1, 'observed_stresses') else r1.intro_note,
                             r2.observed_stresses if hasattr(r2, 'observed_stresses') else r2.intro_note)
            self.assertEqual(r1.intro_note, r2.intro_note)
            s2.clear_memory()
            from core_seft import UnknownEntity
            with self.assertRaises(UnknownEntity) as cm:          # an id of the numbering before November 2026
                s2.analyse('waterbody', state='Jharkhand', district='Godda', tehsil='Basantrai', uid='9611481', fetch=False)
            self.assertIn('waterbodies(', str(cm.exception))
            L = s2.waterbodies('Jharkhand', 'Godda', 'Basantrai', fetch=False)
            self.assertTrue(L and L[0]['area_ha'] >= L[-1]['area_ha'])
            w = s2.analyse('waterbody', state='Jharkhand', district='Godda', tehsil='Basantrai', uid=L[0]['uid'], fetch=False)
            self.assertEqual(str(w.uid), L[0]['uid'])
            s2.clear_memory()
            self.assertFalse(s2.status('Jharkhand', 'Godda')['mws']['in_memory'])

if __name__ == '__main__':
    unittest.main()
