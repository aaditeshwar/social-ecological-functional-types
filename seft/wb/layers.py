"""GeoServer waterbody layers. Default source for `wb-fetch` and Session(include='waterbody').

`wb-fetch --source api` and Session(waterbody_source='api') use seft.wb.api instead. Both write the
same cache file, data/raw/<state>/<district>/<tehsil>/swb_layers.json.gz.

For every tehsil this reads two WFS layers from CORE_STACK_GEOSERVER:
  swb:surface_waterbodies_{district}_{tehsil}   waterbody polygons, attributes, yearly k / kr / krz / area
  swb:waterbodies_zoi_{district}_{tehsil}       zone-of-influence circles with yearly cropping in the zone
Waterbodies keep the attributes used by the atlas, farmpond signals and wb-census (seft.wb.keep),
yearly series as lists, a centroid, a bounding box and the polygon (simplified to about 5 m,
coordinates rounded to 6 decimals). Zones of influence keep the join id, radius, area, centre,
cropable-ever and yearly cropping; the circle itself is not kept, since it is fully described by
the centre and the radius `zoi` (metres).

GeoServer runs on port 8443.
"""
import datetime, gzip, json, re
from pathlib import Path
from ..util import ROOT, load_json, raw_dir, gs_slug, iter_locations


def cropable_ever(z):
    """A zone of influence's cropland ever cropped, in ha. The Waterbody APIs v2 field is
    `total_cropable_area_ever_hydroyear`; the layers named it by year span
    (`..._2017_2024`, then `..._2017_2025`). Older layers also carried it in m2 as `sum`."""
    if not z: return None
    k = max((k for k in z if k.startswith('total_cropable_area_ever_hydroyear')), default=None)
    if k and z.get(k) is not None: return z[k]
    return z['sum'] / 1e4 if z.get('sum') else None
from ..fetch import wfs

LAYERS_FILE = 'swb_layers.json.gz'
WB_YEAR = re.compile(r'^(area|k|kr|krz)_(\d\d)-(\d\d)$')          # area_17-18, k_17-18, ...
ZOI_YEAR = re.compile(r'^(.+?(?<!_(?:19|20)\d\d))_((?:19|20)\d\d)$')  # cropping_intensity_2017, not ..._2017_2024

def _rings(g):
    t = g.get('type')
    if t == 'Polygon': return g['coordinates']
    if t == 'MultiPolygon': return [r for p in g['coordinates'] for r in p]
    return []

def _bbox(g):
    xs = [x for r in _rings(g) for x, _ in r]; ys = [y for r in _rings(g) for _, y in r]
    return [round(min(xs), 6), round(min(ys), 6), round(max(xs), 6), round(max(ys), 6)] if xs else None

def _round(o, nd=6):
    if isinstance(o, float): return round(o, nd)
    if isinstance(o, list): return [_round(x, nd) for x in o]
    return o

def _compact_geom(g, tol=0.00005):
    try:
        from shapely.geometry import shape, mapping
        s = shape(g).buffer(0)
        c = s.representative_point()
        s2 = s.simplify(tol, preserve_topology=True)
        if s2.is_empty: s2 = s
        return _round(mapping(s2)['coordinates']), mapping(s2)['type'], [round(c.x, 6), round(c.y, 6)]
    except Exception:                                   # shapely missing or a broken polygon: keep as is
        b = _bbox(g)
        return _round(g.get('coordinates')), g.get('type'), [round((b[0] + b[2]) / 2, 6), round((b[1] + b[3]) / 2, 6)] if b else None

def _series(props, pat, years_from):
    """Split yearly columns into {name: [values in year order]} and return (other props, series, years)."""
    other, ser = {}, {}
    for k, v in props.items():
        m = pat.match(k)
        if m:
            name, yr = m.group(1), years_from(m)
            ser.setdefault(name, {})[yr] = v
        else:
            other[k] = v
    years = sorted({y for s in ser.values() for y in s})
    return other, {n: [s.get(y) for y in years] for n, s in ser.items()}, years

def compact_waterbodies(fc):
    out = []
    for f in fc.get('features', []):
        other, ser, years = _series(f['properties'], WB_YEAR, lambda m: '20' + m.group(2))
        other = {k: v for k, v in other.items() if v not in ('NA', None, '')}
        coords, gtype, centre = _compact_geom(f['geometry']) if f.get('geometry') else (None, None, None)
        out.append({**other, 'years': years, **ser, 'centroid': centre, 'bbox': _bbox(f['geometry']) if f.get('geometry') else None,
                    'geom': {'type': gtype, 'coordinates': coords} if coords else None})
    return out

def compact_zoi(fc):
    out = []
    for f in fc.get('features', []):
        other, ser, years = _series(f['properties'], ZOI_YEAR, lambda m: m.group(2))
        b = _bbox(f['geometry']) if f.get('geometry') else None
        out.append({**other, 'years': years, **ser, 'bbox': b,
                    'centre': [round((b[0] + b[2]) / 2, 6), round((b[1] + b[3]) / 2, 6)] if b else None})
    return out

def layers_document(state, district, tehsil):
    """Compact document from the two WFS layers, without writing."""
    ds, ts = gs_slug(district), gs_slug(tehsil)
    wb = wfs(f'swb:surface_waterbodies_{ds}_{ts}')
    zo = wfs(f'swb:waterbodies_zoi_{ds}_{ts}')
    from .keep import prune_layers_document
    W, Z = compact_waterbodies(wb), compact_zoi(zo)
    return prune_layers_document(
        {'fetched': datetime.datetime.now().isoformat(timespec='seconds'),
         'source': 'layers',
         'layers': [f'swb:surface_waterbodies_{ds}_{ts}', f'swb:waterbodies_zoi_{ds}_{ts}'],
         'zoi_has_wb_id': bool(Z) and all('wb_id' in z for z in Z),
         'waterbodies': W, 'zoi': Z})

def fetch_tehsil_layers(state, district, tehsil, force=False, log=print):
    from ..store.presence import has_waterbodies
    p = raw_dir(state, district, tehsil) / LAYERS_FILE
    if not force and has_waterbodies(state, district, tehsil):
        log(f'  {district} / {tehsil}: cached'); return p
    doc = layers_document(state, district, tehsil)
    p.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(p, 'wt', encoding='utf-8') as f:
        json.dump(doc, f, separators=(',', ':'))
    log(f'  {district} / {tehsil}: {len(doc["waterbodies"])} waterbodies, {len(doc["zoi"])} zones of influence'
        f'{"" if doc["zoi_has_wb_id"] else " (zones carry no wb_id)"}, {p.stat().st_size // 1024} KB')
    from ..store.write import after_fetch
    after_fetch(state, district, tehsil)
    return p

def fetch_all_layers(cfg, force=False, log=print, api=True):
    """GeoServer waterbody layers for every tehsil, after the API datasets the waterbody rules and the
    watershed context need (seft.fetch.fetch_all, which skips what is cached)."""
    if api:
        from ..fetch import fetch_all
        log('API datasets (for the landscape context and village profiles):')
        fetch_all(cfg, force=force, log=log)
        log('GeoServer waterbody layers:')
    done, failed = [], []
    for state, district, tehsil in iter_locations(cfg):
        try:
            done.append(fetch_tehsil_layers(state, district, tehsil, force=force, log=log))
        except Exception as e:                          # keep going; report at the end
            failed.append((district, tehsil, str(e)[:200])); log(f'  {district} / {tehsil}: FAILED {str(e)[:200]}')
    log(f'{len(done)} tehsils written, {len(failed)} failed')
    return done, failed
