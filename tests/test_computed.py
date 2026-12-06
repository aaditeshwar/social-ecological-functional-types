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
        later = time.time() + 10
        geom = self.raw / 'village_geometries.json.gz'
        geom.write_bytes(b'x')
        os.utime(geom, (later, later))
        self.assertEqual(CP.read('Jharkhand', 'Godda', 'mws', T), ({'x': 2}, None))
        resp = self.raw / 'swb_response.json.gz'
        resp.write_bytes(b'x')
        os.utime(resp, (later + 10, later + 10))
        self.assertEqual(CP.read('Jharkhand', 'Godda', 'mws', T), ({'x': 2}, None))

    def test_stamp_side_file(self):
        from seft import computed as CP
        T = ['Basantrai']
        p = CP.write('Jharkhand', 'Godda', 'mws', T, {'x': 1}, by='test')
        sp = CP.stamp_path('Jharkhand', 'Godda', 'mws')
        self.assertTrue(sp.exists())
        self.assertEqual(CP.saved_stamp('Jharkhand', 'Godda', 'mws')['by'], 'test')
        self.assertEqual(CP.status('Jharkhand', 'Godda', ['Basantrai'])['mws']['state'], 'up to date')
        # a side file that does not match the result file is ignored: the stamp is read from the result
        sp.write_text(json.dumps({'file': [0, 0], 'stamp': {'format': -1}}))
        self.assertEqual(CP.status('Jharkhand', 'Godda', ['Basantrai'])['mws']['state'], 'up to date')
        sp.unlink()
        self.assertEqual(CP.read('Jharkhand', 'Godda', 'mws', T), ({'x': 1}, None))
        CP.drop('Jharkhand', 'Godda', ('mws',))
        self.assertFalse(p.exists())

class Expressions(unittest.TestCase):
    """Compiled expressions (seft.expr.evaluate) behave as the reference tree walker."""
    def test_compiled_matches_tree(self):
        from seft.expr import evaluate, evaluate_tree, ExprError, Namespace
        nan = float('nan')
        envs = [{'x': [1.0, 2.0, nan, 5.0], 'a': 2.0, 'b': nan, 'c': True, 't': 'hilly', 'ds': Namespace(v=3.0), 'L': ['hilly', 'flat']},
                {'x': [0.0, 0.0], 'a': nan, 'b': 1.0, 'c': False, 't': 'plain', 'ds': Namespace(), 'L': []}]
        exprs = ['a > 1 and b', 'a > 1 or b', 'not c', 'not (x > 1)', 'mean(x) >= 2', 'slope(x)', 'frac(x > 1)',
                 'div(a, b)', 'a / 0', '-b', '+a', 't in L', "t not in ['hilly']", '1 < a <= 3', 'a if c else b',
                 'ntrue(a > 1, b > 0, c)', 'ds.v + 1', 'ds.missing', 'max(a, b, 0)', 'x > 1 and c', '[a, b]',
                 'early(x, k=2)', 'True and None', 'nan', 'clip(a, lo=0, hi=1)']
        def run(f, e, env):
            try: r = f(e, env)
            except Exception as ex: return ('error', type(ex).__name__, str(ex))
            if isinstance(r, np.ndarray): return ('arr', [None if v != v else v for v in r.tolist()])
            if isinstance(r, float) and r != r: return 'nan'
            return r
        for env in envs:
            for e in exprs:
                self.assertEqual(run(evaluate, e, env), run(evaluate_tree, e, env), e)
        for e in ['unknown_name + 1', 'open(a)', 'a ** 2 if c else a @ a']:
            self.assertEqual(run(evaluate, e, envs[0]), run(evaluate_tree, e, envs[0]), e)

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
            self.assertTrue((d / 'computed' / 'jharkhand' / 'godda' / 'mws.parquet').exists())
            self.assertFalse((d / 'computed' / 'jharkhand' / 'godda' / 'mws.json.gz').exists())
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

