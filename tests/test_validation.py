"""Validation questions (knowledge/validation.json, knowledge/waterbody/validation.json): record-only."""
import json, re, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = {'mws': ROOT / 'knowledge' / 'validation.json', 'village': ROOT / 'knowledge' / 'validation.json',
         'waterbody': ROOT / 'knowledge' / 'waterbody' / 'validation.json'}
PH = re.compile(r'\{([A-Za-z_][A-Za-z0-9_.]*)\}')


class Spec(unittest.TestCase):
    def test_files(self):
        V = {v['id'] for v in json.loads((ROOT / 'knowledge' / 'variables.json').read_text())['variables']}
        for sec, path in FILES.items():
            d = json.loads(path.read_text())
            qs = d[sec]
            self.assertTrue(qs, sec)
            ids = [q['id'] for q in qs]
            self.assertEqual(len(ids), len(set(ids)), sec)
            fields = set((d.get('entity_fields') or {}).get(sec) or {})
            for q in qs:
                self.assertIn(q['layer'], d['layers'][sec], q['id'])
                if q.get('repeat'):
                    self.assertIn(q['repeat'], d['repeats'], q['id'])
                opts = q['options'] if isinstance(q['options'], list) else d['answer_sets'][q['options']]
                self.assertTrue(all({'id', 'label'} <= set(o) and 'score' in o for o in opts), q['id'])
                for ph in PH.findall(q['text'] + (q.get('grades') or '')):
                    if ph.startswith('var.'):
                        self.assertIn(ph[4:], V, q['id'])
                    elif ph.startswith('item.'):
                        self.assertTrue(q.get('repeat'), q['id'])
                    else:
                        self.assertIn(ph, fields, q['id'])

    def test_build(self):
        from core_seft.validation import build
        spec = {'answer_sets': {'yn': [{'id': 'y', 'label': 'Yes', 'score': 1}]},
                'x': [{'id': 'a', 'layer': 'l', 'text': 'Is {item.label} real?', 'repeat': 'r', 'options': 'yn', 'grades': 'k:{item.id}'},
                      {'id': 'b', 'layer': 'l', 'text': 'About {missing}?', 'options': 'yn'},
                      {'id': 'c', 'layer': 'l', 'text': 'Only when wet', 'show_if': 'wet > 1', 'options': 'yn'}]}
        out = build(spec, 'x', {}, {}, {'r': [{'id': 's1', 'label': 'S1'}, {'id': 's2', 'label': None}]}, {'wet': 0})
        self.assertEqual([(q['id'], q['item'], q['text'], q['grades']) for q in out], [('a', 's1', 'Is S1 real?', 'k:s1')])

    def test_rank_and_band(self):
        from core_seft.validation import build
        spec = {'answer_sets': {'yn': [{'id': 'y', 'label': 'Yes', 'score': 1}]},
                'x': [{'id': 'miss', 'layer': 'l', 'text': 'Missing?', 'options': 'yn', 'rank': 'last'},
                      {'id': 'a', 'layer': 'l', 'text': '{item.id}', 'repeat': 'r', 'options': 'yn', 'rank': 'claim', 'top': 2},
                      {'id': 'b', 'layer': 'l', 'text': '{item.id}', 'repeat': 's', 'options': 'yn', 'rank': 'list'},
                      {'id': 'dom', 'layer': 'l', 'text': 'Dominant?', 'options': 'yn', 'rank': 'first'},
                      {'id': 'z', 'layer': 'm', 'text': 'Other layer', 'options': 'yn'}]}
        lists = {'r': [{'id': 'r1', '_score': 0.2}, {'id': 'r2', '_score': 0.9}, {'id': 'r3', '_score': 0.5}],
                 's': [{'id': 's1', '_score': 0, '_optional': True}, {'id': 's2', '_score': -1}]}
        out = build(spec, 'x', {}, {}, lists, {})
        self.assertEqual([(q['id'], q['item'], q['band'], q['rank']) for q in out],
                         [('dom', None, 'ask', 1), ('a', 'r2', 'ask', 2), ('a', 'r3', 'ask', 3), ('b', 's2', 'ask', 4),
                          ('a', 'r1', 'optional', 5), ('b', 's1', 'optional', 6), ('miss', None, 'ask', 7), ('z', None, 'ask', 1)])

    def test_not_in_knowledge_hash(self):
        from seft.computed import _UNSCORED
        self.assertIn('validation.json', _UNSCORED)


