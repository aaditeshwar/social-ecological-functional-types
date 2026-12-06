"""Store backends: JsonStore (today's files) and ParquetStore (rebuilds the same documents)."""
import gzip
import json
import os
from contextvars import ContextVar
from pathlib import Path

from ..geo import to_shape
from ..util import data_root, geom_path, load_json, raw_dir, slug
from . import schema as S
from .geo import wkb_to_geojson, wkb_to_shape

_store_kind = ContextVar('seft_store_kind', default=None)
_no_json = ContextVar('seft_no_json', default=False)
_DEFAULT_KIND = 'parquet'


def store_kind():
    k = _store_kind.get()
    if k:
        return k
    env = (os.environ.get('SEFT_STORE') or '').strip().lower()
    return env if env in ('json', 'parquet') else _DEFAULT_KIND


def set_store(kind):
    """'json' | 'parquet'. Returns a reset token for ContextVar."""
    if kind not in ('json', 'parquet'):
        raise ValueError("store must be 'json' or 'parquet'")
    return _store_kind.set(kind)


def get_store():
    return ParquetStore() if store_kind() == 'parquet' else JsonStore()


def set_no_json(on=True):
    return _no_json.set(bool(on))


def no_json():
    return bool(_no_json.get())


def _na(v):
    if v == 'NA' or v == '':
        return None
    return v


def _gz_json(p):
    with gzip.open(p, 'rt', encoding='utf-8') as f:
        return json.load(f)


def _fetched_of(doc):
    if not isinstance(doc, dict):
        return None
    f = doc.get('fetched')
    return str(f) if f else None


class JsonStore:
    """Read the per-tehsil JSON cache under data/raw/ and data/geo/."""

    def dataset(self, state, district, tehsil, name):
        p = raw_dir(state, district, tehsil)
        f = p / f'{name}.json'
        if f.exists():
            return load_json(f)
        canon = S.RENAMED.get(name)
        if canon:
            f = p / f'{canon}.json'
            if f.exists():
                return load_json(f)
        alt = next((n for n, o in S.RENAMED.items() if o == name), None)
        if alt:
            f = p / f'{alt}.json'
            if f.exists():
                return load_json(f)
        return None

    def mws_geometry(self, state, district, tehsil):
        block = self._block(state, district, tehsil) or {}
        out = {}
        for uid, enc in (block.get('mws') or {}).items():
            g = to_shape(enc) if isinstance(enc, str) else None
            if g is not None:
                out[uid] = g
        return out

    def village_geometry(self, state, district, tehsil):
        doc = self.village_outlines(state, district, tehsil) or {}
        out = {}
        for v in doc.get('villages') or []:
            vid = v.get('id')
            g = to_shape(v.get('geom')) if v.get('geom') else None
            if vid is not None and g is not None:
                out[int(vid)] = g
        return out

    def tehsil_geometry(self, state, district, tehsil):
        block = self._block(state, district, tehsil) or {}
        enc = block.get('teh')
        return to_shape(enc) if enc else None

    def waterbody_layers(self, state, district, tehsil):
        p = raw_dir(state, district, tehsil) / S.LAYERS_FILE
        if not p.exists():
            return None
        return _gz_json(p)

    def village_outlines(self, state, district, tehsil):
        p = raw_dir(state, district, tehsil) / S.VILLAGE_FILE
        if not p.exists():
            return None
        return _gz_json(p)

    def geometry_index(self):
        geo = {}
        for p in (data_root() / 'geo' / 'geometry_examples.json', geom_path()):
            if p.exists():
                geo.update(load_json(p))
        return geo

    def _block(self, state, district, tehsil):
        geo = self.geometry_index()
        from ..util import gs_slug
        return geo.get(f'{gs_slug(district)}/{gs_slug(tehsil)}')

    def tehsil_mtime(self, state, district, tehsil, part):
        d = raw_dir(state, district, tehsil)
        if not d.is_dir():
            return None
        skip = set(S.MWS_STAMP_SKIP if part == 'mws' else S.WB_STAMP_SKIP)
        fetched, files = [], []
        for p in d.iterdir():
            if not p.is_file() or p.name in skip:
                continue
            files.append(p)
            try:
                if p.name.endswith('.json'):
                    day = _fetched_of(load_json(p))
                elif p.name == S.LAYERS_FILE:
                    day = _fetched_of(_gz_json(p))
                else:
                    day = None
            except Exception:
                day = None
            if day:
                fetched.append(day)
        if fetched:
            return max(fetched)
        return int(max((p.stat().st_mtime for p in files), default=0)) if files else None

    def tehsils(self, state, district, part='mws', names=None):
        base = data_root() / 'raw' / slug(state) / slug(district)
        if not base.is_dir():
            return []
        label = {slug(n): n for n in (names or [])}
        out = []
        for p in sorted(base.iterdir()):
            if not p.is_dir():
                continue
            if not (p / 'lulc_vector.json').exists():
                continue
            if part != 'mws' and not (p / S.LAYERS_FILE).exists():
                continue
            t = label.get(p.name)
            if t is None:
                try:
                    t = load_json(p / 'lulc_vector.json').get('tehsil') or p.name
                except Exception:
                    t = p.name
            out.append(t)
        return out


