"""Offline tests for Session.report (uses Godda cache when present)."""
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from core_seft.errors import UnknownEntity
from core_seft.report import load_report_knowledge, html as render_html
from core_seft.types import ReportResult


class ReportKnowledgeTests(unittest.TestCase):
    def test_pack_loads(self):
        pack = load_report_knowledge(REPO / 'knowledge')
        self.assertIn('lulc', pack['layers']['layers'])
        self.assertIn('delta_g', pack['layers']['layers'])
        self.assertIn('facilitator', pack['personas']['personas'])
        self.assertTrue(pack['personas']['personas']['facilitator'].get('collapse_rest'))
        self.assertIn('agriculture.water_security', pack['chapters']['mws']['stress_maps'])
        pmaps = pack['chapters']['mws']['pathway_maps']
        from core_seft.report import _rule_maps, _pick_maps, _layer_spec, _wms_map
        # rules: first match per slot, unconditional default last; tehsil context in slot 1
        self.assertEqual(_rule_maps(pmaps['groundwater.over_extraction'], {'s_soge_stage'})[0],
                         ['lulc_irrigated', 'delta_g'])
        self.assertEqual(_rule_maps(pmaps['groundwater.over_extraction'], {'ctx_hard_rock', 's_gw_deficit'})[0],
                         ['irrigated_lowland', 'delta_g'])
        self.assertEqual(_rule_maps(pmaps['groundwater.over_extraction'], {'ctx_hard_rock', 'ctx_flat'})[0],
                         ['lulc_irrigated'])
        self.assertEqual(_rule_maps(pmaps['drought.kharif_drought'], {'ctx_runoff_loss'})[0], ['sk_upland'])
        self.assertEqual(_rule_maps(pmaps['drought.kharif_drought'], {'ctx_runoff_loss', 'ctx_flat', 's_drought_years'})[0],
                         ['lulc_single_kharif', 'drought'])
        self.assertEqual(_rule_maps(pmaps['forest.tree_cover_loss'], {'s_forest_to_farm'})[0], ['trees_to_crops'])
        self.assertEqual(_rule_maps(pmaps['forest.tree_cover_loss'], set())[0], ['tree_loss_any'])
        self.assertEqual(_rule_maps('lulc', set())[0], ['lulc'])
        picks = _pick_maps(pack['chapters']['mws'], 'agriculture.water_security',
                           ['groundwater.over_extraction', 'groundwater.water_balance_deficit'],
                           {}, {'s_soge_stage'})
        # delta_g is not repeated for the second pathway
        self.assertEqual([l for _, l, _ in picks], [['lulc_irrigated', 'delta_g'], ['lulc_double']])
        lay = pack['layers']['layers']
        self.assertEqual(lay['sk_upland'].get('intersect'), ['terrain_upland'])
        sk, _ = _layer_spec(pack, 'sk_upland')
        self.assertEqual(sk.get('keep_values'), [8])           # inherited through lulc_single_kharif
        self.assertEqual(sk.get('workspace'), 'LULC_level_3')  # chained 'use'
        m = _wms_map(pack, 'sk_upland', 'Godda', 'Basantrai')
        self.assertEqual(len(m['clip']), 1)
        self.assertIn('terrain', m['clip'][0]['layers'])
        self.assertIn('opacity="0"', m['clip'][0]['sld'])
        self.assertIn('terrain', m['context']['layers'])
        lo = _wms_map(pack, 'irrigated_lowland', 'Godda', 'Basantrai')
        self.assertNotIn('surface_waterbodies', lo['layers'])     # overlay kept out of the clipped image
        self.assertIn('surface_waterbodies', lo['overlays'][0]['layers'])
        plain = _wms_map(pack, 'lulc', 'Godda', 'Basantrai')
        self.assertIn('ColorMap', plain.get('sld') or '')          # legend colours, not GeoServer's default
        self.assertNotIn('opacity="0"', plain.get('sld') or '')
        self.assertIsNone(plain.get('clip'))
        sm = pack['chapters']['mws']['system_maps']
        self.assertEqual(sm['rainfed_dryland'], 'sk_upland')
        self.assertEqual(sm['forest_fringe'], 'trees_hill')
        self.assertEqual(sm['tree_crops'], 'trees_plain')
        from core_seft.report import _signal_meta
        sig = _signal_meta()
        for pid, rules in pmaps.items():
            if isinstance(rules, str):
                continue
            for rule in rules:
                for x in (rule.get('when') or []) + (rule.get('unless') or []):
                    self.assertIn(x, sig, f'{pid}: unknown signal {x}')
        self.assertEqual(pack['chapters']['mws']['stress_maps']['agriculture.waterbody'], 'water_swb')
        self.assertEqual(pack['layers']['layers']['delta_g'].get('frame'), 'tehsil')
        self.assertEqual(pack['layers']['layers']['lulc_swb'].get('use'), 'lulc')
        self.assertEqual(pack['layers']['layers']['lulc_water'].get('keep_values'), [2, 3, 4])
        self.assertEqual(pack['layers']['layers']['lulc_single_kharif'].get('keep_values'), [8])
        self.assertEqual(pack['layers']['layers']['lulc_rabi'].get('keep_values'), [9, 10])
        self.assertIsNone(pack['chapters']['waterbody'].get('hold_layer'))
        self.assertEqual(pack['chapters']['waterbody'].get('zoi_layer'), 'lulc')
        from core_seft.report import _pick_layers, _layer_spec, _wms_map
        water = _wms_map(pack, 'lulc_water', 'Godda', 'Basantrai')
        self.assertIn('ColorMap', water.get('sld') or '')
        self.assertIn('quantity="2"', water.get('sld') or '')
        self.assertIn('opacity="0"', water.get('sld') or '')
        self.assertTrue(all(it.get('value') in (2, 3, 4) for it in water['legend'] if 'value' in it))
        pairs = _pick_layers(pack['chapters']['mws'], 'agriculture.water_security',
                             ['groundwater.over_extraction', 'drought.kharif_drought'])
        self.assertEqual([lid for _, lid in pairs], ['lulc_irrigated', 'lulc_single_kharif'])
        ids = set()
        def _take(d):
            for v in (d or {}).values():
                if isinstance(v, str):
                    ids.add(v)
                for rule in (v if isinstance(v, list) else []):
                    ids.update(rule.get('maps') or [])
        _take(pack['chapters']['mws'].get('pathway_maps'))
        _take(pack['chapters']['mws'].get('stress_maps'))
        _take(pack['chapters']['mws'].get('landscape_by_mix'))
        _take(pack['chapters']['mws'].get('system_maps'))
        _take(pack['chapters']['waterbody'].get('rule_maps'))
        for key in ('landscape_layer', 'hold_layer', 'zoi_layer'):
            v = pack['chapters']['waterbody'].get(key)
            if v:
                ids.add(v)
        raw = pack['layers']['layers']
        missing = [lid for lid in sorted(ids) if not (_layer_spec(pack, lid)[0] or {}).get('layer_name')]
        self.assertEqual(missing, [])
        for lid in sorted(ids):
            spec, _ = _layer_spec(pack, lid)
            self.assertTrue(spec and spec.get('layer_name'), lid)
            self.assertIsNotNone(_wms_map(pack, lid, 'Godda', 'Basantrai'), lid)

    def test_html_shell_has_no_key(self):
        spec = {'title': 'T', 'place': 'P', 'chapters': [], 'versions': {'library': '0', 'knowledge': '0'}}
        h = render_html(spec)
        self.assertIn('SEFTReport', h)
        self.assertIn('report-spec', h)
        self.assertNotIn('CORE_STACK_API_KEY', h)
        self.assertNotIn('X-API-Key', h)
        self.assertNotIn('ol.js', h)
        self.assertIn('GetMap', h)


