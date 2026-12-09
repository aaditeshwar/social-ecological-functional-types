"""Intervention registries: one JSON file per source in data/registries/, one record per intervention event.

build   read the CSV lists of GeoServer layers (desilted waterbodies, and optionally their zones of influence),
        fetch each layer (GeoServer port 8443: run where it is reachable), make one record per desilting row,
        drop duplicates across layers, resolve state / district / tehsil names against get_active_locations,
        and add the tehsils to the waterbody and impact locations files.
link    after the tehsils are fetched (wb-fetch), link each record to an atlas waterbody: the record's waterbody
        polygon (its representative point) or desilting point inside an atlas waterbody fragment, else the
        nearest fragment within registry_quality.link_max_m.

Record format (see knowledge/impact/README.md):
  {"id", "type", "year", "volume_m3", "waterbody": {"wb_id", "state", "district", "tehsil", "match": {...}},
   "point", "desilting_point", "location": {"state", "district", "tehsil", "status"}, "source": {...},
   "names": {...}, "implementer", "quality_flags": [...]}
"""
import csv, datetime, difflib, gzip, json, math, re
from collections import defaultdict
from pathlib import Path
from ..util import ROOT, load_json, raw_dir, slug, load_locations, examples_only

REG_DIR = ROOT / 'data' / 'registries'
IMPACT_CFG = ROOT / 'config' / 'impact'
YEAR = re.compile(r'(19|20)\d\d')
NA = {'', 'na', 'n/a', 'none', 'null', 'nan', '-'}

def settings():
    from ..util import knowledge_dir
    return load_json(knowledge_dir() / 'impact' / 'settings.json')