class ParquetResults(unittest.TestCase):
    """District MWS/waterbody results round-trip through parquet with identical Python objects."""
    def setUp(self):
        from seft.util import set_data_root
        self.tmp = Path(tempfile.mkdtemp())
        t = self.tmp / 'raw' / 'jharkhand' / 'godda' / 'basantrai'; t.mkdir(parents=True)
        (t / 'lulc_vector.json').write_text('{"tehsil": "Basantrai", "rows": []}')
        self.tok = set_data_root(self.tmp)

    def tearDown(self):
        from seft.util import set_data_root
        set_data_root(None); shutil.rmtree(self.tmp)

    def test_dummy_value_stays_json(self):
        from seft import computed as CP
        p = CP.write('Jharkhand', 'Godda', 'mws', ['Basantrai'], {'x': 1}, by='test')
        self.assertEqual(p.suffixes, ['.json', '.gz'])
        self.assertFalse(CP.parquet_path('Jharkhand', 'Godda', 'mws').exists())
        self.assertEqual(CP.read('Jharkhand', 'Godda', 'mws', ['Basantrai']), ({'x': 1}, None))

    def test_mws_parquet_round_trip(self):
        from seft import computed as CP
        from seft.computed_pq import read_columns, records_for_tehsil
        from seft.expr import Namespace
        rec = {
            'uid': '12_1', 'tehsil': 'Basantrai', 'tehsils': ['Basantrai', 'Mahagama'], 'area': 12.5,
            'n_villages': 2,
            'stress': {'groundwater.over_extraction': {
                'status': 'triggered', 'intensity': 70.0, 'posterior': 0.81, 'band': 'confirmed'}},
            'pathways': {'groundwater_irrigated.over_extraction': {
                'status': 'triggered', 'intensity': 70.0, 'posterior': 0.81, 'band': 'confirmed'}},
            'signals': {'s_soge_stage': {'on': True, 'grade': 0.9}},
            'env': Namespace(tree=1.0),
            'ind': {'precip_mean': np.array([1.5, np.nan])},
        }
        value = [[rec], {'Godda': {1: {'name': 'A'}}}, {'Godda': {'12_1': [1]}}, {'pools': {'x': 1}}]
        p = CP.write('Jharkhand', 'Godda', 'mws', ['Basantrai'], value, by='test')
        self.assertEqual(p.suffix, '.parquet')
        self.assertTrue(CP.meta_path('Jharkhand', 'Godda', 'mws').exists())
        self.assertFalse(CP.path('Jharkhand', 'Godda', 'mws').exists())
        got, why = CP.read('Jharkhand', 'Godda', 'mws', ['Basantrai'])
        self.assertIsNone(why)
        self.assertEqual(got[0][0]['uid'], '12_1')
        self.assertIsInstance(got[0][0]['env'], Namespace)
        self.assertEqual(got[0][0]['env'].tree, 1.0)
        self.assertTrue(np.array_equal(got[0][0]['ind']['precip_mean'], rec['ind']['precip_mean'], equal_nan=True))
        self.assertEqual(got[1], {'Godda': {1: {'name': 'A'}}})
        self.assertEqual(got[3], {'pools': {'x': 1}})
        cols = read_columns('Jharkhand', 'Godda', 'mws',
                            columns=['uid', 'stress__groundwater.over_extraction__status'], tehsil='Mahagama')
        self.assertEqual(len(cols), 1)
        self.assertEqual(cols[0]['stress__groundwater.over_extraction__status'], 'triggered')
        shared = records_for_tehsil('Jharkhand', 'Godda', 'mws', 'Mahagama', ['Basantrai'])
        self.assertEqual(len(shared), 1)
        self.assertEqual(shared[0]['uid'], '12_1')

    def test_waterbody_parquet_round_trip(self):
        from seft import computed as CP
        from seft.computed_pq import read_columns
        body = {'wb_id': '9', 'tehsil': 'Basantrai', 'type': 'farm_pond', 'status': 'regular',
                'area_ha': 1.2, 'home_mws': '12_1',
                'rules': {'too_small': {'status': 'triggered', 'intensity': 40.0, 'post': 0.6, 'band': 'likely'}}}
        p = CP.write('Jharkhand', 'Godda', 'waterbody', ['Basantrai'], [body], by='test')
        self.assertEqual(p.suffix, '.parquet')
        got, why = CP.read('Jharkhand', 'Godda', 'waterbody', ['Basantrai'])
        self.assertIsNone(why)
        self.assertEqual(got[0]['wb_id'], '9')
        self.assertEqual(got[0]['rules']['too_small']['post'], 0.6)
        cols = read_columns('Jharkhand', 'Godda', 'waterbody', columns=['wb_id', 'rule__too_small__status'],
                            tehsil='Basantrai')
        self.assertEqual(cols[0]['rule__too_small__status'], 'triggered')

if __name__ == '__main__':
    unittest.main()
