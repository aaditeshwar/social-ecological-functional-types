"""Offline tests for core_seft (no network)."""
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from core_seft.present import present_interventions, present_mws, mws_diff, jsonable, dump_mws, dump_waterbody
from core_seft.types import AnalyseResult
from seft.interventions import load_interventions
from seft.stresses import load_graph, load_taxonomy
from seft.signals import load_signals
from seft.schemes import load_schemes
from seft.assess import load_questions


def sample_record():
    return {
        'uid': '12_313813', 'state': 'Jharkhand', 'district': 'Godda', 'tehsil': 'Basantrai',
        'tehsils': ['Basantrai', 'Mahagama'], 'area': 1324.47, 'n_villages': 8,
        'ctx': {'rainfall': 'humid', 'aquifer': 'alluvium', 'terrain': 'plain',
                'gw_category': 'semi_critical', 'canal': 'no_canal', 'cropping': 'intensive'},
        'env': {'f_crop': 0.5, 'rain_norm': 1200, 'rain_factor': 1.0, 'share_groundwater_irrigated': 0.5},
        'ind': {'f_crop': 0.5, 'precip_mean': 1100, 'rain_norm': 1200, 'n_canals': 0, 'swb_frac': 0.01,
                'f_forest': 0.1, 'f_commons': 0.05},
        'mix': {'shares': {'groundwater_irrigated': 0.5, 'rainfed_dryland': 0.2, 'forest_fringe': 0.3,
                           'rainfed_rice_subhumid': 0, 'canal_irrigated': 0, 'tank_irrigated': 0,
                           'tree_crops': 0, 'pastoral': 0, 'peri_urban': 0},
                'present': ['groundwater_irrigated', 'rainfed_dryland', 'forest_fringe'],
                'dominant': 'groundwater_irrigated', 'raw_total': 1.0},
        'mix0': {'shares': {'groundwater_irrigated': 0.5}, 'present': ['groundwater_irrigated'],
                 'dominant': 'groundwater_irrigated', 'raw_total': 1.0},
        'stress': {
            'groundwater.over_extraction': {
                'status': 'triggered', 'intensity': 72, 'severity': 'moderate', 'positive': True,
                'posterior': 0.81, 'band': 'confirmed', 'signals_on': ['s_soge_stage'], 'signals_unknown': [],
            },
            'soil.erosion': {
                'status': 'not applicable', 'intensity': None, 'positive': False,
                'signals_on': [], 'signals_unknown': [],
            },
        },
        'pathways': {
            'agriculture.water_security': {
                'status': 'triggered', 'intensity': 72, 'severity': 'moderate',
                'positive': ['groundwater.over_extraction'], 'posterior': 0.81, 'band': 'confirmed',
            }
        },
        'signals': {
            's_soge_stage': {'kind': 'stress', 'on': True, 'grade': 0.7, 'threshold': 0.7, 'basis': 'absolute'},
        },
        'schemes': [{'id': 'mgnrega_nrm', 'because': ['groundwater.over_extraction'], 'archetypes': ['groundwater_irrigated']}],
        'interventions': [
            {'id': 'loose_boulder_check', 'fit': 'possible', 'because': ['groundwater.recharge_opportunity'], 'side': 'supply'},
            {'id': 'farm_pond', 'fit': 'not suited', 'because': ['drought.kharif_drought'], 'side': 'supply'},
        ],
        'answers': {},
    }