class ReportSessionTests(unittest.TestCase):
    def setUp(self):
        from seft.util import raw_dir, set_data_root
        set_data_root(REPO / 'data')
        if not (raw_dir('Jharkhand', 'Godda', 'Basantrai') / 'lulc_vector.json').exists():
            self.skipTest('Godda cache not present')
        from core_seft import Session
        self.s = Session(data_dir=str(REPO / 'data'), knowledge_dir=str(REPO / 'knowledge'),
                         log=lambda *a, **k: None)

    def test_personas_differ(self):
        args = dict(state='Jharkhand', district='Godda', tehsil='Basantrai', uid='12_313813', fetch=False)
        f = self.s.report('mws', persona='facilitator', **args).to_dict()
        e = self.s.report('mws', persona='expert', **args).to_dict()
        o = self.s.report('mws', persona='officer', **args).to_dict()
        ids = lambda d: [c['id'] for c in d['chapters']]
        # the intro note is shown once, at the top
        for d in (f, e, o):
            self.assertTrue(d['intro_note'])
            self.assertFalse(next(c for c in d['chapters'] if c['id'] == 'intro').get('prose'))
        self.assertIn('field_tasks', ids(f))
        self.assertNotIn('hydrogeology', ids(f))
        self.assertIn('hydrogeology', ids(e))
        self.assertIn('hypotheses', ids(e))
        self.assertIn('nrega', ids(o))
        self.assertIn('underserved', ids(o))
        self.assertNotIn('field_tasks', ids(o))
        def hints(d):
            out = []
            for c in d['chapters']:
                for st in (c.get('stats') or []) + [x for p in c.get('pathways') or [] for x in p.get('stats') or []]:
                    out.append(st.get('hint') or '')
            return out
        self.assertFalse(any('flagged' in h for h in hints(f)))     # no thresholds for the facilitator
        self.assertTrue(any('flagged' in h for h in hints(e)))
        self.assertTrue(any(c.get('asks') for c in f['chapters']))  # 'Ask the village' under stresses
        acts = next(c for c in f['chapters'] if c['id'] == 'actions')
        self.assertTrue(any('supply' in g['title'] for g in acts.get('groups') or []))
        ws = next((c for c in e['chapters'] if c['id'] == 'agriculture.water_security'), None)
        if ws:
            self.assertIn('causal pathways', (ws.get('prose') or '').lower())
        pm = [m for c in e['chapters'] for p in (c.get('pathways') or [{'maps': c.get('maps')}])
              for m in (p.get('maps') or []) if m.get('patches')]
        self.assertTrue(pm and all(m['patches'] == 3 and m['frame'] != 'tehsil' for m in pm))  # recce patches
        html = self.s.report('mws', persona='facilitator', **args).to_html()
        self.assertIn('content="only light"', html)                                        # always light
        nr = next(c for c in o['chapters'] if c['id'] == 'nrega')
        self.assertEqual(nr['table']['columns'][0], 'Category')
        self.assertIn('nrega_assets', nr['maps'][0]['layers'])
        self.assertIn('PointSymbolizer', nr['maps'][0]['sld'])

    def test_mws_spec(self):
        page = self.s.report('mws', state='Jharkhand', district='Godda', tehsil='Basantrai',
                             uid='12_313813', fetch=False)
        self.assertIsInstance(page, ReportResult)
        d = page.to_dict()
        self.assertEqual(d['kind'], 'mws')
        self.assertEqual(d['persona'], 'facilitator')
        self.assertTrue(d.get('intro_note'))
        ids = [c['id'] for c in d['chapters']]
        self.assertIn('intro', ids)
        self.assertIn('landscape', ids)
        self.assertIn('actions', ids)
        stresses = [c for c in d['chapters'] if c.get('kind') == 'stress']
        if len(stresses) > 4:
            self.assertTrue(any(c.get('collapsed') for c in stresses[4:]))
            self.assertFalse(stresses[0].get('collapsed'))
        ws = next((c for c in d['chapters'] if c['id'] == 'agriculture.water_security'), None)
        if ws:
            if ws.get('pathways'):
                layers = [(p.get('map') or {}).get('layer_id') for p in ws['pathways'] if (p.get('map') or {}).get('layer_id')]
                self.assertEqual(len(layers), len(set(layers)))  # groundwater vs drought, not the same map twice
        people = next((c for c in d['chapters'] if c['id'] == 'people'), None)
        vuln = next((c for c in d['chapters'] if c['id'] == 'socio_economic.vulnerability'), None)
        if vuln and vuln.get('villages_table'):
            self.assertTrue(vuln['villages_table'].get('rows'))
            self.assertTrue(people is None or not people.get('villages_table'))
        swb_maps = []
        for c in d['chapters']:
            if (c.get('map') or {}).get('layer_id') == 'swb':
                swb_maps.append(c['map'])
            for p in c.get('pathways') or []:
                if (p.get('map') or {}).get('layer_id') == 'swb':
                    swb_maps.append(p['map'])
                if (p.get('map') or {}).get('layer_id') == 'delta_g':
                    self.assertTrue((p['map'].get('sld') or '').startswith('<?xml'))
                    self.assertIn('Net2020_25', p['map']['sld'])
                    self.assertEqual(p['map'].get('frame'), 'tehsil')
                    self.assertTrue(p['map'].get('outline'))
                if (p.get('map') or {}).get('layer_id') == 'lulc_swb':
                    self.assertIn('LULC', p['map']['layers'])
                    self.assertIn('surface_waterbodies', p['map']['layers'])
                    self.assertEqual(p['map'].get('frame') or 'unit', 'unit')
                if (p.get('map') or {}).get('layer_id') in ('lulc_water', 'lulc_single_kharif', 'lulc_rabi'):
                    self.assertIn('ColorMap', p['map'].get('sld') or '')
                    self.assertEqual(p['map'].get('frame') or 'unit', 'unit')
        for m in swb_maps:
            self.assertFalse((m.get('cql') or '').startswith("wb_id='12_"))
        self.assertTrue(d.get('maps_optional'))
        wms = [c.get('map') for c in d['chapters'] if (c.get('map') or {}).get('kind') == 'wms']
        if wms:
            self.assertIn(':8443', wms[0]['wms'])
            self.assertNotIn('api_key', str(wms[0]).lower())
        h = page.to_html()
        self.assertIn(d['title'], h)
        self.assertIn('SEFTReport.render', h)
        if any(c.get('collapsed') for c in d['chapters']):
            self.assertIn('See more:', h)

    def test_answers_rebuild(self):
        a = self.s.report('mws', state='Jharkhand', district='Godda', tehsil='Basantrai',
                          uid='12_313813', fetch=False)
        b = self.s.report('mws', state='Jharkhand', district='Godda', tehsil='Basantrai',
                          uid='12_313813', answers={'sys_irrigated_share': 'low'}, fetch=False)
        self.assertEqual(b.to_dict()['answers_applied'].get('sys_irrigated_share'), 'low')
        self.assertNotEqual(a.to_dict()['answers_applied'], b.to_dict()['answers_applied'])

    def test_unknown_kind(self):
        with self.assertRaises(UnknownEntity):
            self.s.report('district', state='Jharkhand', district='Godda', fetch=False)

    def test_waterbody(self):
        from seft.util import raw_dir
        if not (raw_dir('Jharkhand', 'Godda', 'Basantrai') / 'swb_layers.json.gz').exists():
            self.skipTest('Godda waterbody layers not present')
        page = self.s.report('waterbody', state='Jharkhand', district='Godda',
                             uid='4327904', persona='officer', fetch=False)
        d = page.to_dict()
        self.assertEqual(d['kind'], 'waterbody')
        self.assertEqual(d['persona'], 'officer')
        self.assertTrue(d.get('intro_note'))
        holds = next(c for c in d['chapters'] if c['id'] == 'holds')
        self.assertTrue(holds.get('chart'))
        self.assertFalse(holds.get('map'))
        working = next((c for c in d['chapters'] if c['id'] == 'working'), None)
        if working and working.get('map'):
            self.assertEqual(working['map'].get('layer_id'), 'lulc')
            self.assertNotIn('surface_waterbodies', working['map'].get('layers') or '')
            self.assertNotEqual(working['map'].get('layer_id'), 'zoi')
            self.assertNotEqual(working['map'].get('layer_id'), 'swb')


