"""GeoParquet raw cache: JSON -> parquet -> documents, metadata, stamps, fallback."""
import json, shutil, tempfile, unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def _migrated_root():
    """Temp data root holding Basantrai's tracked raw JSON and a parquet store built from it.

    The committed example parquets come from a later fetch than the committed JSON,
    so the JSON->parquet round trip is checked on a fresh conversion, not on data/store."""
    from seft.util import set_data_root
    from seft.store.cmd import _one_migrate
    tmp = Path(tempfile.mkdtemp(prefix='seft-store-'))
    src = REPO / 'data'
    shutil.copytree(src / 'raw' / 'jharkhand' / 'godda' / 'basantrai', tmp / 'raw' / 'jharkhand' / 'godda' / 'basantrai')
    shutil.copytree(src / 'geo', tmp / 'geo')
    for f in ('locations.json',):
        if (src / f).exists():
            shutil.copy(src / f, tmp / f)
    tok = set_data_root(tmp)
    from seft.store.read import _store_kind
    kt = _store_kind.set(_store_kind.get())
    _one_migrate(('Jharkhand', 'Godda', 'Basantrai'))
    _store_kind.reset(kt)
    return tmp, tok


class StoreRoundTripFresh(unittest.TestCase):
    """JSON and parquet compared on one conversion of the tracked JSON."""
    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.tok = _migrated_root()

    @classmethod
    def tearDownClass(cls):
        from seft.util import _data_root
        _data_root.reset(cls.tok)
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_json_to_parquet_documents(self):
        from seft.store import JsonStore, ParquetStore
        from seft.store import schema as S
        from seft.store.cmd import _eq
        js, ps = JsonStore(), ParquetStore()
        s, d, t = 'Jharkhand', 'Godda', 'Basantrai'
        names = list(S.ANNUAL_MWS) + list(S.SUBANNUAL_MWS) + list(S.STATIC_MWS) + list(S.ITEM_MWS) + list(S.VILLAGE) + [S.LINKS]
        for name in names:
            a, b = js.dataset(s, d, t, name), ps.dataset(s, d, t, name)
            diffs = list(_eq(a, b, name))
            self.assertEqual(diffs, [], diffs[:5])
        wa, wb = js.waterbody_layers(s, d, t), ps.waterbody_layers(s, d, t)
        self.assertIsNotNone(wa)
        self.assertEqual(len(wa.get('waterbodies') or []), len(wb.get('waterbodies') or []))
        self.assertEqual(wa.get('fetched'), wb.get('fetched'))


    def test_stamps_unchanged_by_backend(self):
        from seft.store import JsonStore, ParquetStore
        js, ps = JsonStore(), ParquetStore()
        for part in ('mws', 'waterbody'):
            a = js.tehsil_mtime('Jharkhand', 'Godda', 'Basantrai', part)
            b = ps.tehsil_mtime('Jharkhand', 'Godda', 'Basantrai', part)
            self.assertEqual(a, b)
            self.assertTrue(a)