@unittest.skipUnless((ROOT / 'data' / 'computed' / 'atlas' / 'v_godda.json').exists(), 'example atlas not built')
class Analyse(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from core_seft import Session
        cls.s = Session(data_dir=ROOT / 'data', knowledge_dir=ROOT / 'knowledge', log=lambda *a, **k: None)

    def _check(self, r):
        self.assertTrue(r.validation)
        for q in r.validation:
            self.assertNotIn('{', q['text'])
            self.assertTrue(q['options'])
        self.assertIn('validation', r.to_dict())

    def test_mws(self):
        r = self.s.analyse('mws', state='Jharkhand', district='Godda', uid='12_333040', fetch=False)
        self._check(r)
        layers = {q['layer'] for q in r.validation}
        self.assertTrue({'data', 'system', 'stress', 'overall'} <= layers)
        shown = {o['id']: o for o in r.observed_stresses if o.get('status') == 'triggered' or o.get('positive')}
        st = [q for q in r.validation if q['id'] in ('val_stress_real', 'val_opp_real')]
        self.assertEqual({q['item'] for q in st}, set(shown))
        claims = [(shown[q['item']].get('intensity') or 0) * (shown[q['item']].get('posterior') or 0.5) for q in st]
        self.assertEqual(claims, sorted(claims, reverse=True))                       # biggest claims first
        for lay in {q['layer'] for q in r.validation}:
            qs = [q for q in r.validation if q['layer'] == lay]
            self.assertEqual([q['rank'] for q in qs], list(range(1, len(qs) + 1)))
        self.assertTrue(all(q['band'] in ('ask', 'optional') for q in r.validation))
        self.assertEqual(sum(1 for q in r.validation if q['id'] == 'val_scheme' and q['band'] == 'ask'), 5)

    def test_waterbody_desilted(self):
        r = self.s.analyse('waterbody', state='Maharashtra', district='Pune', uid='3229013', fetch=False)
        self._check(r)
        ids = {q['id'] for q in r.validation}
        self.assertIn('val_wb_desilted', ids)
        self.assertIn('val_fp_built', ids)

    def test_village(self):
        r = self.s.analyse('village', state='Jharkhand', district='Godda', uid=357091, fetch=False)
        self._check(r)
        self.assertIn('val_vl_relevance', {q['id'] for q in r.validation})
        self.assertNotIn('mapping', {q['layer'] for q in r.validation})


@unittest.skipUnless((ROOT / 'data' / 'computed' / 'atlas' / 'v_godda.json').exists(), 'example atlas not built')
class FieldSheet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import reportlab, matplotlib  # noqa: F401
        except ImportError:
            raise unittest.SkipTest('reportlab / matplotlib not installed')
        from core_seft import Session
        cls.s = Session(data_dir=ROOT / 'data', knowledge_dir=ROOT / 'knowledge', log=lambda *a, **k: None)

    def test_custom_fields(self):
        from core_seft.field_sheet import custom_fields, atlas_url
        self.assertEqual(custom_fields('{"row": 3.0, "waterbody_name": "Tank", "note": ""}'), [('Row', '3'), ('Waterbody name', 'Tank')])
        self.assertEqual(custom_fields([['Team', 'A']]), [('Team', 'A')])
        self.assertEqual(atlas_url('waterbody', 'Pune', 1, 'Bhor', 'https://x.org/seft/web/index.html?atlas=ws'),
                         'https://x.org/seft/web/index.html?atlas=wb&district=Pune&tehsil=Bhor&wb=1')

    def test_sheets(self):
        import tempfile, os
        with tempfile.TemporaryDirectory() as d:
            for kind, uid, st, dis, most in (('mws', '12_333040', 'Jharkhand', 'Godda', 2),
                                             ('waterbody', '3229013', 'Maharashtra', 'Pune', 1),
                                             ('village', 357091, 'Jharkhand', 'Godda', 1)):
                out = os.path.join(d, f'{kind}.pdf')
                r = self.s.fieldsheet(kind, state=st, district=dis, uid=uid, out=out, fetch=False)
                with open(out, 'rb') as fh:
                    self.assertTrue(fh.read(5) == b'%PDF-')
                self.assertLessEqual(r['pages'], most, kind)
                v = self.s.analyse(kind, state=st, district=dis, uid=uid, fetch=False).validation
                self.assertEqual(r['questions'], sum(1 for q in v if q['band'] == 'ask'))
                bare = self.s.fieldsheet(kind, state=st, district=dis, uid=uid, out=out, fetch=False, community=False)
                self.assertEqual(bare['community'], 0)
                self.assertEqual(r['pages'], bare['pages'])                  # must-ask questions never add a page
                self.assertLessEqual(r['community'], r['community_must_ask'])