# ---------------------------------------------------------------- reading layers
def read_layer_list(path):
    """Rows of a layer list CSV (columns: state, district, id, layer, wfs_geojson_url; an optional `series` column
    is used to keep only waterbodies_atecf rows). Rows whose layer name ends in a dot are skipped."""
    rows = []
    with open(path, newline='', encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            r = {k.strip(): (v or '').strip() for k, v in r.items() if k}
            if not r.get('layer'): continue
            if r.get('series') and r['series'] not in ('waterbodies_atecf', 'waterbodies_zoi_atecf', 'zoi'): continue
            if r['layer'].endswith('.'): continue
            rows.append(r)
    return rows

def _fetch(url_or_path):
    if not re.match(r'^https?://', url_or_path):
        p = Path(url_or_path)
        return json.loads(gzip.open(p, 'rt', encoding='utf-8').read() if p.suffix == '.gz' else p.read_text(encoding='utf-8'))
    from ..fetch import _get
    return _get(url_or_path, {}).json()

def _num(v):
    try:
        x = float(v)
        return None if math.isnan(x) else x
    except (TypeError, ValueError):
        return None

def _txt(v):
    s = str(v).strip() if v is not None else ''
    return None if s.lower() in NA else s

def _rep_point(geom):
    if not geom: return None
    try:
        from shapely.geometry import shape
        g = shape(geom)
        if g.is_empty: return None
        p = g if g.geom_type == 'Point' else g.representative_point()
        return [round(p.x, 6), round(p.y, 6)]
    except Exception:
        return None

def records_from_layer(fc, layer, itype='desilting'):
    out = []
    for n, f in enumerate(fc.get('features', [])):
        p = f.get('properties') or {}
        m = YEAR.search(str(p.get('intervention_year') or ''))
        lat, lon = _num(p.get('desiltingpoint_lat')), _num(p.get('desiltingpoint_lon'))
        dpt = [round(lon, 6), round(lat, 6)] if lat is not None and lon is not None else None
        rid = _txt(p.get('desilt_id'))
        out.append({
            'id': f'{layer}:{rid if rid else n + 1}', 'type': itype,
            'year': int(m.group(0)) if m else None, 'year_text': _txt(p.get('intervention_year')),
            'volume_m3': _num(p.get('slit_excavated') if 'slit_excavated' in p else p.get('silt_excavated')),
            'point': _rep_point(f.get('geometry')) or dpt, 'desilting_point': dpt,
            'source_area_ha': _num(p.get('area_ored')),
            'names': {k: _txt(p.get(c)) for k, c in (('state', 'State'), ('district', 'District'), ('tehsil', 'Taluka'),
                                                       ('village', 'Village'), ('waterbody', 'waterbody_name'))},
            'implementer': _txt(p.get('name_of_ngo')),
            'source': {'layer': layer, 'record': rid, 'uid': _txt(p.get('UID')), 'mws_uid': _txt(p.get('MWS_UID')),
                       'distance_from_desilting_point_m': _num(p.get('distance_from_desilting_point'))},
            'waterbody': None, 'location': None, 'quality_flags': []})
    return out

def dedupe(records):
    """Drop records repeated across layers (old and new runs of a project): same desilting point (4 decimals),
    year and volume. The kept record lists the other layers under source.also_in."""
    seen, out = {}, []
    for r in records:
        pt = r['desilting_point'] or r['point']
        key = (round(pt[0], 4), round(pt[1], 4), r['year'], round(r['volume_m3'] or -1)) if pt else ('id', r['id'])
        if key in seen:
            seen[key]['source'].setdefault('also_in', []).append(r['source']['layer']); continue
        seen[key] = r; out.append(r)
    return out

# ---------------------------------------------------------------- names
def _norm(s):
    return re.sub(r'[\s\-_.()]+', ' ', (s or '').lower()).strip()

def _aliases():
    p = IMPACT_CFG / 'aliases.json'
    return load_json(p) if p.exists() else {'districts': {}, 'tehsils': {}}

def _best(name, labels, cutoff=0.8):
    n = _norm(name); by = {_norm(l): l for l in labels}
    if n in by: return by[n], 'exact'
    for k, l in by.items():                       # Mulshi -> Mulshi-Paud, Ahamadnagar (Ahmednagar) etc.
        if k.startswith(n + ' ') or n.startswith(k + ' '): return l, 'prefix'
    m = difflib.get_close_matches(n, list(by), n=1, cutoff=cutoff)
    return (by[m[0]], 'fuzzy') if m else (None, None)

def resolve(records, refresh_locations=False, log=print):
    """Set record['location'] = {state, district, tehsil, status} using get_active_locations and config/impact/aliases.json."""
    from ..groundtruth import active_locations
    locs = active_locations(refresh_locations, log)
    A = _aliases()
    states = {s['label']: s for s in locs}
    cache, unresolved = {}, defaultdict(int)
    for r in records:
        nm = r['names']; key = (nm.get('state'), nm.get('district'), nm.get('tehsil'))
        if key not in cache:
            st, _ = _best(nm.get('state'), list(states), 0.85)
            res = {'state': st, 'district': None, 'tehsil': None, 'status': 'state not found'}
            if st:
                dists = {d['label']: d for d in states[st]['district']}
                dn = A['districts'].get(f'{st}/{nm.get("district")}', nm.get('district'))
                dl, how = _best(dn, list(dists))
                if dl:
                    res.update(district=dl, status='tehsil not found')
                    blocks = [b['label'] for b in dists[dl]['block']] if 'block' in dists[dl] else [b['label'] for b in dists[dl]['blocks']]
                    tn = A['tehsils'].get(f'{st}/{dl}/{nm.get("tehsil")}', nm.get('tehsil'))
                    tl, how2 = _best(tn, blocks)
                    if tl: res.update(tehsil=tl, status='resolved' if how == how2 == 'exact' else f'resolved ({how}/{how2})')
                else:
                    res['status'] = 'district not found'
            cache[key] = res
        r['location'] = dict(cache[key])
        if not r['location']['tehsil']: unresolved[key] += 1
    for (s, d, t), n in sorted(unresolved.items(), key=lambda x: -x[1]):
        log(f'  unresolved: {s} / {d} / {t} ({n} records): {cache[(s, d, t)]["status"]}')
    return cache

# ---------------------------------------------------------------- zones of influence
def zoi_for(records, fc):
    """Match the zones of influence of a ZoI layer to records: the zone whose centre is nearest the record's point,
    within the zone's radius. Returns {record id: compact zone}."""
    from ..wb.layers import compact_zoi
    Z = compact_zoi(fc); out = {}
    seen = set(); zs = []
    for z in Z:                                    # identical duplicates (one per desilting row) are dropped
        k = (z.get('UID'), tuple(z.get('centre') or ()))
        if k in seen: continue
        seen.add(k); zs.append(z)
    for r in records:
        if not r['point']: continue
        best = None
        for z in zs:
            c = z.get('centre')
            if not c: continue
            d = _metres(r['point'], c)
            if d <= max(30.0, z.get('zoi') or 0) and (best is None or d < best[0]): best = (d, z)
        if best:
            z = best[1]; ndvi = {}
            for y, v in zip(z.get('years') or [], z.get('NDVI') or []):
                try: ndvi[y] = json.loads(v) if isinstance(v, str) else v
                except ValueError: pass
            out[r['id']] = {'uid': z.get('UID'), 'radius_m': z.get('zoi'), 'area_ha': z.get('zoi_area'), 'years': z.get('years'),
                            **{k: z.get(k) for k in ('cropping_intensity', 'single_cropped_area', 'single_kharif_cropped_area',
                                                     'single_non_kharif_cropped_area', 'doubly_cropped_area', 'triply_cropped_area')},
                            'total_cropable_area': z.get('total_cropable_area_ever_hydroyear_2017'), 'ndvi': ndvi,
                            'distance_m': round(best[0], 1)}
    return out

def _metres(a, b):
    k = 111320.0
    return math.hypot((a[0] - b[0]) * k * math.cos(math.radians(a[1])), (a[1] - b[1]) * k)

# ---------------------------------------------------------------- build
def build(reg_id, layers_csv, zoi_csv=None, name=None, itype='desilting', role='coverage', scope='tehsil',
          refresh_locations=False, add_locations=True, log=print):
    S = settings()
    rows = read_layer_list(layers_csv)
    recs, failed = [], []
    for r in rows:
        try:
            fc = _fetch(r['wfs_geojson_url']); rs = records_from_layer(fc, r['layer'], itype); recs.extend(rs)
            log(f'  {r["layer"]}: {len(rs)} records')
        except Exception as e:
            failed.append(r['layer']); log(f'  {r["layer"]}: FAILED {str(e)[:160]}')
    n0 = len(recs); recs = dedupe(recs)
    log(f'{n0} records from {len(rows) - len(failed)} layers; {n0 - len(recs)} duplicates across layers dropped; {len(recs)} kept')
    for r in recs:
        q = r['quality_flags']
        if r['volume_m3'] is None: q.append('volume_missing')
        if r['year'] is None: q.append('year_missing')
    resolve(recs, refresh_locations, log)
    zoi = {}
    if zoi_csv:
        by_layer, by_dist = defaultdict(list), defaultdict(list)
        for r in recs:
            by_layer[r['source']['layer'].replace('waterbodies_atecf_', '')].append(r)
            by_dist[_norm(r['names'].get('district'))].append(r)
        for z in read_layer_list(zoi_csv):
            k = z['layer'].replace('waterbodies_zoi_atecf_', '')
            # a ZoI layer may come from another run than the waterbody layer of the same name (Ahemadnagar), so
            # its zones are matched spatially against the records of the same layer name and of the same district
            cand = list({r['id']: r for r in by_layer.get(k, []) + by_dist.get(_norm(z.get('district')), [])}.values())
            try:
                got = zoi_for(cand, _fetch(z['wfs_geojson_url']))
                for rid, zz in got.items():
                    if rid not in zoi or zz['distance_m'] < zoi[rid]['distance_m']: zoi[rid] = zz
                log(f'  {z["layer"]}: {len(got)} of {len(cand)} records matched to a zone of influence')
            except Exception as e:
                log(f'  {z["layer"]}: FAILED {str(e)[:160]}')
    doc = {'registry': {'id': reg_id, 'name': name or reg_id, 'source': f'GeoServer layers listed in {Path(layers_csv).name}',
                        'version': str(datetime.date.today()), 'intervention_types': [itype],
                        'year_convention': S['year_convention'], 'layers': [r['layer'] for r in rows], 'failed_layers': failed},
           'interventions': recs}
    REG_DIR.mkdir(parents=True, exist_ok=True)
    out = REG_DIR / f'{reg_id}.json'; save(doc, out)
    if zoi:
        with gzip.open(REG_DIR / f'{reg_id}.zoi.json.gz', 'wt', encoding='utf-8') as f: json.dump(zoi, f, separators=(',', ':'))
    log(f'wrote {out} ({len(recs)} interventions)' + (f' and {reg_id}.zoi.json.gz ({len(zoi)} zones)' if zoi else ''))
    if add_locations: add_to_locations(recs, role, scope, log)
    return doc

def save(doc, path):
    Path(path).write_text(json.dumps(doc, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')

def add_to_locations(recs, role='coverage', scope='tehsil', log=print):
    """Register the resolved tehsils (or whole districts) in config/impact/locations.json with `role`, and, as
    coverage, in the modules the impact module depends on: the waterbody atlas and the watershed atlas
    (seft.util.register_locations)."""
    from ..groundtruth import active_locations
    from ..util import register_locations
    want = defaultdict(set)
    for r in recs:
        L = r.get('location') or {}
        if L.get('tehsil'): want[(L['state'], L['district'])].add(L['tehsil'])
    if scope == 'district':
        locs = {(s, d['label']): [b['label'] for b in d.get('blocks', d.get('block', []))] for s0 in active_locations() for s in [s0['label']] for d in s0['district']}
        for k in list(want): want[k] |= set(locs.get(k, []))
    return register_locations('impact', {k: sorted(v) for k, v in want.items()}, role, log=log)

# ---------------------------------------------------------------- loading and linking
def load_all(paths=None):
    paths = paths or sorted(p for p in REG_DIR.glob('*.json'))
    return [load_json(p) for p in paths if not p.name.endswith('.zoi.json')]

def _fragments(state, district, tehsils):
    from shapely.geometry import shape
    out = []
    for t in tehsils:
        from ..store import get_store
        doc = get_store().waterbody_layers(state, district, t)
        if not doc: continue
        for w in doc['waterbodies']:
            if w.get('geom'):
                try: out.append((str(w.get('UID', w.get('wb_id'))), t, shape(w['geom'])))
                except Exception: pass
    return out

def _layer_stamp(state, district, tehsil):
    """A stamp that changes when a tehsil's waterbody cache is rewritten."""
    from ..store import schema as S
    for p in (S.parquet_path('waterbody', 'static', state, district, tehsil), raw_dir(state, district, tehsil) / S.LAYERS_FILE):
        try:
            if p.exists(): return int(p.stat().st_mtime)
        except Exception: pass
    return None

def tehsil_bounds(cfg=None, log=print):
    """{(state, district, tehsil): (minx, miny, maxx, maxy)} of every tehsil of the waterbody locations with cached
    waterbodies, from its waterbody fragments. Kept in data/computed/impact/tehsil_bounds.json, keyed by the cache's
    modification time, so only new or re-fetched tehsils are read."""
    from ..util import computed_dir
    from ..store.presence import has_waterbodies
    cfg = cfg or load_locations(ROOT / 'config' / 'waterbody' / 'locations.json')
    path = computed_dir() / 'impact' / 'tehsil_bounds.json'
    old = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    out, new, n = {}, dict(old), 0          # entries of tehsils outside this run (e.g. --examples) are kept
    for d in cfg['districts']:
        for t in d['tehsils']:
            st, dn = d['state'], d['district']
            if not has_waterbodies(st, dn, t): continue
            key = f'{st}|{dn}|{t}'; stamp = _layer_stamp(st, dn, t)
            if key in old and old[key].get('stamp') == stamp and old[key].get('bounds'):
                new[key] = old[key]
            else:
                fr = _fragments(st, dn, [t]); n += 1
                if not fr: continue
                xs = [g.bounds for _, _, g in fr]
                new[key] = {'stamp': stamp, 'bounds': [min(b[0] for b in xs), min(b[1] for b in xs), max(b[2] for b in xs), max(b[3] for b in xs)]}
            out[(st, dn, t)] = tuple(new[key]['bounds'])
    if n:
        path.parent.mkdir(parents=True, exist_ok=True); path.write_text(json.dumps(new, indent=0), encoding='utf-8')
    if n: log(f'  tehsil bounds: {n} tehsil(s) read, {len(out)} cached in all')
    return out

def link(doc, cfg=None, bodies=None, log=print):
    """Fill record['waterbody'] by geometry: a record's point inside a cached waterbody fragment, else the nearest
    fragment within link_max_m, over every tehsil of the waterbody locations with cached waterbodies (whatever the
    record's state, district and tehsil names say). Names are a check: a link outside the named district is noted in
    record['link_note']. Records whose points fall near no cached tehsil keep their earlier link (so that linking with
    part of the cache, e.g. --examples, does not mark them unlinked). bodies: seft.wb.build records (to map a fragment to
    its merged atlas waterbody, its type and whether it passed the size floor)."""
    from shapely.geometry import Point
    from shapely.strtree import STRtree
    from ..wb.build import build_tehsil
    from ..util import knowledge_dir
    S = settings(); Q = S['registry_quality']
    types = load_json(knowledge_dir() / 'waterbody' / 'types.json'); scope = {t['id'] for t in types['types'] if t['in_scope']}
    cfg = cfg or load_locations(ROOT / 'config' / 'waterbody' / 'locations.json')
    BB = tehsil_bounds(cfg, log)
    pad = Q['link_max_m'] / 111000 * 1.5                     # degrees: a point just outside a tehsil can still link
    def near(pt):
        x, y = pt
        return [k for k, b in BB.items() if b[0] - pad <= x <= b[2] + pad and b[1] - pad <= y <= b[3] + pad]
    stats = defaultdict(int)
    todo, want = [], set()
    for r in doc['interventions']:
        pts = [p for p in (r.get('point'), r.get('desilting_point')) if p]
        ks = sorted({k for p in pts for k in near(p)})
        if not ks: stats['not near a cached tehsil'] += 1; continue
        todo.append((r, pts)); want.update(ks)
    if not todo:
        log('  linking: ' + ', '.join(f'{k} {v}' for k, v in stats.items())); return stats
    frags, fmap = [], {}
    bydist = defaultdict(list)
    for st, dn, t in sorted(want): bydist[(st, dn)].append(t)
    for (st, dn), tehs in sorted(bydist.items()):
        for fid, teh, g in _fragments(st, dn, tehs): frags.append((fid, (st, dn, teh), g))
        Bs = [b for b in (bodies or []) if b.get('district') == dn and b.get('tehsil') in tehs] or \
             [b for t in tehs for b in build_tehsil(st, dn, t, types, log=lambda *a: None)[0]]
        for b in Bs:
            for fid in b.get('fragment_ids') or []: fmap.setdefault((st, dn, str(fid)), b)
    tree = STRtree([g for _, _, g in frags])
    cached = set(BB)
    for r, pts in todo:
        hit = None
        for pt in pts:
            P = Point(*pt); idx = [i for i in tree.query(P) if frags[i][2].contains(P)]
            if idx: hit = (idx[0], 0.0, 'point_in_polygon'); break
        if not hit:
            P = Point(*pts[0]); i = int(tree.nearest(P)); dm = frags[i][2].distance(P) * 111000
            if dm <= Q['link_max_m']: hit = (i, dm, 'nearest')
        if not hit:
            # A bounding box is coarse: the point may lie in a neighbouring tehsil that is not cached. Mark the record
            # unlinked only when its own (named) tehsil is cached; otherwise leave it, and any earlier link, as it was.
            L = r.get('location') or {}; prev = r.get('waterbody') or {}
            if (L.get('state'), L.get('district'), L.get('tehsil')) in cached and not (
                    prev.get('wb_id') and (prev.get('state'), prev.get('district'), prev.get('tehsil')) not in cached):
                for k in ('match_far', 'type_out_of_scope', 'below_min_area'):
                    if k in r['quality_flags']: r['quality_flags'].remove(k)
                r.pop('link_note', None)
                r['waterbody'] = None
                if 'unlinked' not in r['quality_flags']: r['quality_flags'].append('unlinked')
                stats['unlinked'] += 1
            else:
                stats['no waterbody within reach in the cached tehsils (left as it was)'] += 1
            continue
        for k in ('match_far', 'type_out_of_scope', 'below_min_area', 'unlinked'):
            if k in r['quality_flags']: r['quality_flags'].remove(k)
        r.pop('link_note', None)
        fid, (st, dn, teh), _ = frags[hit[0]]; b = fmap.get((st, dn, fid))
        r['waterbody'] = {'wb_id': b['wb_id'] if b else None, 'fragment_id': fid, 'state': st, 'district': dn, 'tehsil': b['tehsil'] if b else teh,
                          'type': b.get('type') if b else None, 'area_ha': b.get('area_ha') if b else None,
                          'match': {'method': hit[2], 'distance_m': round(hit[1], 1)}}
        L = r.get('location') or {}
        if L.get('district') and (L.get('state'), L.get('district')) != (st, dn):
            r['link_note'] = f"named {L.get('district')}, {L.get('state')}; the point lies in {dn}, {st}"; stats['outside the named district'] += 1
        elif not L.get('district'):
            stats['linked without a resolved district'] += 1
        if hit[1] > Q['match_far_m']: r['quality_flags'].append('match_far')
        if not b: r['quality_flags'].append('below_min_area'); stats['below min area'] += 1; continue
        if b.get('type') not in scope: r['quality_flags'].append('type_out_of_scope')
        if r['volume_m3'] and b.get('area_ha') and r['volume_m3'] / (b['area_ha'] * 1e4) > Q['max_depth_m'] and 'volume_implausible' not in r['quality_flags']:
            r['quality_flags'].append('volume_implausible')
        stats['linked'] += 1
    nolo = sum(1 for r in doc['interventions'] if not (r.get('location') or {}).get('district'))
    if nolo: stats['location unresolved'] = nolo
    log('  linking: ' + ', '.join(f'{k} {v}' for k, v in stats.items()))
    return stats
