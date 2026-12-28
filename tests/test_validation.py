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
        shown = {o['id'] for o in r.observed_stresses if o.get('status') == 'triggered' or o.get('positive')}
        self.assertEqual({q['item'] for q in r.validation if q['id'] in ('val_stress_real', 'val_opp_real')}, shown)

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
