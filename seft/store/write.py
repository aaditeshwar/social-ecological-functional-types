"""JSON cache -> GeoParquet, and reconstruction of the JSON documents from parquet."""
import gzip
import json
import os
from collections import defaultdict
from pathlib import Path

from ..geo import encode_geom, to_shape
from ..util import data_root, gs_slug, raw_dir
from . import schema as S
from .geo import (bbox_of, bbox_struct, geom_to_wkb, hilbert_index, wkb_to_geojson,
                  wkb_to_shape, with_geo_metadata)
from .read import JsonStore, _read_table

_UID = ('uid', 'UID', 'mws_uid', 'MWS_UID', 'mws_id')
_DOC_KEYS = {'dataset', 'state', 'district', 'tehsil', 'complete', 'n_rows', 'units',
             'rows', 'fetched', 'source', 'expected_mws'}
_ADMIN = ('state', 'district', 'tehsil')
_SECRET_KEYS = {'kml_url', 'email', 'contact_person', 'phone', 'mobile', 'contact_number',
                'contact_email', 'api_key'}


def _secrets(obj):
    if isinstance(obj, dict):
        return {k: _secrets(v) for k, v in obj.items() if k not in _SECRET_KEYS}
    if isinstance(obj, list):
        return [_secrets(v) for v in obj]
    return obj