class StoreRoundTrip(unittest.TestCase):
    def test_geoparquet_metadata(self):
        from seft.store import schema as S
        from seft.store.pqio import read_schema
        p = S.parquet_path('mws', 'static', 'Jharkhand', 'Godda', 'Basantrai')
        self.assertTrue(p.exists())
        meta = read_schema(p).metadata or {}
        raw = meta.get(b'geo')
        self.assertTrue(raw, 'GeoParquet geo metadata missing')
        geo = json.loads(raw)
        self.assertEqual(geo['version'], '1.1.0')
        self.assertEqual(geo['primary_column'], 'geometry')
        col = geo['columns']['geometry']
        self.assertEqual(col['encoding'], 'WKB')
        self.assertIn('Polygon', col.get('geometry_types') or [])
        self.assertEqual(col.get('covering', {}).get('bbox', {}).get('xmin'), ['bbox', 'xmin'])
        self.assertEqual(len(col.get('bbox') or []), 4)

    def test_parquet_marks_complete(self):
        from seft.store.presence import dataset_complete, has_mws, has_waterbodies
        s, d, t = 'Jharkhand', 'Godda', 'Basantrai'
        self.assertTrue(has_mws(s, d, t))
        self.assertTrue(has_waterbodies(s, d, t))
        self.assertTrue(dataset_complete(s, d, t, 'lulc_vector'))

    def test_columnar_matches_documents(self):
        import numpy as np
        from seft.load import load_tehsil_bio, _load_tehsil_bio_docs, load_tehsil_villages, _load_tehsil_villages_docs
        s, d, t = 'Jharkhand', 'Godda', 'Basantrai'
        a, b = load_tehsil_bio(s, d, t), _load_tehsil_bio_docs(s, d, t)
        self.assertEqual(set(a), set(b))
        uid = next(iter(a))
        self.assertEqual(a[uid]['area'], b[uid]['area'])
        for rec_a, rec_b in ((a[uid], b[uid]),):
            for alias in ('lulc', 'hydro', 'ci', 'swb', 'nrega', 'terrain'):
                for k, v in rec_b[alias].items():
                    va = rec_a[alias].get(k)
                    if isinstance(v, np.ndarray) or isinstance(va, np.ndarray):
                        np.testing.assert_allclose(np.asarray(va, dtype=float), np.asarray(v, dtype=float),
                                                   equal_nan=True, err_msg=f'{alias}.{k}')
                    else:
                        self.assertEqual(va, v, f'{alias}.{k}')
        pa, va = load_tehsil_villages(s, d, t)
        pb, vb = _load_tehsil_villages_docs(s, d, t)
        self.assertEqual(sorted(pa), sorted(pb))
        self.assertEqual(set(va), set(vb))

    def test_waterbody_static_columns(self):
        from seft.store import schema as S
        from seft.store.pqio import read_schema
        from seft.wb.keep import WB_STATIC_PARQUET_COLUMNS
        p = S.parquet_path('waterbody', 'static', 'Jharkhand', 'Godda', 'Basantrai')
        names = set(read_schema(p).names)
        extra = names - set(WB_STATIC_PARQUET_COLUMNS)
        missing = set(WB_STATIC_PARQUET_COLUMNS) - names
        self.assertFalse(extra, extra)
        self.assertFalse(missing, missing)

    def test_shared_mws_kept(self):
        from seft.store import schema as S
        from seft.store.pqio import read_table
        def ids(tehsil):
            p = S.parquet_path('mws', 'static', 'Jharkhand', 'Godda', tehsil)
            return {r['mws_id'] for r in read_table(p, columns=['mws_id']).to_pylist()}
        a, b = ids('Basantrai'), ids('Mahagama')
        shared = a & b
        self.assertTrue(shared, 'example tehsils should share MWS rows')
        self.assertTrue(shared <= a and shared <= b)

    def test_missing_dataset_none(self):
        from seft.store import JsonStore, ParquetStore
        js, ps = JsonStore(), ParquetStore()
        self.assertIsNone(js.dataset('Jharkhand', 'Godda', 'Basantrai', 'no_such_dataset'))
        self.assertIsNone(ps.dataset('Jharkhand', 'Godda', 'Basantrai', 'no_such_dataset'))

    def test_json_fallback_without_parquet(self):
        from seft.util import set_data_root
        from seft.store import ParquetStore, set_store
        src = REPO / 'data' / 'raw' / 'jharkhand' / 'godda' / 'basantrai'
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            dest = d / 'raw' / 'jharkhand' / 'godda' / 'basantrai'
            shutil.copytree(src, dest)
            tok = set_data_root(d)
            store_tok = set_store('parquet')
            try:
                ps = ParquetStore()
                doc = ps.dataset('Jharkhand', 'Godda', 'Basantrai', 'lulc_vector')
                self.assertTrue(doc and doc.get('rows'))
                self.assertEqual(doc.get('tehsil'), 'Basantrai')
            finally:
                set_store('parquet')
                set_data_root(None)


