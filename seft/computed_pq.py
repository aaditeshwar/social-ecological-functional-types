"""Parquet encoding of scored MWS and waterbody results (seft.computed).

`mws.parquet` / `waterbody.parquet` hold one row per entity: typed stress / pathway / signal (or rule)
columns for maps and lists, plus a `record` column with the exact `_enc` JSON of the Python object.
Villages, clusters and pipeline meta stay in `mws_meta.json.gz`. Atlas bundles stay JSON.
"""
import json
from pathlib import Path

from .util import slug


def parquet_path(state, district, part, root=None):
    from .computed import district_dir
    d = district_dir(state, district) if root is None else Path(root) / slug(state) / slug(district)
    return d / f'{part}.parquet'


def meta_path(state, district, part, root=None):
    from .computed import district_dir
    d = district_dir(state, district) if root is None else Path(root) / slug(state) / slug(district)
    return d / f'{part}_meta.json.gz'


def is_parquet(state, district, part):
    return parquet_path(state, district, part).exists()


def mws_payload(value):
    """(recs, villages, clusters, meta) when value is a district MWS result, else None."""
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        return None
    recs, vill, cl, meta = value
    if not isinstance(recs, list) or not isinstance(vill, dict) or not isinstance(cl, dict):
        return None
    return recs, vill, cl, meta


def wb_payload(value):
    """List of waterbody dicts when value is a district waterbody result, else None."""
    if not isinstance(value, list):
        return None
    if value and not (isinstance(value[0], dict) and ('wb_id' in value[0] or 'UID' in value[0])):
        return None
    return value


def _f(x):
    if x is None or isinstance(x, bool):
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    if v != v:
        return None
    return v


def _on(x):
    if x is None:
        return None
    if isinstance(x, bool):
        return x
    return bool(x)


def _record_json(obj):
    from .computed import _enc
    return json.dumps(_enc(obj), separators=(',', ':'), ensure_ascii=False, allow_nan=False)


def _decode_record(s):
    from .computed import _hook
    if not s:
        return None
    return json.loads(s, object_hook=_hook)


def _flat_mws(rec):
    row = {
        'uid': str(rec.get('uid', '')),
        'tehsil': rec.get('tehsil'),
        'tehsils': json.dumps(list(rec.get('tehsils') or []), separators=(',', ':')),
        'area_ha': _f(rec.get('area')),
        'n_villages': None if rec.get('n_villages') is None else int(rec.get('n_villages')),
        'record': _record_json(rec),
    }
    for sid, res in (rec.get('stress') or {}).items():
        if not isinstance(res, dict):
            continue
        row[f'stress__{sid}__status'] = res.get('status')
        row[f'stress__{sid}__intensity'] = _f(res.get('intensity'))
        row[f'stress__{sid}__posterior'] = _f(res.get('posterior'))
        row[f'stress__{sid}__band'] = res.get('band')
    for pid, res in (rec.get('pathways') or {}).items():
        if not isinstance(res, dict):
            continue
        row[f'pw__{pid}__status'] = res.get('status')
        row[f'pw__{pid}__intensity'] = _f(res.get('intensity'))
        row[f'pw__{pid}__posterior'] = _f(res.get('posterior'))
        row[f'pw__{pid}__band'] = res.get('band')
    for sid, res in (rec.get('signals') or {}).items():
        if not isinstance(res, dict):
            continue
        row[f'sig__{sid}__on'] = _on(res.get('on'))
        row[f'sig__{sid}__grade'] = _f(res.get('grade'))
    return row


def _flat_wb(b):
    row = {
        'wb_id': str(b.get('wb_id', b.get('UID', ''))),
        'tehsil': b.get('tehsil'),
        'type': b.get('type'),
        'status': b.get('status'),
        'area_ha': _f(b.get('area_ha')),
        'home_mws': None if b.get('home_mws') is None else str(b.get('home_mws')),
        'record': _record_json(b),
    }
    for rid, res in (b.get('rules') or {}).items():
        if not isinstance(res, dict):
            continue
        row[f'rule__{rid}__status'] = res.get('status')
        row[f'rule__{rid}__intensity'] = _f(res.get('intensity'))
        row[f'rule__{rid}__posterior'] = _f(res.get('post', res.get('posterior')))
        row[f'rule__{rid}__band'] = res.get('band')
    return row


