"""Compact document from Waterbody APIs v2 fixtures (20 Basantrai waterbodies plus one without geometry)."""
import gzip, json, unittest
from pathlib import Path

FIXT = Path(__file__).resolve().parent / 'fixtures' / 'wb_api'


def _load(name):
    with gzip.open(FIXT / name, 'rt', encoding='utf-8') as f:
        return json.load(f)


class CompactApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from seft.wb.api import compact_from_api, _records, _features
        data, wb, zoi = (_load('basantrai_data.json.gz'),
                         _load('basantrai_geom_waterbody.json.gz'),
                         _load('basantrai_geom_zoi.json.gz'))
        cls.doc = compact_from_api(_records(data), _features(wb, 'waterbody'), _features(zoi, 'zoi'),
                                   log=lambda *a, **k: None)
        cls.W = {str(w.get('UID')): w for w in cls.doc['waterbodies']}

    def test_document(self):
        d = self.doc
        self.assertEqual(d['source'], 'api-v2')
        self.assertEqual(d['api_version'], 'v2')
        self.assertTrue(d['zoi_has_wb_id'])
        self.assertEqual(len(d['waterbodies']), 21)
        self.assertEqual(len(d['zoi']), 21)
        w = next(x for x in d['waterbodies'] if x.get('geom'))
        self.assertTrue(w.get('years'))
        self.assertEqual(len(w['years']), len(w['area']))
        self.assertIn('k', w)
        self.assertEqual(w['geom']['type'], 'Polygon')
        self.assertEqual(len(w['centroid']), 2)
        self.assertEqual(len(w['bbox']), 4)

    def test_na_dropped(self):
        for w in self.doc['waterbodies']:
            self.assertNotIn('empty_census', w)
            self.assertNotIn('blank', w)
            self.assertNotEqual(w.get('census_id'), 'NA')

    def test_zoi_by_wb_id(self):
        zid = {str(z['wb_id']) for z in self.doc['zoi']}
        for w in self.doc['waterbodies']:
            self.assertIn(str(w['UID']), zid)
            z = next(z for z in self.doc['zoi'] if str(z['wb_id']) == str(w['UID']))
            self.assertEqual(z['UID'], z['wb_id'])
            self.assertIsNotNone(z.get('zoi'))
            self.assertNotIn('bbox', z)
            self.assertNotIn('census_id', z)

    def test_unused_attrs_dropped(self):
        from seft.wb.keep import WB_JSON_ATTRS, WB_JSON_SERIES, WB_JSON_GEO, ZOI_JSON_ATTRS, ZOI_JSON_SERIES
        allowed_w = set(WB_JSON_ATTRS + WB_JSON_SERIES + WB_JSON_GEO)
        allowed_z = set(ZOI_JSON_ATTRS + ZOI_JSON_SERIES) | {'total_cropable_area_ever_hydroyear'}
        for w in self.doc['waterbodies']:
            extra = set(w) - allowed_w
            self.assertFalse(extra, extra)
        for z in self.doc['zoi']:
            extra = set(z) - allowed_z
            self.assertFalse(extra, extra)

    def test_cropable_ever(self):
        from seft.wb.layers import cropable_ever
        z = next(z for z in self.doc['zoi'] if z.get('total_cropable_area_ever_hydroyear') is not None)
        self.assertEqual(cropable_ever(z), z['total_cropable_area_ever_hydroyear'])

    def test_no_geom_keeps_bbox(self):
        w = self.W['NOGEOM-TEST']
        self.assertIsNone(w['geom'])
        self.assertIsNotNone(w['bbox'])
        self.assertIsNotNone(w['centroid'])
        self.assertNotIn('census_id', w)

    def test_build_zoi_by_id(self):
        from seft.util import knowledge_dir, load_json
        from seft.wb.build import match_zoi, merge_fragments, merged_record
        types = load_json(knowledge_dir() / 'waterbody' / 'types.json')
        W = [w for w in self.doc['waterbodies'] if w.get('bbox')]
        bodies = [merged_record([W[i] for i in g]) for g in merge_fragments(W)]
        bodies = [b for b in bodies if b['area_ha'] >= types['min_area_ha']]
        zs = match_zoi(bodies, self.doc['zoi'], self.doc['zoi_has_wb_id'])
        self.assertEqual(zs['location'], 0)
        self.assertEqual(zs['wb_id'] + zs['none'], len(bodies))
        self.assertEqual(zs['wb_id'], len(bodies))