class PresentTests(unittest.TestCase):
    def test_jsonable_nan(self):
        import math
        self.assertIsNone(jsonable(float('nan')))
        self.assertEqual(jsonable({'a': 1}), {'a': 1})

    def test_interventions_omit_not_suited(self):
        IV = load_interventions()
        rows = [
            {'id': 'loose_boulder_check', 'fit': 'suited', 'because': ['soil.erosion'], 'side': 'supply'},
            {'id': 'farm_pond', 'fit': 'not suited', 'because': ['drought.kharif_drought'], 'side': 'supply'},
        ]
        out = present_interventions(rows, IV)
        self.assertEqual([x['fit'] for x in out], ['suited'])
        self.assertTrue(out[0]['name'])
        self.assertIn('what', out[0])
        full = present_interventions(rows, IV, detail='full')
        self.assertEqual({x['fit'] for x in full}, {'suited', 'not suited'})

    def test_mws_envelope(self):
        r = sample_record()
        out = present_mws(
            r, load_graph(), load_taxonomy(), load_signals(), load_schemes(),
            load_questions(), load_interventions(),
            {'library': '0.1.0', 'knowledge': '0.1.0'},
        )
        self.assertIsInstance(out, AnalyseResult)
        d = out.to_dict()
        self.assertEqual(d['kind'], 'mws')
        self.assertEqual(d['uid'], '12_313813')
        self.assertEqual(d['mix']['dominant'], 'groundwater_irrigated')
        self.assertTrue(d['context']['rainfall'])
        self.assertTrue(d['schemes'])
        self.assertTrue(d['interventions'])
        self.assertNotIn('not suited', {i['fit'] for i in d['interventions']})
        self.assertTrue(d['notes'])
        self.assertTrue(d['questions'])
        self.assertIn('must_ask', d['questions'][0])
        self.assertIn(d['questions'][0]['must_ask']['band'], ('must', 'useful', 'skip'))
        scores = [q['must_ask']['score'] for q in d['questions'] if q.get('must_ask')]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertTrue(d['commons_connect'])
        self.assertTrue(any(q['form'] == 'landscape' for q in d['commons_connect']))
        self.assertIn('must_ask', d['commons_connect'][0])
        self.assertIn('labels', d['mix'])
        self.assertTrue(d['mix'].get('dominant_label'))
        self.assertIn('labels', d['context'])
        self.assertEqual(d['library_version'], '0.1.0')
        self.assertEqual(d['knowledge_version'], '0.1.0')

    def test_dump_mws_uses_variable_and_share_names(self):
        from seft.indicators import load_variables
        from seft.archetypes import load_archetypes
        from seft.context import load_contexts
        r = sample_record()
        d = dump_mws(r, load_variables(), load_archetypes(), load_contexts(),
                     {'library': '0.5.1', 'knowledge': '0.5.0'})
        self.assertEqual(d['kind'], 'mws')
        self.assertEqual(d['id'], '12_313813')
        self.assertEqual(d['uid'], '12_313813')
        self.assertEqual(d['f_crop'], 0.5)
        self.assertEqual(d['rain_norm'], 1200)
        self.assertEqual(d['share_groundwater_irrigated'], 0.5)
        self.assertEqual(d['ctx_aquifer'], 'alluvium')
        self.assertEqual(d['dominant_system'], 'groundwater_irrigated')
        self.assertIn('precip_mean', d)
        self.assertNotIn('notes', d)
        self.assertNotIn('lulc', d)
        self.assertNotIn('crop_ts', d)
        r['env'] = dict(r['env'] or {})
        r['env']['crop_ts'] = [1.0, 2.0, 3.0]
        r['env']['lulc'] = {'cropland_area': [10.0, 11.0]}
        full = dump_mws(r, load_variables(), load_archetypes(), load_contexts(),
                        {'library': '0.5.1', 'knowledge': '0.5.0'}, detail=True)
        for k, v in d.items():
            self.assertEqual(full[k], v, k)
        self.assertEqual(full['crop_ts'], [1.0, 2.0, 3.0])
        self.assertEqual(full['lulc']['cropland_area'], [10.0, 11.0])
        self.assertIn('years', full)

    def test_dump_waterbody_uses_variable_and_mws_names(self):
        K = {'variables': {'variables': [
            {'id': 'k_fill'}, {'id': 'retention_kr'}, {'id': 'wb_type'},
        ]}}
        b = {
            'wb_id': 4264443, 'state': 'Jharkhand', 'district': 'Godda', 'tehsil': 'Basantrai',
            'type': 'village_pond', 'status': 'regular', 'area_ha': 0.7, 'home_mws': '12_313813',
            'stream_order': 1, 'wb_type': 'Pond',
            'vars': {'k_fill': 80.0, 'retention_kr': 0.4, 'years_wet': 8},
            'mws': {'mws_f_crop': 0.5, 'share_groundwater_irrigated': 0.4, 'ctx_aquifer': 'alluvium'},
        }
        d = dump_waterbody(b, K, {'library': '0.5.1', 'knowledge': '0.5.0'})
        self.assertEqual(d['kind'], 'waterbody')
        self.assertEqual(d['id'], '4264443')
        self.assertEqual(d['k_fill'], 80.0)
        self.assertEqual(d['retention_kr'], 0.4)
        self.assertEqual(d['years_wet'], 8)
        self.assertEqual(d['wb_type'], 'Pond')
        self.assertEqual(d['mws_f_crop'], 0.5)
        self.assertEqual(d['share_groundwater_irrigated'], 0.4)
        self.assertEqual(d['ctx_aquifer'], 'alluvium')
        self.assertNotIn('k', d)
        self.assertNotIn('zoi', d)
        b['k'] = [80.0, 70.0]
        b['years'] = ['2017', '2018']
        b['zoi'] = {'cropping_intensity': [1.2, 1.3]}
        full = dump_waterbody(b, K, {'library': '0.5.1', 'knowledge': '0.5.0'}, detail=True)
        for k, v in d.items():
            self.assertEqual(full[k], v, k)
        self.assertEqual(full['k'], [80.0, 70.0])
        self.assertEqual(full['years'], ['2017', '2018'])
        self.assertEqual(full['zoi']['cropping_intensity'], [1.2, 1.3])

    def test_diff_detects_scheme_change(self):
        b = sample_record()
        a = sample_record()
        a['schemes'] = []
        a['interventions'] = [{'id': 'loose_boulder_check', 'fit': 'suited', 'because': [], 'side': 'supply'}]
        d = mws_diff(b, a)
        self.assertEqual(d['schemes_removed'], ['mgnrega_nrm'])
        self.assertIn('loose_boulder_check', d['interventions'])


