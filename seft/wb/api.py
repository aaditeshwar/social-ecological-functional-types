"""Fetch waterbodies from the CoRE Stack Waterbody APIs v2.

Optional source for `wb-fetch --source api` and Session(waterbody_source='api'). Writes the same cache file
the GeoServer layer fetcher writes: data/raw/<state>/<district>/<tehsil>/swb_layers.json.gz. The raw data
response is kept gzipped as swb_response.json.gz next to it. GeoServer (port 8443) is not used.

Three calls per tehsil: get_waterbodies_data_by_admin, get_waterbody_geometries (waterbody and zoi).
"""
import datetime, gzip, json, math
from concurrent.futures import ThreadPoolExecutor, as_completed

from ..fetch import API_BASE, API_VERSION, _get, _key, _strip_secrets
from ..util import raw_dir, iter_locations
from .layers import LAYERS_FILE, _bbox, _compact_geom

RESPONSE_FILE = 'swb_response.json.gz'
WB_SERIES = ('area', 'k', 'kr', 'krz')
ZOI_SERIES = ('cropping_intensity', 'single_cropped_area', 'single_kharif_cropped_area',
              'single_non_kharif_cropped_area', 'doubly_cropped_area', 'triply_cropped_area')
# Census fields the layer's ZoI carried; wb-census reads them from the waterbody or the zone.
CENSUS_ON_ZOI = (
    'census_id', 'ref_water_body_type_id_name', 'water_body_nature_name', 'water_body_ownership_name',
    'ref_water_body_in_use_id_name', 'ref_reason_water_body_in_use_id1_name', 'reason_water_body_in_use_name2',
    'reason_water_body_in_use_name3', 'scheme_status_reason_name', 'filled_up_storage_name',
    'filled_up_storage_space_name', 'storage_capacity_water_body_original', 'storage_capacity_water_body_present',
    'ref_water_body_under_repair_renovation_restoration_id_name', 'ref_selection_id_water_body_encroached_name',
    'ref_selection_id_wua_exists_name', 'renovation_year', 'construcion_year',
)
_WAITS = (5, 15, 45)
_EMPTY = ('NA', None, '')


def _api_get(path, params):
    return _get(f'{API_BASE}/api/{API_VERSION}/{path}', params, headers={'X-API-Key': _key()},
                retries=4, timeout=300, waits=_WAITS)


def _require_ok(body, what):
    if not isinstance(body, dict):
        raise RuntimeError(f'{what}: not a JSON object')
    st = body.get('status')
    if st is not None and st != 'success':
        raise RuntimeError(f'{what}: {body.get("error_message") or st}')
    data = body.get('data')
    if data in (None, [], {}):
        raise RuntimeError(f'{what}: {body.get("error_message") or "empty data"}')
    return body


def _records(body):
    data = _require_ok(body, 'get_waterbodies_data_by_admin')['data']
    if isinstance(data, list):
        return data
    raise RuntimeError('get_waterbodies_data_by_admin: data is not a list')


def _features(body, layer):
    data = _require_ok(body, f'get_waterbody_geometries:{layer}')['data']
    if isinstance(data, dict) and 'features' in data:
        return data['features']
    if isinstance(data, list):
        return data
    raise RuntimeError(f'get_waterbody_geometries:{layer}: data is not a FeatureCollection')


def _feat_uid(f):
    p = f.get('properties') or {}
    u = p.get('UID', p.get('wb_id'))
    return None if u is None else str(u)


def _by_uid(features):
    out = {}
    for f in features:
        u = _feat_uid(f)
        if u is not None:
            out[u] = f
    return out


def _filled(meta):
    return {k: v for k, v in meta.items() if v not in _EMPTY}


def _years(annual):
    return [str(y) for y in (annual.get('time') or [])]


def _series(annual, names):
    return {n: list(annual[n]) for n in names if annual.get(n) is not None}


def _bbox_from_centre(centre, radius_m):
    lon, lat = centre
    dlat = radius_m / 111320.0
    dlon = radius_m / (111320.0 * max(math.cos(math.radians(lat)), 1e-6))
    return [round(lon - dlon, 6), round(lat - dlat, 6), round(lon + dlon, 6), round(lat + dlat, 6)]


def _centre_bbox(feat):
    g = feat.get('geometry') if feat else None
    if not g:
        return None, None
    b = _bbox(g)
    c = [round((b[0] + b[2]) / 2, 6), round((b[1] + b[3]) / 2, 6)] if b else None
    return c, b