class StoreWrite(unittest.TestCase):
    def test_after_fetch_layers_keeps_mws_parquet(self):
        """Parquet-only fetch drops dataset JSON; a later waterbody after_fetch must not
        rebuild MWS tables from geometry alone (UnknownEntity on analyse/report)."""
        from seft.util import set_data_root
        from seft.store import schema as S
        from seft.store.presence import dataset_complete
        from seft.store.pqio import read_table
        from seft.store.read import set_no_json, set_store
        from seft.store.write import after_fetch
        s, d, t = 'Jharkhand', 'Godda', 'Basantrai'
        uid = '12_313813'
        src_geo = REPO / 'data' / 'geo' / 'geometry_examples.json'
        layers = REPO / 'data' / 'raw' / 'jharkhand' / 'godda' / 'basantrai' / 'swb_layers.json.gz'
        store_src = REPO / 'data' / 'store'
        if not list(store_src.glob('**/basantrai.parquet')) or not layers.exists():
            self.skipTest('example store or swb_layers missing')
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            for p in store_src.glob('**/basantrai.parquet'):
                dest = tmp / 'store' / p.relative_to(store_src)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(p, dest)
            (tmp / 'geo').mkdir()
            shutil.copy(src_geo, tmp / 'geo' / 'geometry_examples.json')
            raw = tmp / 'raw' / 'jharkhand' / 'godda' / 'basantrai'
            raw.mkdir(parents=True)
            shutil.copy(layers, raw / 'swb_layers.json.gz')
            set_data_root(tmp)
            set_store('parquet')
            set_no_json(True)
            try:
                before = {str(r['mws_id']): r.get('lulc__area') or r.get('area_ha')
                          for r in read_table(S.parquet_path('mws', 'static', s, d, t)).to_pylist()}
                self.assertTrue(before.get(uid), f'{uid} missing from example parquet')
                after_fetch(s, d, t)
                got = {str(r['mws_id']): r.get('lulc__area') or r.get('area_ha')
                       for r in read_table(S.parquet_path('mws', 'static', s, d, t)).to_pylist()}
                self.assertEqual(got.get(uid), before[uid])
                self.assertTrue(dataset_complete(s, d, t, 'lulc_vector'))
                self.assertTrue(S.parquet_path('waterbody', 'static', s, d, t).exists())
            finally:
                set_no_json(False)
                set_store('parquet')
                set_data_root(None)

    def test_write_tehsil_round_trip(self):
        from seft.util import set_data_root
        from seft.store.write import write_tehsil
        from seft.store import JsonStore, ParquetStore, set_store
        from seft.store.cmd import _eq
        src = REPO / 'data' / 'raw' / 'jharkhand' / 'godda' / 'basantrai'
        geo_src = REPO / 'data' / 'geo' / 'geometry_examples.json'
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            shutil.copytree(src, d / 'raw' / 'jharkhand' / 'godda' / 'basantrai')
            (d / 'geo').mkdir()
            shutil.copy(geo_src, d / 'geo' / 'geometry_examples.json')
            set_data_root(d)
            set_store('json')
            try:
                write_tehsil('Jharkhand', 'Godda', 'Basantrai')
                js, ps = JsonStore(), ParquetStore()
                a = js.dataset('Jharkhand', 'Godda', 'Basantrai', 'lulc_vector')
                b = ps.dataset('Jharkhand', 'Godda', 'Basantrai', 'lulc_vector')
                self.assertEqual(list(_eq(a, b, 'lulc_vector')), [])
                self.assertTrue(ps.mws_geometry('Jharkhand', 'Godda', 'Basantrai'))
            finally:
                set_store('parquet')
                set_data_root(None)


if __name__ == '__main__':
    unittest.main()
