"""Villages as an entity: outlines (CoRE Stack get_village_geometries API) and the micro-watersheds each
village falls in (mws_intersect_villages, already fetched for the watershed atlas).

Rule (knowledge/villages.json): a village lists every MWS that holds at least min_share of the village's
area, and always the MWS that holds the most. The village's area is the sum of its intersections with all
MWS of the district (the API gives intersect areas, not village areas).

Outlines are cached per tehsil as data/raw/<state>/<district>/<tehsil>/village_geometries.json.gz:
{"fetched", "villages": [{"id", "name", "geom" (seft.geo encoding), "centroid"}]}.
"""
import datetime
import gzip
import json
import os
from collections import defaultdict

from .fetch import API_BASE, API_VERSION, _get, _key
from .geo import encode_geom
from .util import raw_dir, load_json, knowledge_dir, iter_locations

FILE = 'village_geometries.json.gz'
SIMPLIFY = 0.0001   # degrees (about 10 m)


def settings(kd=None):
    p = (kd or knowledge_dir()) / 'villages.json'
    d = load_json(p) if p.exists() else {}
    return {'min_share': float(d.get('min_share', 0.10)), 'atlas_url': d.get('atlas_url')}


def _vid(props):
    for k in ('vill_ID', 'vill_id', 'village_id', 'censuscode', 'pc11_village_id'):
        v = props.get(k)
        if v not in (None, '', '0', 0):
            try:
                return int(float(v))
            except (TypeError, ValueError):
                return None
    return None


def compact(fc):
    from shapely.geometry import shape
    out = []
    for f in fc.get('features') or []:
        p = f.get('properties') or {}
        g = f.get('geometry')
        if not g:
            continue
        try:
            s = shape(g)
            if not s.is_valid:
                s = s.buffer(0)
        except Exception:
            continue
        c = s.representative_point()
        out.append({'id': _vid(p), 'name': p.get('vill_name') or p.get('village_name') or p.get('name'),
                    'geom': encode_geom(s, SIMPLIFY), 'centroid': [round(c.x, 5), round(c.y, 5)],
                    'area_ha': round(_area_ha(s), 2)})
    return out


def _area_ha(s):
    import math
    lat = s.centroid.y
    k = 111320.0 * math.cos(math.radians(lat))
    return s.area * k * 110574.0 / 1e4


def fetch_tehsil(state, district, tehsil, force=False, log=print):
    p = raw_dir(state, district, tehsil) / FILE
    if p.exists() and not force:
        return p
    r = _get(f'{API_BASE}/api/{API_VERSION}/get_village_geometries/',
             {'state': state, 'district': district, 'tehsil': tehsil}, headers={'X-API-Key': _key()})
    j = r.json()
    fc = j.get('data', j) if isinstance(j, dict) and 'features' not in j else j
    if isinstance(fc, dict) and 'features' not in fc:
        fc = next((v for v in fc.values() if isinstance(v, dict) and 'features' in v), {'features': []})
    V = compact(fc)
    doc = {'fetched': datetime.datetime.now().isoformat(timespec='seconds'), 'villages': V}
    p.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(p, 'wt', encoding='utf-8') as f:
        json.dump(doc, f, separators=(',', ':'))
    n0 = sum(1 for v in V if v['id'] is None)
    log(f'  {district} / {tehsil}: {len(V)} villages{f" ({n0} without a census code)" if n0 else ""}, '
        f'{p.stat().st_size // 1024} KB')
    return p


def fetch_all(cfg=None, force=False, log=print):
    done, failed = 0, []
    for state, district, tehsil in iter_locations(cfg):
        try:
            fetch_tehsil(state, district, tehsil, force=force, log=log)
            done += 1
        except Exception as e:
            failed.append((district, tehsil, str(e)[:160]))
            log(f'  {district} / {tehsil}: FAILED {str(e)[:160]}')
    log(f'{done} tehsils, {len(failed)} failed')
    return done, failed


def load_tehsil(state, district, tehsil):
    p = raw_dir(state, district, tehsil) / FILE
    if not p.exists():
        return []
    with gzip.open(p, 'rt', encoding='utf-8') as f:
        return json.load(f).get('villages') or []


def district_pairs(state, district, tehsils):
    """{village_id: {mws_uid: intersect ha}} over the district's tehsils (deduplicated)."""
    from .load import load_tehsil_villages
    out = defaultdict(dict)
    vinfo = {}
    for t in tehsils:
        try:
            pairs, vill = load_tehsil_villages(state, district, t)
        except Exception:
            continue
        for m, v, a in pairs:
            out[v][m] = max(out[v].get(m, 0.0), a)
        vinfo.update(vill)
    return out, vinfo