def compact_from_api(records, wb_features, zoi_features, log=print):
    """Same compact document the layer fetcher writes, from the three API responses."""
    wb_by, zoi_by = _by_uid(wb_features), _by_uid(zoi_features)
    waterbodies, zoi, n_no_geom, n_wb_id = [], [], 0, 0
    for rec in records:
        meta = rec.get('metadata') or {}
        annual = rec.get('annual') or {}
        uid = meta.get('UID', meta.get('wb_id'))
        if uid is None:
            continue
        if meta.get('wb_id') not in (None, '', 'NA') and str(meta.get('wb_id')) != str(uid):
            n_wb_id += 1
            log(f'    UID {uid}: metadata.wb_id={meta.get("wb_id")}')
        years = _years(annual)
        other = _filled(meta)
        feat = wb_by.get(str(uid))
        g = feat.get('geometry') if feat else None
        if g:
            coords, gtype, centre = _compact_geom(g)
            bbox = _bbox(g)
            geom = {'type': gtype, 'coordinates': coords} if coords else None
        else:
            n_no_geom += 1
            geom, centre = None, None
            zc, _ = _centre_bbox(zoi_by.get(str(uid)))
            r = meta.get('zoi_radius') or 0
            if zc and r:
                centre, bbox = zc, _bbox_from_centre(zc, r)
            else:
                bbox = None
        waterbodies.append({**other, 'years': years, **_series(annual, WB_SERIES),
                            'centroid': centre, 'bbox': bbox, 'geom': geom})
        if meta.get('zoi_radius') in _EMPTY:
            continue
        zc, zb = _centre_bbox(zoi_by.get(str(uid)))
        if zc is None:
            zc = centre
            zb = _bbox_from_centre(zc, meta['zoi_radius']) if zc else None
        zrec = {'UID': uid, 'wb_id': uid, 'zoi': meta['zoi_radius'],
                'years': years, **_series(annual, ZOI_SERIES), 'bbox': zb, 'centre': zc}
        if meta.get('zoi_area') not in _EMPTY:
            zrec['zoi_area'] = meta['zoi_area']
        if meta.get('total_cropable_area_ever_hydroyear') not in _EMPTY:
            zrec['total_cropable_area_ever_hydroyear'] = meta['total_cropable_area_ever_hydroyear']
        for k in CENSUS_ON_ZOI:
            if other.get(k) not in _EMPTY:
                zrec[k] = other[k]
        zoi.append(zrec)
    if n_no_geom:
        log(f'    {n_no_geom} waterbodies with no geometry (bbox from ZoI centre and radius)')
    if n_wb_id:
        log(f'    {n_wb_id} records where metadata.wb_id differs from UID')
    return {'fetched': datetime.datetime.now().isoformat(timespec='seconds'),
            'source': 'api-v2', 'api_version': API_VERSION,
            'layers': ['get_waterbodies_data_by_admin', 'get_waterbody_geometries:waterbody',
                       'get_waterbody_geometries:zoi'],
            'zoi_has_wb_id': True, 'waterbodies': waterbodies, 'zoi': zoi}


def download_api(state, district, tehsil):
    """The three API JSON bodies (secrets stripped). Does not write."""
    loc = {'state': state, 'district': district, 'tehsil': tehsil}
    data = _strip_secrets(_api_get('get_waterbodies_data_by_admin/', loc).json())
    recs = _records(data)
    wb = _strip_secrets(_api_get('get_waterbody_geometries/', {**loc, 'layer': 'waterbody'}).json())
    zoi = _strip_secrets(_api_get('get_waterbody_geometries/', {**loc, 'layer': 'zoi'}).json())
    return data, recs, _features(wb, 'waterbody'), _features(zoi, 'zoi')


def _write_gz(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(p, 'wt', encoding='utf-8') as f:
        json.dump(obj, f, separators=(',', ':'))


def fetch_tehsil_api(state, district, tehsil, force=False, log=print):
    p = raw_dir(state, district, tehsil) / LAYERS_FILE
    if p.exists() and not force:
        log(f'  {district} / {tehsil}: cached'); return p
    data, recs, wb_feats, zoi_feats = download_api(state, district, tehsil)
    _write_gz(raw_dir(state, district, tehsil) / RESPONSE_FILE, data)
    doc = compact_from_api(recs, wb_feats, zoi_feats, log=log)
    _write_gz(p, doc)
    log(f'  {district} / {tehsil}: {len(doc["waterbodies"])} waterbodies, {len(doc["zoi"])} zones of influence'
        f' (api-v2), {p.stat().st_size // 1024} KB')
    return p


def fetch_all_api(cfg, force=False, log=print, api=True, workers=4):
    """Waterbody APIs for every tehsil, after the tehsil datasets (seft.fetch.fetch_all)."""
    if api:
        from ..fetch import fetch_all
        log('API datasets (for the landscape context and village profiles):')
        fetch_all(cfg, force=force, log=log)
        log('Waterbody APIs:')
    locs = list(iter_locations(cfg))
    done, failed = [], []
    n = max(1, int(workers or 1))

    def one(item):
        s, d, t = item
        return fetch_tehsil_api(s, d, t, force=force, log=log)

    if n == 1:
        for loc in locs:
            try:
                done.append(one(loc))
            except Exception as e:
                failed.append((loc[1], loc[2], str(e)[:200]))
                log(f'  {loc[1]} / {loc[2]}: FAILED {str(e)[:200]}')
    else:
        with ThreadPoolExecutor(max_workers=n) as ex:
            fmap = {ex.submit(one, loc): loc for loc in locs}
            for fut in as_completed(fmap):
                loc = fmap[fut]
                try:
                    done.append(fut.result())
                except Exception as e:
                    failed.append((loc[1], loc[2], str(e)[:200]))
                    log(f'  {loc[1]} / {loc[2]}: FAILED {str(e)[:200]}')
    log(f'{len(done)} tehsils written, {len(failed)} failed')
    return done, failed