def _clean(v):
    if v == 'NA' or v == '':
        return None
    if isinstance(v, dict):
        return {k: _clean(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_clean(x) for x in v]
    return v


def _json(v):
    if v is None:
        return None
    if isinstance(v, (dict, list)):
        return json.dumps(v, separators=(',', ':'), ensure_ascii=False)
    return v


def _unjson(v):
    # Only parse JSON objects. Arrays starting with '[' are left as strings so a
    # connectivity value of "[]" (the API's Python-repr empty list) does not become [].
    if not isinstance(v, str) or not v or v[0] != '{':
        return v
    try:
        return json.loads(v)
    except Exception:
        return v


def _uid(r):
    md = r.get('metadata')
    if isinstance(md, dict):
        for k in _UID:
            if md.get(k):
                return md[k]
    for k in _UID:
        if r.get(k):
            return r[k]
    return None


def _vid(r):
    for k in ('village_id', 'vill_id', 'censuscode2011', 'pc11_village_id', 'village_code',
              'vill_ID', 'Village_ID'):
        v = r.get(k)
        if v not in (None, ''):
            try:
                return int(float(v))
            except (TypeError, ValueError):
                pass
    return None


def _year(y):
    s = str(y)
    return int(s[:4])


def _meta(trow, name, doc):
    if not doc:
        return
    trow[f'{name}__present'] = True
    trow[f'{name}__fetched'] = doc.get('fetched')
    trow[f'{name}__complete'] = doc.get('complete')
    trow[f'{name}__n_rows'] = doc.get('n_rows')
    trow[f'{name}__source'] = doc.get('source')
    if doc.get('expected_mws') is not None:
        trow[f'{name}__expected_mws'] = doc['expected_mws']
    units = doc.get('units')
    if units not in (None, {}):
        trow[f'{name}__units'] = json.dumps(units, separators=(',', ':'), ensure_ascii=False)
    extra = {k: v for k, v in doc.items() if k not in _DOC_KEYS}
    extra = _secrets(extra)
    if extra:
        trow[f'{name}__extra'] = json.dumps(extra, separators=(',', ':'), ensure_ascii=False)
    rows = doc.get('rows') or []
    if rows:
        r0 = rows[0]
        if r0.get('metadata_units') is not None:
            trow[f'{name}__metadata_units'] = json.dumps(r0['metadata_units'], separators=(',', ':'), ensure_ascii=False)
        if r0.get('annual_units') is not None:
            trow[f'{name}__annual_units'] = json.dumps(r0['annual_units'], separators=(',', ':'), ensure_ascii=False)
        md0 = r0.get('metadata') if isinstance(r0.get('metadata'), dict) else {}
        if md0.get('mws_id') and not md0.get('uid'):
            trow[f'{name}__id_field'] = 'mws_id'
    keys = []
    for r in rows:
        u = _uid(r) if name not in S.VILLAGE else _vid(r)
        if u is not None:
            keys.append(u)
    if keys:
        trow[f'{name}__uids'] = json.dumps(keys, separators=(',', ':'), ensure_ascii=False)
    if rows and 'annual' in rows[0]:
        trow[f'{name}__form'] = 'annual'
        t0 = (rows[0].get('annual') or {}).get('time')
        if t0:
            trow[f'{name}__times'] = json.dumps([str(y) for y in t0], separators=(',', ':'))
    elif name in S.ITEM_MWS:
        trow[f'{name}__form'] = 'item'
        trow[f'{name}__rows'] = json.dumps(_secrets(rows), separators=(',', ':'), ensure_ascii=False)
    else:
        trow[f'{name}__form'] = 'flat'


def _envelope(state, district, tehsil, name, trow, rows):
    if not trow or not trow.get(f'{name}__present'):
        return None
    extra = {}
    raw = trow.get(f'{name}__extra')
    if raw:
        try:
            extra = json.loads(raw)
        except Exception:
            extra = {}
    units = trow.get(f'{name}__units')
    try:
        units = json.loads(units) if units else {}
    except Exception:
        units = {}
    o = {'dataset': name, 'state': state, 'district': district, 'tehsil': tehsil,
         'complete': trow.get(f'{name}__complete'),
         'n_rows': trow.get(f'{name}__n_rows') if trow.get(f'{name}__n_rows') is not None else len(rows),
         'units': units, 'rows': rows, 'fetched': trow.get(f'{name}__fetched'),
         'source': trow.get(f'{name}__source')}
    if trow.get(f'{name}__expected_mws') is not None:
        o['expected_mws'] = trow[f'{name}__expected_mws']
    o.update(extra)
    return o


def _admin(state, district, tehsil):
    return {'state': state, 'district': district, 'tehsil': tehsil}


def write_parquet(path, rows, geo=False, dict_cols=None):
    """Atomic zstd parquet write. `geo=True` adds GeoParquet metadata when a geometry column is present."""
    if not rows:
        return None
    import pyarrow as pa
    from . import pqio
    path = Path(path)
    keys, seen = [], set()
    for r in rows:
        for k in r:
            if k not in seen:
                seen.add(k); keys.append(k)
    aligned = [{k: r.get(k) for k in keys} for r in rows]
    for k in keys:      # a column with both booleans and numbers (seen in API v2 waterbody fields): booleans as 0/1
        kinds = {type(r[k]) for r in aligned if r[k] is not None}
        if bool in kinds and kinds & {int, float}:
            for r in aligned:
                if isinstance(r[k], bool):
                    r[k] = int(r[k])
    table = pa.Table.from_pylist(aligned)
    if geo and 'geometry' in table.column_names:
        bbs = []
        for r in rows:
            bb = r.get('bbox')
            if isinstance(bb, dict) and bb.get('xmin') is not None:
                bbs.append((bb['xmin'], bb['ymin'], bb['xmax'], bb['ymax']))
        bbox = None
        if bbs:
            bbox = [min(b[0] for b in bbs), min(b[1] for b in bbs),
                    max(b[2] for b in bbs), max(b[3] for b in bbs)]
        types = sorted({_geom_type(r.get('geometry')) for r in rows if r.get('geometry')} - {None}) or ['Polygon']
        table = with_geo_metadata(table, bbox, tuple(types))
    use_dict = True
    pqio.write_table(table, path, use_dictionary=use_dict)
    return path


def _geom_type(wkb):
    g = wkb_to_shape(wkb)
    return None if g is None else g.geom_type


def _sort_geo(rows):
    def key(r):
        h = r.pop('_hilbert', None)
        if h is not None:
            return h
        bb = r.get('bbox') or {}
        if isinstance(bb, dict) and bb.get('xmin') is not None:
            return hilbert_index((bb['xmin'] + bb['xmax']) / 2, (bb['ymin'] + bb['ymax']) / 2)
        return 0
    rows.sort(key=key)
    for r in rows:
        r.pop('_hilbert', None)
    return rows


def _seed_parquet(state, district, tehsil):
    """Existing parquet tables for this tehsil, so a later after_fetch (waterbody layers,
    village outlines, one-dataset back-fill) overlays JSON instead of wiping MWS rows."""
    tpath = S.parquet_path('tehsil', 'static', state, district, tehsil)
    trow = None
    if tpath.exists():
        rows = _read_table(tpath).to_pylist()
        trow = rows[0] if rows else None
    trow = {**(trow or {}), **_admin(state, district, tehsil)}

    mws_static = {}
    p = S.parquet_path('mws', 'static', state, district, tehsil)
    if p.exists():
        for r in _read_table(p).to_pylist():
            uid = r.get('mws_id')
            if uid:
                r['mws_id'] = str(uid)
                mws_static[str(uid)] = r

    annual_ix = {}
    p = S.parquet_path('mws', 'annual', state, district, tehsil)
    if p.exists():
        for r in _read_table(p).to_pylist():
            uid, y = r.get('mws_id'), r.get('year')
            if uid is not None and y is not None:
                annual_ix[(str(uid), int(y))] = r

    sub_ix = {}
    p = S.parquet_path('mws', 'sub-annual', state, district, tehsil)
    if p.exists():
        for r in _read_table(p).to_pylist():
            uid, y, season = r.get('mws_id'), r.get('year'), r.get('season')
            if uid is not None and y is not None and season:
                sub_ix[(str(uid), int(y), season)] = r

    vill_static = {}
    p = S.parquet_path('village', 'static', state, district, tehsil)
    if p.exists():
        for r in _read_table(p).to_pylist():
            vid = r.get('village_id')
            if vid is not None:
                vill_static[int(vid)] = r

    links = []
    p = S.parquet_path('links', 'mws_village', state, district, tehsil)
    if p.exists():
        links = _read_table(p).to_pylist()
    return trow, mws_static, annual_ix, sub_ix, vill_static, links


def _put_geom(row, shapely_g, encoded=None, bbox=None):
    row['geometry'] = geom_to_wkb(shapely_g)
    if encoded is not None:
        row['geom_encoded'] = encoded
    bb = bbox or bbox_of(shapely_g)
    row['bbox'] = bbox_struct(bb)
    if bb:
        row['_hilbert'] = hilbert_index((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)


def write_tehsil(state, district, tehsil, store=None):
    """Write this tehsil's parquet from JSON, keeping tables already in parquet when a
    later fetch (layers, village outlines, back-fill) only has some JSON files left."""
    js = store or JsonStore()
    trow, mws_static, annual_ix, sub_ix, vill_static, links = _seed_parquet(state, district, tehsil)
    cols_seen = defaultdict(dict)

    def mws(uid):
        uid = str(uid)
        return mws_static.setdefault(uid, {'mws_id': uid, **_admin(state, district, tehsil)})

    def note(table, name, field, unit=None, typ=None):
        cols_seen[table][S.col(S.alias_of(name) or name, field) if field else name] = {
            'source': name, 'field': field, 'unit': unit, 'type': typ}

    # ---- MWS annual / static / item / seasonal ----
    for name, alias in S.ANNUAL_MWS.items():
        doc = js.dataset(state, district, tehsil, name)
        _meta(trow, name, doc)
        if not doc:
            continue
        form = trow.get(f'{name}__form')
        for r in doc.get('rows') or []:
            uid = _uid(r)
            if not uid:
                continue
            ms = mws(uid)
            if form == 'annual':
                md = r.get('metadata') or {}
                for k, v in md.items():
                    if k in ('uid', 'mws_id'):
                        continue
                    ms[S.col(alias, k)] = _clean(v)
                    note('mws/static', name, k)
                ann = r.get('annual') or {}
                times = [str(y) for y in (ann.get('time') or [])]
                for i, y in enumerate(times):
                    yi = _year(y)
                    row = annual_ix.setdefault((uid, yi), {'mws_id': uid, 'year': yi, **_admin(state, district, tehsil)})
                    for c, vals in ann.items():
                        if c == 'time' or not isinstance(vals, list):
                            continue
                        row[S.col(alias, c)] = _clean(vals[i] if i < len(vals) else None)
                        note('mws/annual', name, c)
            else:
                for k, v in r.items():
                    if k in _UID:
                        continue
                    ms[S.col(alias, k)] = _clean(v) if not isinstance(v, (dict, list)) else _json(_clean(v))
                    note('mws/static', name, k)

    for name, alias in S.SUBANNUAL_MWS.items():
        doc = js.dataset(state, district, tehsil, name)
        _meta(trow, name, doc)
        if not doc:
            continue
        for r in doc.get('rows') or []:
            uid = _uid(r)
            if not uid:
                continue
            mws(uid)
            ann = r.get('annual') or {}
            times = [str(y) for y in (ann.get('time') or [])]
            for i, y in enumerate(times):
                yi = _year(y)
                by_season = {}
                for c, vals in ann.items():
                    if c == 'time' or not isinstance(vals, list):
                        continue
                    field, season = S.split_season_field(c)
                    if not season:
                        continue
                    row = by_season.setdefault(season, {
                        'mws_id': uid, 'year': yi, 'season': season,
                        'date': S.season_date(yi, season), **_admin(state, district, tehsil)})
                    row[S.col(alias, field)] = _clean(vals[i] if i < len(vals) else None)
                    note('mws/sub-annual', name, field)
                for season, row in by_season.items():
                    sub_ix[(uid, yi, season)] = {**sub_ix.get((uid, yi, season), {}), **row}

    for name, alias in S.STATIC_MWS.items():
        doc = js.dataset(state, district, tehsil, name)
        _meta(trow, name, doc)
        if not doc:
            continue
        for r in doc.get('rows') or []:
            uid = _uid(r)
            if not uid:
                continue
            ms = mws(uid)
            for k, v in r.items():
                if k in _UID:
                    continue
                val = _clean(v)
                if isinstance(val, (dict,)):
                    val = _json(val)
                ms[S.col(alias, k)] = val
                note('mws/static', name, k)

    for name, alias in S.ITEM_MWS.items():
        doc = js.dataset(state, district, tehsil, name)
        _meta(trow, name, doc)

    doc = js.dataset(state, district, tehsil, S.LINKS)
    _meta(trow, S.LINKS, doc)
    if doc:
        links = []
        for r in doc.get('rows') or []:
            uid = r.get('mws_uid') or _uid(r)
            if not uid:
                continue
            mws(uid)
            vd = r.get('village_details') or {}
            if isinstance(vd, str):
                import ast
                try:
                    vd = ast.literal_eval(vd)
                except (ValueError, SyntaxError):
                    vd = {}
            if isinstance(vd, dict) and 'keys' not in vd:
                pairs = [(str(k), v) for k, v in vd.items()]
            else:
                pairs = list(zip(vd.get('keys') or [], vd.get('values') or []))
            ms = mws(uid)
            if r.get('village_ids') is not None:
                ms['link__village_ids'] = r.get('village_ids') if isinstance(r.get('village_ids'), str) else _json(r.get('village_ids'))
            if r.get('area') is not None:
                ms['link__area'] = r.get('area')
            for k, v in pairs:
                if not isinstance(v, dict):
                    v = {'area_intersect': v}
                try:
                    vid = int(float(k))
                except (TypeError, ValueError):
                    continue
                links.append({
                    'mws_id': uid, 'village_id': vid,
                    'area_intersect_ha': v.get('area_intersect'),
                    'percentage_of_area': v.get('percentage_of_area'),
                    'mws_area_ha': r.get('area'),
                    **_admin(state, district, tehsil),
                })

    vtot = defaultdict(float)
    for L in links:
        vtot[L['village_id']] += float(L.get('area_intersect_ha') or 0)
    for L in links:
        tot = vtot.get(L['village_id']) or 0
        a = float(L.get('area_intersect_ha') or 0)
        L['share_of_village'] = (a / tot) if tot else None

    for name, alias in S.VILLAGE.items():
        doc = js.dataset(state, district, tehsil, name)
        _meta(trow, name, doc)
        if not doc:
            continue
        seen_vid, dups = set(), []
        for i, r in enumerate(doc.get('rows') or []):
            vid = _vid(r)
            if vid is None:
                continue
            if vid in seen_vid:
                dups.append({'i': i, 'row': _secrets(_clean(r))})
                continue
            seen_vid.add(vid)
            vs = vill_static.setdefault(vid, {'village_id': vid, **_admin(state, district, tehsil)})
            for k, v in r.items():
                if k in ('village_id', 'vill_id', 'Village_ID'):
                    continue
                vs[S.col(alias, k)] = _clean(v)
                note('village/static', name, k)
                if k == 'village_name' and not vs.get('village_name'):
                    vs['village_name'] = v
        if dups:
            trow[f'{name}__dups'] = json.dumps(dups, separators=(',', ':'), ensure_ascii=False)

    # geometry
    from ..util import load_json
    from ..util import data_root, geom_path
    geo = {}
    for p in (data_root() / 'geo' / 'geometry_examples.json', geom_path()):
        if p.exists():
            geo.update(load_json(p))
    block = geo.get(f'{gs_slug(district)}/{gs_slug(tehsil)}') or {}
    for uid, enc in (block.get('mws') or {}).items():
        ms = mws(uid)
        g = to_shape(enc) if enc else None
        _put_geom(ms, g, enc)
    if block.get('teh'):
        g = to_shape(block['teh'])
        _put_geom(trow, g, block['teh'])

    vdoc = js.village_outlines(state, district, tehsil)
    if vdoc:
        trow['village_geometries__present'] = True
        trow['village_geometries__fetched'] = vdoc.get('fetched')
        no_id = []
        for v in vdoc.get('villages') or []:
            vid = v.get('id')
            g = to_shape(v.get('geom')) if v.get('geom') else None
            if vid is None:
                no_id.append(v)
                continue
            vs = vill_static.setdefault(int(vid), {'village_id': int(vid), **_admin(state, district, tehsil)})
            vs['village_name'] = vs.get('village_name') or v.get('name')
            _put_geom(vs, g, v.get('geom'))
            c = v.get('centroid') or [None, None]
            vs['centroid_x'], vs['centroid_y'] = (c + [None, None])[:2]
            if v.get('area_ha') is not None:
                vs['area_ha'] = v.get('area_ha')
        if no_id:
            trow['village_geometries__no_id'] = json.dumps(no_id, separators=(',', ':'), ensure_ascii=False)

    for uid, ms in mws_static.items():
        for key in ('lulc__area', 'terrain__area', 'aquifer__area', 'ci__area'):
            if ms.get(key) is not None:
                ms['area_ha'] = ms[key]
                break

    static_rows = _sort_geo(list(mws_static.values()))
    annual_rows = [annual_ix[k] for k in sorted(annual_ix)]
    sub_rows = [sub_ix[k] for k in sorted(sub_ix)]
    vill_rows = _sort_geo(list(vill_static.values()))

    write_parquet(S.parquet_path('mws', 'static', state, district, tehsil), static_rows, geo=True)
    write_parquet(S.parquet_path('mws', 'annual', state, district, tehsil), annual_rows)
    write_parquet(S.parquet_path('mws', 'sub-annual', state, district, tehsil), sub_rows)
    write_parquet(S.parquet_path('village', 'static', state, district, tehsil), vill_rows, geo=True)
    write_parquet(S.parquet_path('links', 'mws_village', state, district, tehsil), links)
    write_parquet(S.parquet_path('tehsil', 'static', state, district, tehsil), [trow], geo=bool(trow.get('geometry')))

    wdoc = js.waterbody_layers(state, district, tehsil)
    if wdoc:
        write_waterbodies(state, district, tehsil, doc=wdoc)

    for table, cols in cols_seen.items():
        S.merge_manifest_columns(table, cols)
    return S.parquet_path('mws', 'static', state, district, tehsil)


def write_waterbodies(state, district, tehsil, doc=None):
    js = JsonStore()
    doc = doc or js.waterbody_layers(state, district, tehsil)
    if not doc:
        return None
    tpath = S.parquet_path('tehsil', 'static', state, district, tehsil)
    trow = _read_table(tpath).to_pylist()[0] if tpath.exists() else _admin(state, district, tehsil)
    trow['swb_layers__present'] = True
    trow['swb_layers__fetched'] = doc.get('fetched')
    trow['swb_layers__source'] = doc.get('source')
    trow['swb_layers__uids'] = json.dumps(
        [str(w.get('UID') or w.get('wb_id') or '') for w in (doc.get('waterbodies') or [])],
        separators=(',', ':'))
    extra = {k: v for k, v in doc.items() if k not in ('waterbodies', 'zoi', 'fetched', 'source')}
    trow['swb_layers__extra'] = json.dumps(extra, separators=(',', ':'), ensure_ascii=False)

    zoi_by = {}
    for z in doc.get('zoi') or []:
        zoi_by[str(z.get('UID') or z.get('wb_id') or '')] = z

    from ..wb.keep import WB_STATIC_ATTRS, _cropable
    static, annual = [], []
    for w in doc.get('waterbodies') or []:
        wid = str(w.get('UID') or w.get('wb_id') or '')
        z = zoi_by.get(wid) or {}
        g = w.get('geom')
        shapely_g = None
        if g:
            try:
                from shapely.geometry import shape
                shapely_g = shape(g)
            except Exception:
                shapely_g = None
        row = {'wb_id': wid, **_admin(state, district, tehsil)}
        for k in WB_STATIC_ATTRS:
            v = w.get(k)
            if k == 'mws_uid_list':
                row['mws_uid_list'] = v
                row['mws_ids'] = [x for x in str(v or '').split('|') if x]
            else:
                row[k] = _clean(v)
        radius = z.get('zoi')
        if radius is None:
            radius = w.get('zoi') if w.get('zoi') is not None else w.get('zoi_radius')
        area = z.get('zoi_area') if z.get('zoi_area') is not None else w.get('zoi_area')
        row['zoi__radius_m'] = _clean(radius)
        row['zoi__area_ha'] = _clean(area)
        row['zoi__cropable_ever_ha'] = _clean(_cropable(z) if z else _cropable(w))
        zc = z.get('centre')
        if zc and len(zc) >= 2:
            row['zoi__centre_x'], row['zoi__centre_y'] = zc[0], zc[1]
        else:
            row['zoi__centre_x'], row['zoi__centre_y'] = None, None
        c = w.get('centroid')
        if c and len(c) >= 2:
            row['centroid_x'], row['centroid_y'] = c[0], c[1]
        else:
            row['centroid_x'], row['centroid_y'] = None, None
        _put_geom(row, shapely_g, bbox=w.get('bbox'))
        static.append(row)
        years = [str(y) for y in (w.get('years') or z.get('years') or [])]
        for i, y in enumerate(years):
            ar = {'wb_id': wid, 'year': _year(y), **_admin(state, district, tehsil)}
            for src, prefix in ((w, ''), (z, 'zoi__')):
                for fld in (('area', 'k', 'kr', 'krz') if src is w else
                            ('cropping_intensity', 'single_cropped_area', 'doubly_cropped_area',
                             'triply_cropped_area', 'single_kharif_cropped_area',
                             'single_non_kharif_cropped_area')):
                    vals = src.get(fld)
                    if isinstance(vals, list):
                        ar[(prefix + fld) if prefix else fld] = _clean(vals[i] if i < len(vals) else None)
            annual.append(ar)

    write_parquet(S.parquet_path('waterbody', 'static', state, district, tehsil), _sort_geo(static), geo=True)
    write_parquet(S.parquet_path('waterbody', 'annual', state, district, tehsil), annual)
    write_parquet(tpath, [trow], geo=bool(trow.get('geometry')))
    return S.parquet_path('waterbody', 'static', state, district, tehsil)


def _labels_from_raw(d):
    lulc = d / 'lulc_vector.json'
    if lulc.exists():
        try:
            doc = json.loads(lulc.read_text(encoding='utf-8'))
            return doc.get('state'), doc.get('district'), doc.get('tehsil')
        except Exception:
            pass
    return d.parent.parent.name, d.parent.name, d.name


def prune_waterbody_cache(log=print):
    """Rewrite cached swb_layers.json.gz and waterbody parquet to the keep-list fields."""
    from ..wb.keep import prune_layers_document
    from ..wb.layers import LAYERS_FILE
    raw = data_root() / 'raw'
    paths = sorted(raw.glob(f'*/*/*/{LAYERS_FILE}')) if raw.is_dir() else []
    n_json, n_pq, failed = 0, 0, []
    log(f'prune waterbody cache: {len(paths)} tehsils')
    for p in paths:
        d = p.parent
        try:
            with gzip.open(p, 'rt', encoding='utf-8') as f:
                doc = prune_layers_document(json.load(f))
            with gzip.open(p, 'wt', encoding='utf-8') as f:
                json.dump(doc, f, separators=(',', ':'), ensure_ascii=False)
            n_json += 1
            state, district, tehsil = _labels_from_raw(d)
            if write_waterbodies(state, district, tehsil, doc=doc):
                n_pq += 1
            log(f'  {district} / {tehsil}: {len(doc.get("waterbodies") or [])} waterbodies')
        except Exception as e:
            failed.append((str(d), str(e)))
            log(f'  {d}: FAILED {e}')
    log(f'{n_json} json, {n_pq} parquet rewritten, {len(failed)} failed')
    return n_json, n_pq, failed


def _zoi_from_row(r, wid, yrs, anns, series):
    if r.get('zoi_json'):
        zrec = json.loads(r['zoi_json'])
    else:
        zrec = {'UID': wid, 'wb_id': wid}
        if r.get('zoi__radius_m') is not None:
            zrec['zoi'] = r['zoi__radius_m']
        if r.get('zoi__area_ha') is not None:
            zrec['zoi_area'] = r['zoi__area_ha']
        if r.get('zoi__cropable_ever_ha') is not None:
            zrec['total_cropable_area_ever_hydroyear'] = r['zoi__cropable_ever_ha']
        zx, zy = r.get('zoi__centre_x'), r.get('zoi__centre_y')
        if zx is not None:
            zrec['centre'] = [zx, zy]
    zrec.setdefault('UID', wid)
    zrec.setdefault('wb_id', wid)
    zrec['years'] = yrs
    for fld in series:
        zrec[fld] = [a.get('zoi__' + fld) for a in anns]
    if r.get('zoi_json'):
        return zrec
    if any(k in zrec for k in ('zoi', 'zoi_area', 'centre', 'total_cropable_area_ever_hydroyear')):
        return zrec
    if any(v is not None for fld in series for v in (zrec.get(fld) or [])):
        return zrec
    return None


def _trow(state, district, tehsil):
    p = S.parquet_path('tehsil', 'static', state, district, tehsil)
    if not p.exists():
        return None
    rows = _read_table(p).to_pylist()
    return rows[0] if rows else None


def _static_mws(state, district, tehsil):
    p = S.parquet_path('mws', 'static', state, district, tehsil)
    if not p.exists():
        return []
    return _read_table(p).to_pylist()


def _prefix_fields(row, prefix):
    out = {}
    for k, v in row.items():
        if k.startswith(prefix) and v is not None:
            out[k[len(prefix):]] = _unjson(v)
    return out


def read_dataset(state, district, tehsil, name):
    name = S.RENAMED.get(name, name)
    trow = _trow(state, district, tehsil)
    if not trow or not trow.get(f'{name}__present'):
        return None
    kind = S.kind_of(name)
    alias = S.alias_of(name)
    prefix = (alias + '__') if alias else ''
    form = trow.get(f'{name}__form')
    if trow.get(f'{name}__n_rows') == 0:
        return _envelope(state, district, tehsil, name, trow, [])
    if kind == 'item' or form == 'item':
        raw = trow.get(f'{name}__rows')
        rows = json.loads(raw) if raw else []
        return _envelope(state, district, tehsil, name, trow, rows)
    if kind == 'links':
        return _envelope(state, district, tehsil, name, trow, _read_links(state, district, tehsil))
    if kind == 'village':
        by = {}
        p = S.parquet_path('village', 'static', state, district, tehsil)
        for r in (_read_table(p).to_pylist() if p.exists() else []):
            d = _prefix_fields(r, prefix)
            if not d:
                continue
            if 'village_id' not in d and r.get('village_id') is not None:
                d['village_id'] = r['village_id']
            by[r.get('village_id')] = d
        rows = _ordered(trow.get(f'{name}__uids'), by, unique=True)
        raw_dups = trow.get(f'{name}__dups')
        if raw_dups:
            try:
                for d in json.loads(raw_dups):
                    rows.insert(int(d['i']), d['row'])
            except Exception:
                pass
        return _envelope(state, district, tehsil, name, trow, rows)
    if kind == 'subannual':
        return _envelope(state, district, tehsil, name, trow,
                         _read_subannual_rows(state, district, tehsil, alias, trow.get(f'{name}__uids'), trow, name))
    if form != 'flat' and (kind == 'annual' or form == 'annual'):
        return _envelope(state, district, tehsil, name, trow,
                         _read_annual_rows(state, district, tehsil, alias, trow, name))
    # static flat MWS (including annual-named datasets that arrived as flat rows)
    by = {}
    for r in _static_mws(state, district, tehsil):
        d = _prefix_fields(r, prefix)
        d['uid'] = r['mws_id']
        by[r['mws_id']] = d
    return _envelope(state, district, tehsil, name, trow, _ordered(trow.get(f'{name}__uids'), by))


def _loads_list(v):
    if isinstance(v, list):
        return v
    if isinstance(v, str) and v[:1] == '[':
        try:
            return json.loads(v)
        except Exception:
            return None
    return None


def _ordered(uids_json, by, unique=False):
    uids = _loads_list(uids_json)
    if isinstance(uids, list) and not uids:
        return []
    if isinstance(uids, list) and uids:
        out, seen = [], set()
        for u in uids:
            key = u if u in by else None
            if key is None:
                try:
                    iu = int(u)
                except (TypeError, ValueError):
                    iu = None
                if iu in by:
                    key = iu
            if key is None:
                continue
            if unique and key in seen:
                continue
            seen.add(key)
            out.append(by[key])
        if out:
            return out
    return [by[k] for k in by]


def _units_on_row(trow, name, row):
    mu = trow.get(f'{name}__metadata_units')
    au = trow.get(f'{name}__annual_units')
    if mu:
        row['metadata_units'] = _unjson(mu)
    if au:
        row['annual_units'] = _unjson(au)
    return row


def _read_annual_rows(state, district, tehsil, alias, trow, name):
    prefix = alias + '__'
    static = {r['mws_id']: r for r in _static_mws(state, district, tehsil)}
    p = S.parquet_path('mws', 'annual', state, district, tehsil)
    by = defaultdict(dict)
    if p.exists():
        for r in _read_table(p).to_pylist():
            fields = _prefix_fields(r, prefix)
            if not fields or not any(v is not None for v in fields.values()):
                continue
            uid, y = r['mws_id'], int(r['year'])
            by[uid][y] = fields
    times = _loads_list(trow.get(f'{name}__times'))
    uid_keys = {u: u for u in by}
    uid_keys.update({u: u for u in (_loads_list(trow.get(f'{name}__uids')) or [])})
    rows = []
    for uid in _ordered(trow.get(f'{name}__uids'), uid_keys):
        if times:
            ys = [_year(y) for y in times]
            tlabels = [str(y) for y in times]
        else:
            ys = sorted(by.get(uid) or [])
            tlabels = [str(y) for y in ys]
        md = _prefix_fields(static.get(uid) or {}, prefix)
        md[trow.get(f'{name}__id_field') or 'uid'] = uid
        series = {}
        fields = sorted({f for ymap in (by.get(uid) or {}).values() for f in ymap})
        if not fields and times:
            continue
        for f in fields:
            series[f] = [(by.get(uid) or {}).get(y, {}).get(f) for y in ys]
            if all(v is None for v in series[f]):
                del series[f]
        if not fields:
            continue
        rows.append(_units_on_row(trow, name, {'metadata': md, 'annual': {'time': tlabels, **series}}))
    return rows


def _read_subannual_rows(state, district, tehsil, alias, uids_json, trow=None, name=None):
    prefix = alias + '__'
    p = S.parquet_path('mws', 'sub-annual', state, district, tehsil)
    by = defaultdict(lambda: defaultdict(dict))
    if p.exists():
        for r in _read_table(p).to_pylist():
            uid, y, season = r['mws_id'], int(r['year']), r['season']
            for f, v in _prefix_fields(r, prefix).items():
                by[uid][y][f'{f}_{season}'] = v
    times = _loads_list((trow or {}).get(f'{name}__times')) if trow and name else None
    uid_keys = {u: u for u in by}
    uid_keys.update({u: u for u in (_loads_list(uids_json) or [])})
    rows = []
    for uid in _ordered(uids_json, uid_keys):
        if times:
            ys = [_year(y) for y in times]
            tlabels = [str(y) for y in times]
        else:
            ys = sorted(by.get(uid) or [])
            tlabels = [str(y) for y in ys]
        series = {}
        fields = sorted({f for ymap in (by.get(uid) or {}).values() for f in ymap})
        if not fields:
            continue
        for f in fields:
            series[f] = [(by.get(uid) or {}).get(y, {}).get(f) for y in ys]
            if all(v is None for v in series[f]):
                del series[f]
        row = {'metadata': {'uid': uid}, 'annual': {'time': tlabels, **series}}
        if trow and name:
            row = _units_on_row(trow, name, row)
        rows.append(row)
    return rows


def _read_links(state, district, tehsil):
    p = S.parquet_path('links', 'mws_village', state, district, tehsil)
    static = {r['mws_id']: r for r in _static_mws(state, district, tehsil)}
    by = defaultdict(list)
    if p.exists():
        for r in _read_table(p).to_pylist():
            by[r['mws_id']].append(r)
    trow = _trow(state, district, tehsil) or {}
    rows = []
    for uid in _ordered(trow.get(f'{S.LINKS}__uids'), {u: u for u in by}):
        items = by.get(uid) or []
        keys, values = [], []
        for it in items:
            keys.append(str(it['village_id']))
            d = {'area_intersect': it.get('area_intersect_ha')}
            if it.get('percentage_of_area') is not None:
                d['percentage_of_area'] = it['percentage_of_area']
            values.append(d)
        ms = static.get(uid) or {}
        vids = ms.get('link__village_ids')
        rows.append({
            'mws_uid': uid,
            'area': ms.get('link__area') or (items[0].get('mws_area_ha') if items else None),
            'village_ids': vids if vids is not None else '[' + ', '.join(keys) + ']',
            'village_details': {'keys': keys, 'values': values},
        })
    return rows


def read_village_outlines(state, district, tehsil):
    trow = _trow(state, district, tehsil) or {}
    if not trow.get('village_geometries__present'):
        return None
    p = S.parquet_path('village', 'static', state, district, tehsil)
    villages = []
    if p.exists():
        for r in _read_table(p).to_pylist():
            enc = r.get('geom_encoded')
            if not enc and r.get('geometry'):
                g = wkb_to_shape(r['geometry'])
                enc = encode_geom(g) if g is not None else ''
            if not enc and r.get('centroid_x') is None:
                continue
            villages.append({
                'id': r.get('village_id'), 'name': r.get('village_name'),
                'geom': enc or '',
                'centroid': [r.get('centroid_x'), r.get('centroid_y')],
                'area_ha': r.get('area_ha'),
            })
    raw = trow.get('village_geometries__no_id')
    if raw:
        villages.extend(json.loads(raw))
    return {'fetched': trow.get('village_geometries__fetched'), 'villages': villages}


def read_waterbodies(state, district, tehsil):
    trow = _trow(state, district, tehsil) or {}
    if not trow.get('swb_layers__present'):
        return None
    extra = {}
    if trow.get('swb_layers__extra'):
        extra = json.loads(trow['swb_layers__extra'])
    sp = S.parquet_path('waterbody', 'static', state, district, tehsil)
    ap = S.parquet_path('waterbody', 'annual', state, district, tehsil)
    annual = defaultdict(list)
    if ap.exists():
        for r in _read_table(ap).to_pylist():
            annual[str(r['wb_id'])].append(r)
        for k in annual:
            annual[k].sort(key=lambda x: x.get('year') or 0)
    waterbodies, zoi = [], []
    skip = {'wb_id', 'state', 'district', 'tehsil', 'geometry', 'bbox', 'geom_encoded',
            'mws_ids', 'extras_json', 'centroid_x', 'centroid_y', 'zoi_json', 'bbox_json',
            'zoi__radius_m', 'zoi__area_ha', 'zoi__cropable_ever_ha', 'zoi__centre_x', 'zoi__centre_y'}
    by_wb = {}
    if sp.exists():
        for r in _read_table(sp).to_pylist():
            wid = str(r.get('wb_id'))
            by_wb[wid] = r
    zoi_series = ('cropping_intensity', 'single_cropped_area', 'doubly_cropped_area',
                  'triply_cropped_area', 'single_kharif_cropped_area',
                  'single_non_kharif_cropped_area')
    for r in _ordered(trow.get('swb_layers__uids'), by_wb):
        if not isinstance(r, dict):
            continue
        wid = str(r.get('wb_id'))
        rec = {'UID': wid, 'wb_id': r.get('wb_id') if r.get('wb_id') is not None else wid}
        for k, v in r.items():
            if k in skip or k.startswith('zoi__') or v is None:
                continue
            rec[k] = v
        if r.get('extras_json'):
            rec.update(json.loads(r['extras_json']))
        rec['geom'] = wkb_to_geojson(r.get('geometry'))
        if r.get('bbox_json'):
            rec['bbox'] = json.loads(r['bbox_json'])
        else:
            bb = r.get('bbox')
            if isinstance(bb, dict) and bb.get('xmin') is not None:
                rec['bbox'] = [bb['xmin'], bb['ymin'], bb['xmax'], bb['ymax']]
        cx, cy = r.get('centroid_x'), r.get('centroid_y')
        rec['centroid'] = [cx, cy] if cx is not None else None
        yrs = [str(a['year']) for a in annual.get(wid, [])]
        rec['years'] = yrs
        for fld in ('area', 'k', 'kr', 'krz'):
            rec[fld] = [a.get(fld) for a in annual.get(wid, [])]
        waterbodies.append(rec)
        zrec = _zoi_from_row(r, wid, yrs, annual.get(wid, []), zoi_series)
        if zrec:
            zoi.append(zrec)
    return {'fetched': trow.get('swb_layers__fetched'),
            'source': trow.get('swb_layers__source'),
            'waterbodies': waterbodies, 'zoi': zoi, **extra}


KEEP_JSON = {S.RESPONSE_FILE, S.SWB_RESPONSE}


def drop_dataset_json(state, district, tehsil):
    d = raw_dir(state, district, tehsil)
    if not d.is_dir():
        return
    for p in d.iterdir():
        if p.name in KEEP_JSON:
            continue
        if p.suffix == '.json' or p.name in (S.LAYERS_FILE, S.VILLAGE_FILE):
            p.unlink()


def patch_annual_times(state, district, tehsil):
    """Write dataset time axes onto tehsil/static without rewriting MWS tables."""
    js = JsonStore()
    trow = _trow(state, district, tehsil)
    if not trow:
        return None
    changed = False
    for name in list(S.ANNUAL_MWS) + list(S.SUBANNUAL_MWS):
        if trow.get(f'{name}__times'):
            continue
        doc = js.dataset(state, district, tehsil, name)
        rows = (doc or {}).get('rows') or []
        if not rows or 'annual' not in rows[0]:
            continue
        t0 = (rows[0].get('annual') or {}).get('time')
        if t0:
            trow[f'{name}__times'] = json.dumps([str(y) for y in t0], separators=(',', ':'))
            changed = True
    if not changed:
        return None
    tpath = S.parquet_path('tehsil', 'static', state, district, tehsil)
    write_parquet(tpath, [trow], geo=bool(trow.get('geometry')))
    return tpath


def after_fetch(state, district, tehsil):
    """Write parquet for a tehsil just fetched; drop JSON dataset files when --no-json."""
    from .read import no_json
    write_tehsil(state, district, tehsil)
    if no_json():
        drop_dataset_json(state, district, tehsil)