def _empty_table(part):
    import pyarrow as pa
    if part == 'waterbody':
        names = ['wb_id', 'tehsil', 'type', 'status', 'area_ha', 'home_mws', 'record']
        types = [pa.string(), pa.string(), pa.string(), pa.string(), pa.float64(), pa.string(), pa.string()]
    else:
        names = ['uid', 'tehsil', 'tehsils', 'area_ha', 'n_villages', 'record']
        types = [pa.string(), pa.string(), pa.string(), pa.float64(), pa.int64(), pa.string()]
    return pa.table({n: pa.array([], type=t) for n, t in zip(names, types)})


def _write_rows(path, rows, part):
    import pyarrow as pa
    from .store import pqio
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        table = _empty_table(part)
    else:
        keys, seen = [], set()
        for r in rows:
            for k in r:
                if k not in seen:
                    seen.add(k)
                    keys.append(k)
        table = pa.Table.from_pylist([{k: r.get(k) for k in keys} for r in rows])
    pqio.write_table(table, path)
    return path


def write_value(state, district, part, value, stamp):
    """Write parquet + meta when value has the district result shape. Returns the parquet path, or None."""
    from .computed import dump
    if part == 'mws':
        payload = mws_payload(value)
        if payload is None:
            return None
        recs, vill, cl, meta = payload
        p = parquet_path(state, district, part)
        _write_rows(p, [_flat_mws(r) for r in recs], part)
        dump({'stamp': stamp, 'villages': vill, 'clusters': cl, 'meta': meta}, meta_path(state, district, part))
        return p
    if part == 'waterbody':
        payload = wb_payload(value)
        if payload is None:
            return None
        p = parquet_path(state, district, part)
        _write_rows(p, [_flat_wb(b) for b in payload], part)
        dump({'stamp': stamp}, meta_path(state, district, part))
        return p
    return None


def read_value(state, district, part):
    """Reconstruct the Python value written by write_value. None when the parquet is missing."""
    from .computed import load
    p = parquet_path(state, district, part)
    if not p.exists():
        return None
    from .store import pqio
    table = pqio.read_table(p, columns=['record'])
    recs = [_decode_record(s) for s in table.column('record').to_pylist()]
    mp = meta_path(state, district, part)
    extra = load(mp) if mp.exists() else {}
    if part == 'mws':
        return [recs, extra.get('villages') or {}, extra.get('clusters') or {}, extra.get('meta')]
    return recs


def meta_stamp(state, district, part):
    from .computed import load
    mp = meta_path(state, district, part)
    if not mp.exists():
        return None
    try:
        return load(mp).get('stamp')
    except Exception:
        return None


def _tehsils_of(row):
    raw = row.get('tehsils')
    if isinstance(raw, list):
        return [str(x) for x in raw]
    if isinstance(raw, str) and raw:
        try:
            v = json.loads(raw)
            if isinstance(v, list):
                return [str(x) for x in v]
        except ValueError:
            pass
    t = row.get('tehsil')
    return [t] if t else []


def _match_tehsil(row, part, tehsil):
    if part == 'waterbody':
        return row.get('tehsil') == tehsil
    return tehsil in _tehsils_of(row) or row.get('tehsil') == tehsil


def read_columns(state, district, part, columns=None, tehsil=None):
    """Rows as dicts from the parquet, optionally filtered to a tehsil. `record` is omitted unless asked."""
    p = parquet_path(state, district, part)
    if not p.exists():
        return None
    from .store import pqio
    names = list(pqio.read_schema(p).names)
    if columns is None:
        want = [c for c in names if c != 'record']
    else:
        extra = ['tehsil']
        if part == 'mws':
            extra.append('tehsils')
        want = [c for c in list(dict.fromkeys(list(columns) + extra)) if c in names]
    table = pqio.read_table(p, columns=want)
    rows = table.to_pylist()
    if tehsil is None:
        return rows
    return [r for r in rows if _match_tehsil(r, part, tehsil)]


def records_for_tehsil(state, district, part, tehsil, tehsils=None, kd=None):
    """Decoded records for one tehsil when the parquet is present and up to date; else None."""
    from .computed import stamp, saved_stamp, why_stale
    p = parquet_path(state, district, part)
    if not p.exists():
        return None
    if tehsils is not None:
        why = why_stale(saved_stamp(state, district, part), stamp(state, district, tehsils, part, kd))
        if why is not None:
            return None
    rows = read_columns(state, district, part, columns=['record', 'tehsil'] + (['tehsils'] if part == 'mws' else []),
                        tehsil=tehsil)
    if rows is None:
        return None
    return [_decode_record(r.get('record')) for r in rows if r.get('record')]
