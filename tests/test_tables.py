"""Session.places, Session.table (entity, year and season grains, conditions), Session.schema, and the typed
series of Session.data(detail=True)."""
import json, shutil, tempfile, unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TEHSILS = ('basantrai', 'mahagama')


class Tables(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from core_seft import Session
        cls.tmp = Path(tempfile.mkdtemp())
        for t in TEHSILS:
            src = REPO / 'data' / 'raw' / 'jharkhand' / 'godda' / t
            if not (src / 'swb_layers.json.gz').exists():
                raise unittest.SkipTest(f'{t} cache not present')
            shutil.copytree(src, cls.tmp / 'raw' / 'jharkhand' / 'godda' / t)
        (cls.tmp / 'geo').mkdir(); shutil.copy(REPO / 'data' / 'geo' / 'geometry_examples.json', cls.tmp / 'geo')
        cls.s = Session(data_dir=cls.tmp, knowledge_dir=REPO / 'knowledge', log=None)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_places(self):
        P = self.s.places()
        self.assertEqual({(p['state'], p['district'], p['tehsil']) for p in P},
                         {('Jharkhand', 'Godda', 'Basantrai'), ('Jharkhand', 'Godda', 'Mahagama')})
        self.assertTrue(all(p['mws'] and p['waterbody'] for p in P))

    def test_place_errors_suggest(self):
        from core_seft import CacheMiss, UnknownEntity
        with self.assertRaises(CacheMiss) as e:
            self.s.table('mws', ('Bihar', 'Godda'))
        self.assertIn("('Jharkhand', 'Godda')", str(e.exception))
        with self.assertRaises(CacheMiss) as e:
            self.s.table('mws', ('Godda', 'Godda'))
        self.assertIn("('Jharkhand', 'Godda')", str(e.exception))
        with self.assertRaises(CacheMiss) as e:
            self.s.table('mws', ('Jharkhand', 'Dumka'))
        self.assertIn('Cached districts of Jharkhand: Godda', str(e.exception))
        with self.assertRaises(UnknownEntity):
            self.s.table('mws', 'Godda', grain='month')

    def test_entity_grain(self):
        T = self.s.table('mws', 'Godda', as_='rows')
        ids = [r['mws_id'] for r in T]
        self.assertEqual(len(ids), len(set(ids)))                     # a border MWS is one row
        r = next(x for x in T if x['mws_id'] == '12_313813')
        d = self.s.data('mws', state='Jharkhand', district='Godda', id='12_313813', fetch=False)
        for k in ('dg_share', 'precip_mean', 'ctx_aquifer', 'share_rainfed_rice_subhumid', 'dominant_system'):
            self.assertEqual(r[k], d[k])
        both = [x for x in T if len(x['tehsils']) > 1]
        self.assertTrue(both)
        # asking for one tehsil matches on tehsils, so border MWS stay
        B = self.s.table('mws', 'Basantrai', as_='rows')
        self.assertEqual({x['mws_id'] for x in B}, {x['mws_id'] for x in T if 'Basantrai' in x['tehsils']})
        self.assertEqual(len(self.s.table('mws', [('Jharkhand', 'Godda', 'Basantrai'), 'Godda'], as_='rows')), len(T))

    def test_year_and_season_grains(self):
        Y = self.s.table('mws', 'Basantrai', grain='year')
        self.assertEqual(str(Y.schema.field('year').type), 'int64')
        self.assertEqual(str(Y.schema.field('hydro.precipitation').type), 'double')
        for k in ('state', 'district', 'tehsil', 'tehsils', 'ctx_aquifer', 'share_rainfed_rice_subhumid'):
            self.assertIn(k, Y.column_names)
        self.assertEqual(sorted(set(Y.column('year').to_pylist())), list(range(2017, 2025)))
        self.assertIn(b'year_note', Y.schema.metadata)
        # every series variable of variables.json is a column, equal to its sum of ci.* parts
        from seft.indicators import load_variables
        series = [v for v in load_variables() if v.get('series')]
        constant = {'nrega_present'}            # a 0/1 flag per MWS, not a yearly series
        for v in series:
            if v['id'] in constant:
                self.assertNotIn(v['id'], Y.column_names)
                continue
            self.assertIn(v['id'], Y.column_names)
            self.assertEqual(str(Y.schema.field(v['id']).type), 'double')
            parts = [x.strip() for x in v['expr'].split('+')]
            self.assertTrue(all(x.startswith('ci.') for x in parts), v['expr'])
            for row in Y.to_pylist():
                vals = [row[x] for x in parts]
                if row[v['id']] is None or any(x is None for x in vals):
                    continue
                self.assertAlmostEqual(row[v['id']], sum(vals), places=6)
        self.assertEqual(Y.column('irr_ts').null_count < Y.num_rows, True)
        S = self.s.table('mws', 'Basantrai', grain='season', as_='rows')
        self.assertEqual({x['season'] for x in S}, {'kharif', 'rabi', 'zaid'})
        self.assertEqual(len(S), 3 * Y.num_rows)
        y = next(x for x in Y.to_pylist() if x['year'] == 2019)
        seas = [x for x in S if x['mws_id'] == y['mws_id'] and x['year'] == 2019]
        # the CoRE Stack seasonal and yearly layers are separate products: the seasons add up to about the year
        self.assertAlmostEqual(sum(x['hseas.precipitation'] for x in seas), y['hydro.precipitation'],
                               delta=0.05 * y['hydro.precipitation'])

    def test_conditions(self):
        T = self.s.table('mws', 'Basantrai', conditions=True, as_='rows')
        r = T[0]
        holds = [k for k in r if k.endswith('__holds')]
        self.assertTrue(holds)
        for k in holds:
            st = r[k[:-len('__holds')] + '__status']
            self.assertEqual(r[k], None if st in (None, 'unknown') else st == 'triggered')
        self.assertTrue(all({'id', 'kind', 'grade'} <= set(s) for s in r['signals_on']))
        self.assertTrue(any(x[k] for x in T for k in holds))
        W = self.s.table('waterbody', 'Basantrai', conditions=True, as_='rows')
        self.assertTrue(any(k.startswith('wb.') and k.endswith('__holds') for k in W[0]))

    def test_columns_and_hints(self):
        from core_seft import UnknownColumn
        T = self.s.table('mws', 'Basantrai', columns=['dg_share'])
        self.assertEqual(T.column_names, ['mws_id', 'state', 'district', 'tehsil', 'dg_share'])
        with self.assertRaises(UnknownColumn) as e:
            self.s.table('mws', 'Basantrai', columns=['dg_shar', 'hydro.precipitation', 'canal_present'])
        msg = str(e.exception)
        self.assertIn('nearest: dg_share', msg)
        self.assertIn("grain='year'", msg)
        self.assertIn("ctx_canal == 'canal_present'", msg)

    def test_schema(self):
        S = {d['name']: d for d in self.s.schema('mws', 'entity', 'Godda')}
        self.assertEqual(S['dg_share']['dtype'], 'double')
        self.assertTrue(S['dg_share']['label'] and S['dg_share']['expr'])
        self.assertTrue(set(S['ctx_aquifer']['values']) <= {'hard_rock', 'alluvium'})
        self.assertEqual(S['share_rainfed_dryland']['group'], 'system share')
        Y = {d['name']: d for d in self.s.schema('mws', 'year', 'Basantrai')}
        self.assertEqual(Y['hydro.precipitation']['unit'], 'mm')
        self.assertEqual((Y['irr_ts']['label'], Y['irr_ts']['unit'], Y['irr_ts']['group'], Y['irr_ts']['source']),
                         ('Area cropped outside kharif (series)', 'ha', 'cropping', 'knowledge/variables.json'))
        self.assertTrue(Y['crop_ts']['expr'].startswith('ci.single_cropped_area'))
        self.assertIn('2017 is 2017-18', Y['year']['description'])
        W = {d['name']: d for d in self.s.schema('waterbody', 'year', 'Basantrai')}
        self.assertEqual(W['krz']['unit'], '%')

    def test_saved_table_reused(self):
        self.s.table('mws', 'Godda')
        saved = list((self.tmp / 'computed' / 'jharkhand' / 'godda').glob('table_mws_entity.parquet'))
        self.assertEqual(len(saved), 1)
        from core_seft import Session
        s2 = Session(data_dir=self.tmp, knowledge_dir=REPO / 'knowledge', log=None)
        a = s2.table('mws', 'Godda', as_='rows')
        self.assertFalse(s2._mws)                                    # read from the saved table, not the records
        self.assertEqual(a, self.s.table('mws', 'Godda', as_='rows'))

    def test_data_detail_series_are_numbers(self):
        d = self.s.data('mws', state='Jharkhand', district='Godda', id='12_313813', fetch=False, detail=True)
        self.assertEqual(d['years'], list(range(2017, 2025)))
        self.assertIsInstance(d['hydro']['precipitation'], list)
        self.assertTrue(all(isinstance(x, (int, float)) or x is None for x in d['hydro']['precipitation']))
        self.assertIsInstance(d['hseas']['et_kharif'], list)
        json.dumps(d)


if __name__ == '__main__':
    unittest.main()
