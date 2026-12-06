"""Whether a tehsil's cache is present, without assuming per-dataset JSON files."""
from ..util import load_json, raw_dir
from . import schema as S
from .read import _read_table


def _trow(state, district, tehsil):
    p = S.parquet_path('tehsil', 'static', state, district, tehsil)
    if not p.exists():
        return None
    rows = _read_table(p).to_pylist()
    return rows[0] if rows else None


def has_mws(state, district, tehsil):
    """True when MWS datasets are cached. A geometry-only parquet left by a layers
    after_fetch (JSON already dropped) does not count — analyse would skip every uid."""
    trow = _trow(state, district, tehsil)
    if trow and trow.get('lulc_vector__present'):
        return True
    return (raw_dir(state, district, tehsil) / 'lulc_vector.json').exists()


def has_waterbodies(state, district, tehsil):
    if S.parquet_path('waterbody', 'static', state, district, tehsil).exists():
        return True
    return (raw_dir(state, district, tehsil) / S.LAYERS_FILE).exists()


def has_village_outlines(state, district, tehsil):
    trow = _trow(state, district, tehsil)
    if trow and trow.get('village_geometries__present'):
        return True
    return (raw_dir(state, district, tehsil) / S.VILLAGE_FILE).exists()


def dataset_present(state, district, tehsil, name):
    trow = _trow(state, district, tehsil)
    if trow and trow.get(f'{name}__present'):
        return True
    return (raw_dir(state, district, tehsil) / f'{name}.json').exists()


def dataset_complete(state, district, tehsil, name):
    """True when this dataset is cached and marked complete (parquet stamp, else JSON file)."""
    trow = _trow(state, district, tehsil)
    if trow and trow.get(f'{name}__present'):
        return bool(trow.get(f'{name}__complete'))
    p = raw_dir(state, district, tehsil) / f'{name}.json'
    if p.exists():
        try:
            return bool(load_json(p).get('complete'))
        except Exception:
            return False
    return False


def dataset_status(state, district, tehsil, name):
    """'missing' | 'ok:n' | 'incomplete:n[/expected]' for audit."""
    trow = _trow(state, district, tehsil)
    if trow and trow.get(f'{name}__present'):
        n = trow.get(f'{name}__n_rows')
        exp = trow.get(f'{name}__expected_mws')
        complete = trow.get(f'{name}__complete')
        tag = 'ok' if complete else 'incomplete'
        extra = f':{n}' if n is not None else ''
        if not complete and exp:
            extra += f'/{exp}'
        return tag + extra
    p = raw_dir(state, district, tehsil) / f'{name}.json'
    if not p.exists():
        return 'missing'
    o = load_json(p)
    st = ('ok' if o.get('complete') else 'incomplete') + f":{o.get('n_rows')}"
    if o.get('expected_mws') and not o.get('complete'):
        st += f"/{o['expected_mws']}"
    return st


def mws_has_uid(state, district, tehsil, uid):
    want = str(uid)
    p = S.parquet_path('mws', 'static', state, district, tehsil)
    if p.exists():
        for r in _read_table(p, columns=['mws_id']).to_pylist():
            if str(r.get('mws_id')) == want:
                return True
        return False
    f = raw_dir(state, district, tehsil) / 'lulc_vector.json'
    if not f.exists():
        return False
    for r in load_json(f).get('rows') or []:
        u = r.get('uid') or r.get('UID') or (r.get('metadata') or {}).get('uid')
        if str(u) == want:
            return True
    return False


def waterbody_has_uid(state, district, tehsil, uid):
    want = str(uid)
    p = S.parquet_path('waterbody', 'static', state, district, tehsil)
    if p.exists():
        for r in _read_table(p, columns=['wb_id']).to_pylist():
            if str(r.get('wb_id')) == want:
                return True
        return False
    from .read import JsonStore
    doc = JsonStore().waterbody_layers(state, district, tehsil)
    if not doc:
        return False
    for w in doc.get('waterbodies') or []:
        if str(w.get('UID') or w.get('wb_id')) == want:
            return True
    return False