class SessionOfflineTests(unittest.TestCase):
    def test_named_tehsil_not_gated_by_active_locations(self):
        import tempfile
        from core_seft import Session, CacheMiss
        tmp = tempfile.mkdtemp()
        s = Session(data_dir=tmp, knowledge_dir=str(REPO / 'knowledge'), log=lambda *a, **k: None)
        ts = s._tehsils_for_query('tehsil', 'Jharkhand', 'Jamtara', tehsil='Narayanpur', fetch=False)
        self.assertEqual(ts, ['Narayanpur'])
        with self.assertRaises(CacheMiss):
            s.analyse('tehsil', state='Jharkhand', district='Jamtara', tehsil='Narayanpur', fetch=False)

    def test_unknown_kind(self):
        from core_seft import Session, UnknownEntity
        s = Session(data_dir=str(REPO / 'data'), log=lambda *a, **k: None)
        with self.assertRaises(UnknownEntity):
            s.analyse('village', state='Jharkhand', district='Godda')

    def test_cache_miss(self):
        import tempfile
        from core_seft import Session, CacheMiss
        tmp = tempfile.mkdtemp()
        s = Session(data_dir=tmp, knowledge_dir=str(REPO / 'knowledge'), log=lambda *a, **k: None)
        with self.assertRaises(CacheMiss):
            s.analyse('district', state='Jharkhand', district='Godda', fetch=False)
        with self.assertRaises(CacheMiss):
            s.analyse('tehsil', state='Jharkhand', district='Godda', tehsil='Basantrai', fetch=False)
        with self.assertRaises(CacheMiss):
            s.analyse('mws', state='Jharkhand', district='Godda', uid='12_313813', fetch=False)
        from core_seft import UnknownEntity
        with self.assertRaises(UnknownEntity):
            s.analyse('mws', state='Jharkhand', district='Godda', uid='12_313813', fetch=True)
        with self.assertRaises(UnknownEntity):
            s.analyse('waterbody-impact', state='Maharashtra', district='Pune', uid='3229973', fetch=True)
        with self.assertRaises(CacheMiss):
            s.analyse('waterbody-impact', state='Maharashtra', district='Pune', tehsil='Daund',
                      uid='3229973', fetch=False)

    def test_find_wb_by_fragment_id(self):
        from core_seft import Session
        s = Session(data_dir=str(REPO / 'data'), log=lambda *a, **k: None)
        bodies = [{'wb_id': 99, 'fragment_ids': [7806220, 99], 'area_ha': 0.8, 'zoi_match': 'location'}]
        b = s._find_wb(bodies, '7806220', 'Maharashtra', 'Pune')
        self.assertEqual(b['wb_id'], 99)

    def test_mws_scope_is_tehsil_not_district(self):
        from seft.util import set_data_root
        set_data_root(REPO / 'data')
        from seft.store.presence import has_mws
        if not has_mws('Jharkhand', 'Godda', 'Basantrai'):
            self.skipTest('Godda cache not present')
        from core_seft import Session
        s = Session(data_dir=str(REPO / 'data'), knowledge_dir=str(REPO / 'knowledge'),
                    log=lambda *a, **k: None)
        s._activate()
        ts = s._tehsils_for_query('mws', 'Jharkhand', 'Godda', uid='12_313813', fetch=False)
        self.assertIn('Basantrai', ts)
        self.assertLess(len(ts), len(s._tehsils('Jharkhand', 'Godda')))

    def test_analyse_cached_godda_mws(self):
        from seft.util import set_data_root
        set_data_root(REPO / 'data')
        from seft.store.presence import has_mws
        if not has_mws('Jharkhand', 'Godda', 'Basantrai'):
            self.skipTest('Godda cache not present')
        from core_seft import Session
        s = Session(data_dir=str(REPO / 'data'), knowledge_dir=str(REPO / 'knowledge'),
                    log=lambda *a, **k: None)
        r = s.analyse('mws', state='Jharkhand', district='Godda', uid='12_313813', fetch=False)
        self.assertEqual(r.kind, 'mws')
        self.assertEqual(r.uid, '12_313813')
        self.assertTrue(r.mix['dominant'])
        self.assertTrue(r.context)
        self.assertIsInstance(r.interventions, list)
        self.assertIsInstance(r.schemes, list)
        self.assertTrue(r.questions)
        self.assertIn('must_ask', r.questions[0])
        self.assertGreaterEqual(r.questions[0]['must_ask']['score'], r.questions[-1]['must_ask']['score'])
        self.assertTrue(r.commons_connect)
        self.assertTrue(any(q.get('form') == 'landscape' for q in r.commons_connect))
        self.assertTrue(any((q.get('must_ask') or {}).get('score') is not None for q in r.commons_connect))
        self.assertTrue(r.must_ask_summary.get('atlas'))
        r2 = s.analyse('mws', state='Jharkhand', district='Godda', uid='12_313813',
                       answers={'sys_irrigated_share': 'low'}, fetch=False)
        self.assertEqual(r2.answers_applied.get('sys_irrigated_share'), 'low')
        self.assertIsNotNone(r2.diff)

    def test_analyse_cached_godda_waterbody(self):
        from seft.util import set_data_root
        set_data_root(REPO / 'data')
        from seft.store.presence import has_waterbodies
        if not has_waterbodies('Jharkhand', 'Godda', 'Basantrai'):
            self.skipTest('Godda waterbody layers not present')
        from core_seft import Session
        s = Session(data_dir=str(REPO / 'data'), knowledge_dir=str(REPO / 'knowledge'),
                    log=lambda *a, **k: None)
        r = s.analyse('waterbody', state='Jharkhand', district='Godda', uid='4327904', fetch=False)
        self.assertEqual(r.kind, 'waterbody')
        self.assertTrue(r.questions)
        self.assertIn('must_ask', r.questions[0])
        self.assertTrue(any(q.get('form') == 'waterbody' for q in r.commons_connect))
        self.assertTrue(r.identity.get('type_label'))
        # tehsil= is the fetch grain, not a filter: 4327904 is listed in Basantrai's layer but sits in Pathargama
        r2 = s.analyse('waterbody', state='Jharkhand', district='Godda', tehsil='Basantrai',
                       uid='4327904', fetch=False)
        self.assertEqual(str(r2.uid), '4327904')
        self.assertEqual(r2.tehsil, 'Pathargama')
        r3 = s.analyse('waterbody', state='Jharkhand', district='Godda', tehsil='Basantrai',
                       uid='4264443', fetch=False)
        self.assertEqual(str(r3.uid), '4264443')
        self.assertEqual(r3.tehsil, 'Basantrai')

    def test_data_unknown_kind(self):
        from core_seft import Session, UnknownEntity
        s = Session(data_dir=str(REPO / 'data'), log=lambda *a, **k: None)
        with self.assertRaises(UnknownEntity):
            s.data('village', state='Jharkhand', district='Godda', id='357120')

    def test_data_cache_miss(self):
        import tempfile
        from core_seft import Session, CacheMiss, UnknownEntity
        tmp = tempfile.mkdtemp()
        s = Session(data_dir=tmp, knowledge_dir=str(REPO / 'knowledge'), log=lambda *a, **k: None)
        with self.assertRaises(CacheMiss):
            s.data('mws', state='Jharkhand', district='Godda', id='12_313813', fetch=False)
        with self.assertRaises(UnknownEntity):
            s.data('mws', state='Jharkhand', district='Godda', fetch=False)

    def test_data_cached_godda_mws(self):
        import json
        from seft.util import set_data_root
        from seft.indicators import load_variables
        set_data_root(REPO / 'data')
        from seft.store.presence import has_mws
        if not has_mws('Jharkhand', 'Godda', 'Basantrai'):
            self.skipTest('Godda cache not present')
        from core_seft import Session
        s = Session(data_dir=str(REPO / 'data'), knowledge_dir=str(REPO / 'knowledge'),
                    log=lambda *a, **k: None)
        d = s.data('mws', state='Jharkhand', district='Godda', tehsil='Basantrai', id='12_313813',
                   fetch=False)
        self.assertEqual(d['kind'], 'mws')
        self.assertEqual(d['id'], '12_313813')
        self.assertEqual(d['uid'], '12_313813')
        ids = [v['id'] for v in load_variables() if not v.get('series')]
        for k in ('f_crop', 'rain_norm', 'precip_mean', 'share_groundwater_irrigated', 'ctx_aquifer'):
            self.assertIn(k, d)
        for k in ids:
            self.assertIn(k, d)
        self.assertIsInstance(d['f_crop'], (int, float))
        self.assertTrue(d['dominant_system'])
        json.dumps(d)
        self.assertNotIn('lulc', d)
        d2 = s.data('mws', state='Jharkhand', district='Godda', uid='12_313813', fetch=False)
        self.assertEqual(d2['uid'], d['uid'])
        self.assertEqual(d2['f_crop'], d['f_crop'])
        full = s.data('mws', state='Jharkhand', district='Godda', tehsil='Basantrai', id='12_313813',
                      fetch=False, detail=True)
        for k, v in d.items():
            self.assertEqual(full[k], v, k)
        self.assertIn('years', full)
        self.assertEqual(len(full['crop_ts']), len(full['years']))
        self.assertIn('lulc', full)
        self.assertIn('hydro', full)
        self.assertIn('hseas', full)
        self.assertTrue(full['lulc'].get('cropland_area'))
        self.assertTrue(full['hseas'].get('et_kharif'))
        json.dumps(full)

    def test_data_cached_godda_waterbody(self):
        import json
        from seft.util import set_data_root
        set_data_root(REPO / 'data')
        from seft.store.presence import has_waterbodies
        if not has_waterbodies('Jharkhand', 'Godda', 'Basantrai'):
            self.skipTest('Godda waterbody layers not present')
        from core_seft import Session
        s = Session(data_dir=str(REPO / 'data'), knowledge_dir=str(REPO / 'knowledge'),
                    log=lambda *a, **k: None)
        from seft.util import load_json, knowledge_dir
        d = s.data('wb', state='Jharkhand', district='Godda', tehsil='Basantrai', id='4264443',
                   fetch=False)
        self.assertEqual(d['kind'], 'waterbody')
        self.assertEqual(d['id'], '4264443')
        ids = [v['id'] for v in load_json(knowledge_dir() / 'waterbody' / 'variables.json')['variables']]
        for k in ids:
            self.assertIn(k, d)
        self.assertTrue(any(k.startswith('mws_') for k in d))
        self.assertTrue(any(k.startswith('share_') for k in d))
        self.assertTrue(any(k.startswith('ctx_') for k in d))
        json.dumps(d)
        self.assertNotIn('k', d)
        full = s.data('wb', state='Jharkhand', district='Godda', tehsil='Basantrai', id='4264443',
                      fetch=False, detail=True)
        for k, v in d.items():
            self.assertEqual(full[k], v, k)
        self.assertTrue(full.get('years'))
        self.assertEqual(len(full['k']), len(full['years']))
        self.assertIn('zoi', full)
        self.assertTrue(full['zoi'].get('cropping_intensity'))
        json.dumps(full)


if __name__ == '__main__':
    unittest.main()