def village_mws(inter, min_share):
    """[(mws, share, ha, largest)] for one village: MWS with >= min_share of the village, always the largest."""
    tot = sum(inter.values())
    if not tot:
        return []
    rows = sorted(((m, a / tot, a) for m, a in inter.items()), key=lambda x: -x[2])
    out = []
    for i, (m, s, a) in enumerate(rows):
        if i == 0 or s >= min_share:
            out.append((m, round(s, 3), round(a, 2), i == 0))
    return out


def write_web(cfg=None, outdir=None, log=print):
    """web/data/v_<district>.json (+ .js for file://): for each village with a census code, its outline, the
    MWS it lists (rule above) with share and hectares, and its tehsil; plus the rule and note spec."""
    from pathlib import Path
    from .util import ROOT, slug, dump_json
    cfg = cfg or load_json(ROOT / 'config' / 'locations.json')
    outdir = Path(outdir or ROOT / 'web' / 'data')
    S = settings()
    kd = knowledge_dir()
    spec = load_json(kd / 'villages.json') if (kd / 'villages.json').exists() else {}
    written = []
    for d in cfg['districts']:
        state, district, tehs = d['state'], d['district'], d['tehsils']
        outl = {}
        for t in tehs:
            for v in load_tehsil(state, district, t):
                if v.get('id') is None:
                    continue
                o = outl.get(v['id'])
                if o:   # a village split across tehsil files: keep both rings
                    o['geom'] = '|'.join(x for x in (o['geom'], v['geom']) if x)
                    o['area_ha'] = round((o.get('area_ha') or 0) + (v.get('area_ha') or 0), 2)
                else:
                    outl[v['id']] = dict(v, tehsil=t)
        if not outl:
            continue
        pairs, info = district_pairs(state, district, tehs)
        rows = []
        for vid, inter in pairs.items():
            o = outl.get(vid) or {}
            vi = info.get(vid) or {}
            lst = village_mws(inter, S['min_share'])
            if not lst:
                continue
            c = o.get('centroid') or [None, None]
            rows.append([vid, vi.get('name') or o.get('name'), vi.get('tehsil') or o.get('tehsil'),
                         o.get('geom') or '', round(sum(inter.values()), 1),
                         [[m, s, a] for m, s, a, _ in lst], c[0], c[1]])
        rows.sort(key=lambda r: (r[2] or '', r[1] or ''))
        bundle = {'district': district, 'state': state, 'min_share': S['min_share'], 'note': spec.get('note'),
                  'cols': ['id', 'name', 'tehsil', 'geom', 'area_ha', 'mws', 'lon', 'lat'], 'villages': rows,
                  'version': spec.get('version')}
        name = f'v_{slug(district)}'
        dump_json(bundle, outdir / f'{name}.json')
        with open(outdir / f'{name}.js', 'w', encoding='utf-8') as f:
            f.write('window.SEFT_DATA=window.SEFT_DATA||{};window.SEFT_DATA[' + json.dumps(name) + ']=')
            json.dump(bundle, f, separators=(',', ':'))
            f.write(';\n')
        written.append(name)
        log(f'  {district}: {len(rows)} villages, {(outdir / (name + ".json")).stat().st_size // 1024} KB')
    return written


def fetch_pairs(state, district, tehsil, force=False, log=print):
    """mws_intersect_villages for one tehsil (data= filter: one small request), where it is not cached."""
    from .fetch import _write
    p = raw_dir(state, district, tehsil) / 'mws_intersect_villages.json'
    if p.exists() and not force:
        return p
    r = _get(f'{API_BASE}/api/{API_VERSION}/get_tehsil_data/',
             {'state': state, 'district': district, 'tehsil': tehsil, 'data': 'mws_intersect_villages'},
             headers={'X-API-Key': _key()})
    body = r.json()
    if isinstance(body, dict) and isinstance(body.get('data'), dict):
        body = body['data'].get('tehsil_data', body['data'])
    rows = body.get('mws_intersect_villages') or [] if isinstance(body, dict) else []
    _write(state, district, tehsil, 'mws_intersect_villages', rows, {}, bool(rows), source='get_tehsil_data?data=')
    log(f'  {district} / {tehsil}: {len(rows)} MWS with village intersections')
    return p


def fetch_all_pairs(cfg=None, force=False, log=print):
    n = 0
    for state, district, tehsil in iter_locations(cfg):
        try:
            if force or not (raw_dir(state, district, tehsil) / 'mws_intersect_villages.json').exists():
                fetch_pairs(state, district, tehsil, force=force, log=log)
                n += 1
        except Exception as e:
            log(f'  {district} / {tehsil}: FAILED {str(e)[:160]}')
    log(f'{n} tehsils fetched')