class ParquetStore:
    """Rebuild JSON documents from GeoParquet; fall back to JsonStore when a tehsil has no parquet yet."""

    def __init__(self):
        self._json = JsonStore()

    def _has_mws(self, state, district, tehsil):
        return S.parquet_path('mws', 'static', state, district, tehsil).exists()

    def _has_wb(self, state, district, tehsil):
        return S.parquet_path('waterbody', 'static', state, district, tehsil).exists()

    def dataset(self, state, district, tehsil, name):
        if not self._has_mws(state, district, tehsil) and not S.parquet_path(
                'village', 'static', state, district, tehsil).exists():
            return self._json.dataset(state, district, tehsil, name)
        from .write import read_dataset
        doc = read_dataset(state, district, tehsil, name)
        if doc is None:
            return self._json.dataset(state, district, tehsil, name)
        return doc

    def mws_geometry(self, state, district, tehsil):
        p = S.parquet_path('mws', 'static', state, district, tehsil)
        if not p.exists():
            return self._json.mws_geometry(state, district, tehsil)
        table = _read_table(p, columns=['mws_id', 'geometry'])
        out = {}
        for row in table.to_pylist():
            g = wkb_to_shape(row.get('geometry'))
            if row.get('mws_id') and g is not None:
                out[row['mws_id']] = g
        return out

    def village_geometry(self, state, district, tehsil):
        p = S.parquet_path('village', 'static', state, district, tehsil)
        if not p.exists():
            return self._json.village_geometry(state, district, tehsil)
        table = _read_table(p, columns=['village_id', 'geometry'])
        out = {}
        for row in table.to_pylist():
            g = wkb_to_shape(row.get('geometry'))
            vid = row.get('village_id')
            if vid is not None and g is not None:
                out[int(vid)] = g
        return out

    def tehsil_geometry(self, state, district, tehsil):
        p = S.parquet_path('tehsil', 'static', state, district, tehsil)
        if not p.exists():
            return self._json.tehsil_geometry(state, district, tehsil)
        table = _read_table(p, columns=['geometry'])
        rows = table.to_pylist()
        return wkb_to_shape(rows[0].get('geometry')) if rows else None

    def waterbody_layers(self, state, district, tehsil):
        if not self._has_wb(state, district, tehsil):
            return self._json.waterbody_layers(state, district, tehsil)
        from .write import read_waterbodies
        return read_waterbodies(state, district, tehsil)

    def village_outlines(self, state, district, tehsil):
        p = S.parquet_path('village', 'static', state, district, tehsil)
        if not p.exists():
            return self._json.village_outlines(state, district, tehsil)
        from .write import read_village_outlines
        return read_village_outlines(state, district, tehsil)

    def geometry_index(self):
        geo = self._json.geometry_index()
        # parquet fills tehsils that have no JSON overlay yet
        root = S.store_root() / 'tehsil' / 'static'
        if not root.is_dir():
            return geo
        from ..geo import encode_geom
        from ..util import gs_slug
        for state_dir in root.glob('state=*'):
            st = state_dir.name.split('=', 1)[1]
            for dist_dir in state_dir.glob('district=*'):
                ds = dist_dir.name.split('=', 1)[1]
                for f in dist_dir.glob('*.parquet'):
                    tslug = f.stem
                    key = f'{ds}/{tslug}'
                    if key in geo:
                        continue
                    try:
                        table = _read_table(f, columns=['district', 'tehsil', 'geometry', 'geom_encoded'])
                    except Exception:
                        continue
                    rows = table.to_pylist()
                    if not rows:
                        continue
                    r = rows[0]
                    enc = r.get('geom_encoded')
                    if not enc:
                        g = wkb_to_shape(r.get('geometry'))
                        enc = encode_geom(g) if g is not None else ''
                    mws = self.mws_geometry(st, r.get('district') or ds, r.get('tehsil') or tslug)
                    geo[key] = {
                        'mws': {u: encode_geom(g) for u, g in mws.items()},
                        'vill': {},
                        'teh': enc or '',
                    }
        return geo

    def tehsil_mtime(self, state, district, tehsil, part):
        p = S.parquet_path('tehsil', 'static', state, district, tehsil)
        if not p.exists():
            return self._json.tehsil_mtime(state, district, tehsil, part)
        rows = _read_table(p).to_pylist()
        if not rows:
            return self._json.tehsil_mtime(state, district, tehsil, part)
        r = rows[0]
        skip = S.MWS_STAMP_SKIP if part == 'mws' else S.WB_STAMP_SKIP
        fetched = []
        for k, v in r.items():
            if not k.endswith('__fetched') or v in (None, ''):
                continue
            ds = k[:-len('__fetched')]
            fname = ds + ('.json.gz' if ds in ('swb_layers', 'village_geometries') else '.json')
            if fname in skip or ds + '.json.gz' in skip:
                continue
            if part == 'mws' and ds in ('swb_layers', 'swb_response'):
                continue
            fetched.append(str(v))
        if fetched:
            return max(fetched)
        return self._json.tehsil_mtime(state, district, tehsil, part)

    def tehsils(self, state, district, part='mws', names=None):
        json_ts = self._json.tehsils(state, district, part, names)
        ddir = S.store_root() / 'mws' / 'static' / f'state={slug(state)}' / f'district={slug(district)}'
        if not ddir.is_dir():
            return json_ts
        label = {slug(n): n for n in (names or [])}
        seen = {slug(t): t for t in json_ts}
        for f in sorted(ddir.glob('*.parquet')):
            tslug = f.stem
            if tslug in seen:
                continue
            if part != 'mws' and not S.parquet_path('waterbody', 'static', state, district, tslug).exists():
                # tslug is already slugged; official name from the file
                try:
                    rows = _read_table(f, columns=['tehsil']).to_pylist()
                    tname = (rows[0].get('tehsil') if rows else None) or label.get(tslug) or tslug
                except Exception:
                    tname = label.get(tslug) or tslug
                if not S.parquet_path('waterbody', 'static', state, district, tname).exists() and not (
                        raw_dir(state, district, tname) / S.LAYERS_FILE).exists():
                    continue
            try:
                rows = _read_table(f, columns=['tehsil']).to_pylist()
                t = (rows[0].get('tehsil') if rows else None) or label.get(tslug) or tslug
            except Exception:
                t = label.get(tslug) or tslug
            seen[slug(t)] = t
        return [seen[k] for k in sorted(seen)]


def _read_table(path, columns=None):
    from . import pqio
    return pqio.read_table(path, columns=columns)
