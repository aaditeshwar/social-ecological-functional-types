"""Locations of the modules: registering in one module registers, as coverage, in the modules it depends on."""
import json, sys, tempfile, unittest
from pathlib import Path
REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
import seft.util as U


class TestLocations(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()); self.old = U.ROOT; U.ROOT = self.tmp
        (self.tmp / 'config' / 'waterbody').mkdir(parents=True)
        (self.tmp / 'config' / 'locations.json').write_text(json.dumps({'districts': [
            {'state': 'S', 'district': 'P', 'tehsils': ['A', 'B'], 'roles': ['pools']}]}))

    def tearDown(self):
        U.ROOT = self.old

    def cfg(self, m):
        return json.loads(U.module_locations_path(m).read_text())

    def test_impact_cascades_to_waterbody_and_mws(self):
        U.register_locations('impact', {('S', 'P'): ['B', 'C'], ('S', 'Q'): ['X']}, 'test', log=lambda *a: None)
        imp = {d['district']: d for d in self.cfg('impact')['districts']}
        self.assertEqual(imp['P']['roles'], ['test'])
        wb = {d['district']: d for d in self.cfg('waterbody')['districts']}
        self.assertEqual(wb['Q']['roles'], ['coverage'])
        mws = {d['district']: d for d in self.cfg('mws')['districts']}
        self.assertEqual(mws['P']['tehsils'], ['A', 'B', 'C'])
        self.assertEqual(mws['P']['roles'], ['pools'])            # the pools district keeps its role
        self.assertEqual(mws['P']['coverage_tehsils'], ['C'])      # but C stays out of the sample
        self.assertEqual(mws['Q']['roles'], ['coverage'])
        cfg = self.cfg('mws')
        self.assertEqual(U.role_tehsils(cfg, 'pools'), {('S', 'P', 'A'), ('S', 'P', 'B')})
        self.assertIn(('S', 'P', 'C'), U.role_tehsils(cfg, 'coverage'))

    def test_sync_is_idempotent(self):
        U.register_locations('waterbody', {('S', 'Q'): ['X']}, 'coverage', log=lambda *a: None)
        self.assertEqual(U.sync_dependencies('waterbody', log=lambda *a: None), {'mws': 0})


class TestAddCommand(unittest.TestCase):
    """add / wb-add: coverage tehsils added to a pools or ground-truth district stay out of its sample."""
    def setUp(self):
        self.f = Path(tempfile.mkdtemp()) / 'loc.json'
        self.f.write_text(json.dumps({'districts': [{'state': 'S', 'district': 'P', 'tehsils': ['A', 'B'], 'roles': ['pools', 'groundtruth']}]}))

    def add(self, **kw):
        from argparse import Namespace
        import seft.cli as C
        args = dict(cmd='add', locations=str(self.f), state=None, district=None, tehsils=None, role=None, from_file=None)
        args.update(kw)
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()): C.cmd_add(Namespace(**args))
        return {d['district']: d for d in json.loads(self.f.read_text())['districts']}

    def test_coverage_into_pools_district(self):
        d = self.add(state='S', district='P', tehsils='B,C', role='coverage')['P']
        self.assertEqual(d['roles'], ['pools', 'groundtruth'])      # roles unchanged
        self.assertEqual(d['tehsils'], ['A', 'B', 'C'])
        self.assertEqual(d['coverage_tehsils'], ['C'])               # only the new tehsil, outside the sample
        self.assertEqual(U.role_tehsils(json.loads(self.f.read_text()), 'pools'), {('S', 'P', 'A'), ('S', 'P', 'B')})

    def test_new_district_is_coverage(self):
        d = self.add(state='S', district='Q', tehsils='X', role='coverage')['Q']
        self.assertEqual(d['roles'], ['coverage']); self.assertNotIn('coverage_tehsils', d)

    def test_pools_role_takes_tehsil_into_sample(self):
        self.add(state='S', district='P', tehsils='C', role='coverage')
        d = self.add(state='S', district='P', tehsils='C', role='pools')['P']
        self.assertNotIn('coverage_tehsils', d)

    def test_from_file(self):
        src = self.f.parent / 'src.json'
        src.write_text(json.dumps({'districts': [{'state': 'S', 'district': 'P', 'tehsils': ['C'], 'roles': ['coverage']},
                                                 {'state': 'S', 'district': 'R', 'tehsils': ['Y', 'Z'], 'roles': ['coverage']}]}))
        D = self.add(from_file=str(src))
        self.assertEqual(D['P']['coverage_tehsils'], ['C']); self.assertEqual(D['R']['tehsils'], ['Y', 'Z'])
        self.assertEqual(D['R']['roles'], ['coverage'])


if __name__ == '__main__':
    unittest.main()