class EmbedTests(unittest.TestCase):
    def test_embed_images(self):
        from core_seft.report import load_report_knowledge, _wms_map, embed_images, map_frame, html
        pack = load_report_knowledge(REPO / 'knowledge')
        mask = {'type': 'Feature', 'properties': {'kind': 'mws'},
                'geometry': {'type': 'Polygon', 'coordinates': [[[87.13, 24.98], [87.17, 24.98], [87.17, 25.06], [87.13, 24.98]]]}}
        m = _wms_map(pack, 'irrigated_lowland', 'Godda', 'Basantrai', mask)
        spec = {'title': 't', 'chapters': [{'id': 'x', 'maps': [m]}]}
        urls = []

        def fake(url):
            urls.append(url)
            if 'terrain' in url and 'SLD_BODY' not in url:
                raise IOError('down')
            return b'\x89PNG fake'
        ok, bad = embed_images(spec, fetch=fake)
        # main + clip + overlay + context; the context fails and keeps its URL
        self.assertEqual((ok, bad), (3, 1))
        self.assertTrue(m['img'].startswith('data:image/png;base64,'))
        self.assertTrue(m['clip'][0]['img'].startswith('data:'))
        self.assertTrue(m['overlays'][0]['img'].startswith('data:'))
        self.assertNotIn('img', m['context'])
        bbox, w, h = map_frame(m)
        self.assertEqual(m['bbox'], bbox)
        self.assertEqual(m['size'], [w, h])
        # top view: ground metres per pixel equal on both axes
        import math
        k = math.cos(math.radians((bbox[1] + bbox[3]) / 2))
        self.assertAlmostEqual((bbox[2] - bbox[0]) * k / w, (bbox[3] - bbox[1]) / h, places=9)
        self.assertTrue(all(f'WIDTH={w}' in u and f'HEIGHT={h}' in u for u in urls))
        self.assertIn('"embedded": true', html(spec))


if __name__ == '__main__':
    unittest.main()
