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
from .util import raw_dir, load_json, knowledge_dir, iter_locations, load_locations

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
    from .store.presence import has_village_outlines
    p = raw_dir(state, district, tehsil) / FILE
    if not force and has_village_outlines(state, district, tehsil):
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
    from .store.write import after_fetch
    after_fetch(state, district, tehsil)
    return p


def fetch_all(cfg=None, force=False, log=print):
    """Village outlines for every tehsil of the worklist (called by `python -m seft.cli fetch`)."""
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
    from .store import get_store
    doc = get_store().village_outlines(state, district, tehsil)
    return (doc or {}).get('villages') or []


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


def write_web(cfg=None, outdir=None, log=print, prune=False):
    """v_<district>.json in the atlas folder (data/computed/atlas): for each village with a census code, its
    outline, the MWS it lists (rule above) with share and hectares, and its tehsil; plus the rule and note spec."""
    from pathlib import Path
    from .util import ROOT, slug, dump_json, atlas_dir
    cfg = cfg or load_locations(ROOT / 'config' / 'locations.json')
    outdir = Path(outdir or atlas_dir())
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
        pairs, info = district_pairs(state, district, tehs)
        if not outl and not pairs:
            log(f'  {district}: skipped (no village outlines and no mws_intersect_villages)')
            continue
        if not outl:
            log(f'  {district}: no village_geometries.json.gz; writing villages without outlines '
                f'(python -m seft.cli fetch --only village_geometries, then run again)')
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
                         [[m, s, a] for m, s, a, _ in lst], c[0], c[1]] + dev_row(vi.get('anty'), vi.get('fac'), spec))
        if not rows:
            log(f'  {district}: skipped (no village–MWS intersections)')
            continue
        rows.sort(key=lambda r: (r[2] or '', r[1] or ''))
        bundle = {'district': district, 'state': state, 'min_share': S['min_share'], 'note': spec.get('note'),
                  'cols': ['id', 'name', 'tehsil', 'geom', 'area_ha', 'mws', 'lon', 'lat', 'themes', 'households', 'access'],
                  'development': spec.get('development'), 'access': spec.get('access'), 'villages': rows,
                  'version': spec.get('version')}
        name = f'v_{slug(district)}'
        dump_json(bundle, outdir / f'{name}.json')
        written.append(name)
        n_out = sum(1 for r in rows if r[3])
        log(f'  {district}: {len(rows)} villages'
            f'{"" if n_out == len(rows) else f" ({n_out} with outlines)"}, '
            f'{(outdir / (name + ".json")).stat().st_size // 1024} KB')
    if prune:   # as for the district bundles: drop village bundles of districts no longer in the worklist
        keep = set(written)
        for f in outdir.glob('v_*.json'):
            if f.stem not in keep:
                f.unlink()
    return written


VILLAGE_DATASETS = ['mws_intersect_villages', 'social_economic_indicator', 'livestock', 'antyodaya',
                    'facilities_proximity']


def fetch_pairs(state, district, tehsil, force=False, log=print, datasets=None):
    """Village datasets of one tehsil (data= filter: one request for the missing ones), where not cached."""
    from .fetch import _write, _strip_secrets
    from .store.presence import dataset_present
    d = raw_dir(state, district, tehsil)
    want = [n for n in (datasets or VILLAGE_DATASETS) if force or not dataset_present(state, district, tehsil, n)]
    if not want:
        return d
    r = _get(f'{API_BASE}/api/{API_VERSION}/get_tehsil_data/',
             {'state': state, 'district': district, 'tehsil': tehsil, 'data': ','.join(want)},
             headers={'X-API-Key': _key()})
    body = _strip_secrets(r.json())
    if isinstance(body, dict) and isinstance(body.get('data'), dict):
        body = body['data'].get('tehsil_data', body['data'])
    from .fetch import parse_response
    parsed = parse_response({'data': {'tehsil_data': {n: (v if isinstance(v, list) else [v])
                                                      for n, v in (body or {}).items() if n in want}}})
    got = {}
    for n in want:
        rows, units, complete = parsed.get(n, ([], {}, False))
        _write(state, district, tehsil, n, rows, units, bool(rows) and complete, source='get_tehsil_data?data=')
        got[n] = len(rows)
    from .store.write import after_fetch
    after_fetch(state, district, tehsil)
    log(f'  {district} / {tehsil}: ' + ', '.join(f'{k} {v}' for k, v in got.items()))
    return d


def fetch_all_pairs(cfg=None, force=False, log=print):
    n = 0
    for state, district, tehsil in iter_locations(cfg):
        try:
            from .store.presence import dataset_present
            if force or any(not dataset_present(state, district, tehsil, n) for n in VILLAGE_DATASETS):
                fetch_pairs(state, district, tehsil, force=force, log=log)
                n += 1
        except Exception as e:
            log(f'  {district} / {tehsil}: FAILED {str(e)[:160]}')
    log(f'{n} tehsils fetched')


CLUSTER = {'HIGH': 2, 'MEDIUM': 1, 'LOW': 0}


def development(anty, fac, spec=None):
    """Mission Antyodaya theme ratings, household figures and facility distances of one village, with gaps
    (themes rated LOW) and far facilities (knowledge/villages.json development / access)."""
    spec = spec or (load_json(knowledge_dir() / 'villages.json') if (knowledge_dir() / 'villages.json').exists() else {})
    dev, acc = spec.get('development') or {}, spec.get('access') or {}
    anty, fac = anty or {}, fac or {}
    groups, gaps, n = [], [], 0
    for g in dev.get('groups') or []:
        rows = []
        for tid, lab in g['themes']:
            c = CLUSTER.get(str(anty.get(f'{tid}_cat_cluster') or '').upper())
            if c is None:
                continue
            n += 1
            rows.append({'id': tid, 'label': lab, 'rating': ['low', 'medium', 'high'][c]})
            if c == 0:
                gaps.append(lab)
        if rows:
            groups.append({'label': g['label'], 'themes': rows})
    hh = []
    tot = anty.get('total_hhd')
    for key, lab, of in dev.get('households') or []:
        v = anty.get(key)
        if isinstance(v, (int, float)):
            share = (v / tot) if of and tot else None
            hh.append({'label': lab, 'value': v, 'share': round(share, 3) if share is not None else None})
    far, access = [], []
    for key, lab, lim in acc.get('items') or []:
        d = fac.get(key)
        if isinstance(d, (int, float)):
            access.append({'label': lab, 'km': round(d, 1), 'far': d > lim, 'limit_km': lim})
            if d > lim:
                far.append(f'{lab.lower()} ({d:.0f} km)')
    return {'groups': groups, 'gaps': gaps, 'n_themes': n, 'households': hh, 'access': access, 'far': far}


def dev_row(anty, fac, spec):
    """Compact form for the web bundle: [theme codes in groups order], [household values], [distances]."""
    dev, acc = spec.get('development') or {}, spec.get('access') or {}
    anty, fac = anty or {}, fac or {}
    th = [CLUSTER.get(str(anty.get(f'{t}_cat_cluster') or '').upper()) for g in dev.get('groups') or [] for t, _ in g['themes']]
    hh = [anty.get(k) if isinstance(anty.get(k), (int, float)) else None for k, _, _ in dev.get('households') or []]
    ac = [round(fac[k], 1) if isinstance(fac.get(k), (int, float)) else None for k, _, _ in acc.get('items') or []]
    return [th if any(x is not None for x in th) else None, hh if any(x is not None for x in hh) else None,
            ac if any(x is not None for x in ac) else None]
