"""Flat tables, places and a column schema over a Session's saved results.

Session.places()  -> the cached states, districts and tehsils.
Session.table()   -> one frame of micro-watersheds or waterbodies across places, at grain entity, year or season,
                     optionally with SEFT condition outcomes as columns.
Session.schema()  -> the columns of that table: dtype, unit, label, description, group, categories, expression.

Built from the same records as analyse() and data(); nothing is scored again here.
"""
import difflib
import json
from pathlib import Path

import numpy as np

from seft.util import slug, load_json, set_data_root

from .errors import CacheMiss, UnknownEntity, UnknownColumn
from .present import dump_mws, dump_waterbody, jsonable

GRAINS = ('entity', 'year', 'season')
SEASONS = ('kharif', 'rabi', 'zaid')
TABLE_KINDS = ('mws', 'waterbody')
FORMATS = ('arrow', 'polars', 'pandas', 'rows')

YEAR_NOTE = ("year is the agricultural year keyed by its first calendar year: 2017 is 2017-18. CoRE Stack datasets "
             "with agricultural-year labels (_2017-2018: cropping intensity, water balance, surface water) are placed "
             "on their first year; datasets with calendar-year labels (_2017: land use, kharif drought, NREGA works) "
             "are placed on the agricultural year that starts in that calendar year.")

# Dataset namespaces of an MWS record (seft.load ALIASES): label, and unit by field (default by namespace).
NAMESPACES = {
    'hydro': ('Water balance, yearly (CoRE Stack hydrological_annual)', 'mm',
              {'welldepth': 'm', 'g': 'mm'}),
    'hseas': ('Water balance by season (CoRE Stack hydrological_seasonal)', 'mm', {}),
    'lulc': ('Land use and land cover, yearly (CoRE Stack lulc_vector)', 'ha', {}),
    'ci': ('Cropping intensity and cropped areas, yearly (CoRE Stack croppingIntensity_annual)', 'ha',
           {'cropping_intensity': None}),
    'drought': ('Kharif drought, yearly (CoRE Stack croppingDrought_kharif)', 'weeks',
                {'kharif_cropped_area': 'ha', 'kharif_cropped': None}),
    'swb': ('Surface water bodies, yearly (CoRE Stack surfaceWaterBodies_annual)', 'ha', {}),
    'nrega': ('NREGA works by category, yearly (CoRE Stack nrega_annual)', 'works', {}),
}
SEASONAL = {'hseas': ('precipitation', 'et', 'runoff', 'delta_g', 'g'),
            'swb': ('area',)}     # swb.kharif_area, swb.rabi_area, swb.zaid_area
WB_SERIES = {'water_area': ('Area holding water in the year', 'ha'),
             'k': ('Share of the full extent holding water in kharif', '%'),
             'kr': ('Share of the full extent holding water through kharif and rabi', '%'),
             'krz': ('Share of the full extent holding water through kharif, rabi and zaid', '%')}
CONDITION_FIELDS = ('holds', 'status', 'intensity', 'severity', 'posterior')
MAX_CATEGORIES = 40


# ---------------------------------------------------------------------------------------------------- places
def cached_places(session):
    """Rows {state, district, tehsil, mws, waterbody}: every tehsil with data in session.data_dir."""
    set_data_root(session.data_dir)
    root = Path(session.data_dir)
    pairs = {}                                     # (state_slug, district_slug) -> (state, district) labels
    for d in sorted((root / 'store' / 'mws' / 'static').glob('state=*/district=*')):
        pairs.setdefault((d.parent.name[6:], d.name[9:]), None)
    for d in sorted((root / 'raw').glob('*/*')):
        if d.is_dir() and any((t / 'lulc_vector.json').exists() for t in d.iterdir() if t.is_dir()):
            pairs.setdefault((d.parent.name, d.name), None)
    rows = []
    for (ss, ds) in sorted(pairs):
        state, district = _labels(root, ss, ds)
        try:
            mws_t = session._cached_tehsils(state, district, 'mws')
        except Exception:
            mws_t = []
        try:
            wb_t = set(session._cached_tehsils(state, district, 'waterbody'))
        except Exception:
            wb_t = set()
        for t in mws_t:
            rows.append({'state': state, 'district': district, 'tehsil': t, 'mws': True, 'waterbody': t in wb_t})
    return rows


def _labels(root, ss, ds):
    """Official state and district names for a cache folder pair."""
    for f in sorted((root / 'store' / 'tehsil' / 'static' / f'state={ss}' / f'district={ds}').glob('*.parquet'))[:1]:
        try:
            from seft.store.read import _read_table
            r = _read_table(f, columns=['state', 'district']).to_pylist()
            if r and r[0].get('state') and r[0].get('district'):
                return r[0]['state'], r[0]['district']
        except Exception:
            pass
    base = root / 'raw' / ss / ds
    if base.is_dir():
        for t in sorted(base.iterdir()):
            p = t / 'lulc_vector.json'
            if p.exists():
                try:
                    o = load_json(p)
                    if o.get('state') and o.get('district'):
                        return o['state'], o['district']
                except Exception:
                    pass
    return ss.replace('_', ' ').title(), ds.replace('_', ' ').title()


def resolve_places(session, places, kind='mws', fetch=False):
    """{(state, district): set of tehsils or None (= every cached tehsil)} for table().

    places: None (everything cached), or one or a list of: a state, district or tehsil name; (state, district);
    (state, district, tehsil). Names are matched to the cache without regard to case, spaces or underscores.
    With fetch=True an exact (state, district[, tehsil]) that is not cached yet is passed on to be fetched."""
    have = [r for r in cached_places(session) if kind == 'mws' or r['waterbody']]
    if places is None:
        out = {}
        for r in have:
            out.setdefault((r['state'], r['district']), None)
        if not out:
            raise CacheMiss(f'nothing is cached under {session.data_dir}' +
                            (' for waterbodies' if kind == 'waterbody' else ''))
        return out
    if isinstance(places, (str, tuple)):
        places = [places]
    out = {}
    for p in places:
        for key, ts in _resolve_one(p, have, kind, fetch, session).items():
            if ts is None or (key in out and out[key] is None):
                out[key] = None                    # the whole district wins over some of its tehsils
            else:
                out.setdefault(key, set()).update(ts)
    return out


def _n(x):
    return slug(str(x)) if x is not None else None


def _resolve_one(p, have, kind, fetch, session):
    what = 'waterbody layers' if kind == 'waterbody' else 'micro-watershed data'
    if isinstance(p, list):
        p = tuple(p)
    if isinstance(p, str):
        n = _n(p)
        for level in ('district', 'tehsil', 'state'):
            hit = [r for r in have if _n(r[level]) == n]
            if not hit:
                continue
            groups = {}
            for r in hit:
                groups.setdefault((r['state'], r['district']), set()).add(r['tehsil'])
            if level == 'district' and len(groups) > 1:
                raise UnknownEntity(f'{p!r} is a district in more than one state: ' +
                                    ', '.join(repr(k) for k in sorted(groups)) + '. Pass (state, district).')
            if level == 'tehsil':
                return groups
            return {k: None for k in groups}
        raise CacheMiss(_miss_message((p,), have, what))
    if not isinstance(p, tuple) or len(p) not in (2, 3):
        raise UnknownEntity(f'a place is a name, (state, district) or (state, district, tehsil), not {p!r}')
    ns = [_n(x) for x in p]
    hit = [r for r in have if _n(r['state']) == ns[0] and _n(r['district']) == ns[1]
           and (len(p) == 2 or _n(r['tehsil']) == ns[2])]
    if hit:
        k = (hit[0]['state'], hit[0]['district'])
        return {k: None if len(p) == 2 else {hit[0]['tehsil']}}
    if fetch:
        known = session._tehsils(p[0], p[1])          # raises UnknownEntity for names outside the CoRE Stack list
        if len(p) == 3 and p[2] not in known:
            raise UnknownEntity(f'tehsil {p[2]!r} is not in {p[0]}/{p[1]}; tehsils: {", ".join(known)}')
        return {(p[0], p[1]): None if len(p) == 2 else {p[2]}}
    raise CacheMiss(_miss_message(p, have, what))


def _miss_message(p, have, what):
    asked = p[0] if len(p) == 1 else p
    shape = {1: 'a place name', 2: 'a (state, district)', 3: 'a (state, district, tehsil)'}[len(p)]
    names = [_n(x) for x in p]
    # places that contain every name given, at any level: ('Pune', 'Pune') -> ('Maharashtra', 'Pune')
    sugg = []
    for r in have:
        levels = [_n(r['state']), _n(r['district']), _n(r['tehsil'])]
        if all(n in levels for n in names):
            k = (r['state'], r['district']) if len(p) < 3 or names[-1] != levels[2] else (r['state'], r['district'], r['tehsil'])
            if k not in sugg:
                sugg.append(k)
    if not sugg and len(p) > 1 and any(_n(r['state']) == names[0] for r in have):
        # the state is cached but not this district (or tehsil): list what the state has
        dists = sorted({r['district'] for r in have if _n(r['state']) == names[0]})
        return (f'{asked!r}: {p[1]!r} is not cached for {p[0]}. Cached districts of {p[0]}: {", ".join(dists)}. '
                'Pass fetch=True with the exact CoRE Stack names to fetch it.')
    if not sugg:
        vocab = {}
        for r in have:
            for level in ('state', 'district', 'tehsil'):
                vocab.setdefault(_n(r[level]), (level, r))
        for n in names:
            for m in difflib.get_close_matches(n, list(vocab), n=3, cutoff=0.7):
                level, r = vocab[m]
                k = (r['state'],) if level == 'state' else (r['state'], r['district']) if level == 'district' else \
                    (r['state'], r['district'], r['tehsil'])
                if k not in sugg:
                    sugg.append(k)
    cached = sorted({(r['state'], r['district']) for r in have})
    msg = f'{asked!r} is not {shape} with {what} in the cache.'
    if sugg:
        msg += ' Did you mean ' + ' or '.join(repr(s if len(s) > 1 else s[0]) for s in sugg[:4]) + '?'
    msg += ' Cached: ' + ', '.join(f'{s}/{d}' for s, d in cached[:30]) + (' …' if len(cached) > 30 else '') + \
           '. Session.places() lists every cached tehsil; fetch=True with (state, district) fetches a new one.'
    return msg


# ---------------------------------------------------------------------------------------------------- tables
TABLE_FORMAT = 2         # 2: series variables of variables.json on the year grain


def build_table(session, kind, places, grain, conditions, fetch, meta):
    """pyarrow.Table over the places asked for: one district at a time, from a saved table when it is current."""
    import pyarrow as pa
    kind = {'wb': 'waterbody'}.get(kind, kind)
    if kind not in TABLE_KINDS:
        raise UnknownEntity(f'kind must be one of {TABLE_KINDS} (or "wb"), not {kind!r}')
    if grain not in GRAINS:
        raise UnknownEntity(f'grain must be one of {GRAINS}, not {grain!r}')
    if kind == 'waterbody' and grain == 'season':
        raise UnknownEntity('waterbodies have no season grain: k, kr and krz on the year grain are the seasonal '
                            'water shares (kharif; kharif and rabi; kharif, rabi and zaid)')
    want = resolve_places(session, places, kind, fetch)
    session._activate()
    parts = []
    for (state, district), tehsils in want.items():
        if fetch and tehsils:
            have = set(session._cached_tehsils(state, district, 'mws' if kind == 'mws' else 'waterbody'))
            missing = sorted(t for t in tehsils if t not in have)
            if missing:
                session.fetch_tehsils(state, district, missing, include='waterbody' if kind == 'waterbody' else None)
        t = _district_table(session, kind, state, district, grain, conditions)
        if tehsils and t.num_rows:
            col = 'tehsils' if kind == 'mws' else 'tehsil'
            vals = t.column(col).to_pylist()
            mask = [bool(set(v or []) & tehsils) if kind == 'mws' else v in tehsils for v in vals]
            t = t.filter(pa.array(mask))
        if t.num_rows:
            parts.append(t)
    if not parts:
        return to_arrow([], meta)
    tbl = parts[0] if len(parts) == 1 else pa.concat_tables(parts, promote_options='permissive')
    return tbl.replace_schema_metadata(meta)


def _district_table(session, kind, state, district, grain, conditions):
    """Every MWS or waterbody of one district as a table. Saved next to the district's results
    (computed/<state>/<district>/table_*.parquet) and reused while those results and this library are unchanged."""
    import hashlib
    import pyarrow.parquet as pq
    from seft import computed as CP
    part = 'mws' if kind == 'mws' else 'waterbody'
    name = f"table_{kind}_{grain}{'_conditions' if conditions else ''}.parquet"

    def digest():
        st = CP.saved_stamp(state, district, part)
        if not st:
            return None
        st = {k: v for k, v in st.items() if k not in ('computed', 'by')}
        h = hashlib.sha1(json.dumps([st, session.library_version, TABLE_FORMAT], sort_keys=True,
                                    default=str).encode()).hexdigest()
        return h

    path = CP.district_dir(state, district) / name
    forced = session._forced(part, (state, district))
    if not forced and path.exists():
        tehs = session._cached_tehsils(state, district, part)
        saved = CP.saved_stamp(state, district, part)
        if tehs and saved and CP.why_stale(saved, CP.stamp(state, district, tehs, part, session.knowledge_dir)) is None:
            try:
                t = pq.read_table(path)
                if (t.schema.metadata or {}).get(b'digest', b'').decode() == digest():
                    return t
            except Exception:
                pass
    kn = session._knowledge()
    versions = session._versions()
    rows = []
    if kind == 'mws':
        for r in session._district_mws(state, district)[0]:
            rows.extend(_mws_rows(r, kn, versions, grain, conditions))
    else:
        from seft.wb.score import load_knowledge
        K = load_knowledge()
        for b in session._district_wb(state, district):
            rows.extend(_wb_rows(b, K, versions, grain, conditions))
    d = digest()
    t = to_arrow(rows, {'digest': d or ''})
    if d:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            from seft.util import tmp_path
            tmp = tmp_path(path)
            pq.write_table(t, tmp)
            tmp.replace(path)
        except OSError:
            pass
    return t


_DROP = ('kind', 'id', 'uid', 'library_version', 'knowledge_version')


def _scope(base, key):
    """Identity, context and share columns repeated on every row of the year and season grains."""
    keep = {k: base.get(k) for k in (key, 'state', 'district', 'tehsil', 'tehsils')}
    for k, v in base.items():
        if k.startswith(('ctx_', 'share_')) or k == 'dominant_system':
            keep[k] = v
    return keep


def _mws_rows(r, kn, versions, grain, conditions):
    base = dump_mws(r, kn['V'], kn['A'], kn['C'], versions)
    base = {'mws_id': base['id'], **{k: v for k, v in base.items() if k not in _DROP}}
    if conditions:
        base.update(_mws_conditions(r))
    if grain == 'entity':
        return [base]
    from seft.load import YEARS
    years = [int(y) for y in YEARS]
    env = r.get('env') or {}
    scope = _scope(base, 'mws_id')
    if conditions:
        scope.update({k: v for k, v in base.items() if '__' in k or k == 'signals_on'})
    out = []
    if grain == 'year':
        series = {}
        # the series SEFT derives (variables.json, series: true; crop_ts, irr_ts, dbl_ts), under their ids.
        # A series variable that is one value for the whole record (nrega_present, a 0/1 flag) is not a series
        # here and stays off the year grain.
        for v in kn['V']:
            a = env.get(v['id']) if v.get('series') else None
            if isinstance(a, np.ndarray) and a.shape == (len(years),):
                series[v['id']] = a
        for ns in NAMESPACES:
            block = env.get(ns)
            if not isinstance(block, dict):
                continue
            for f, a in block.items():
                if isinstance(a, np.ndarray) and a.shape == (len(years),):
                    series[f'{ns}.{f}'] = a
        for i, y in enumerate(years):
            row = dict(scope, year=y)
            for k, a in series.items():
                row[k] = jsonable(float(a[i]))
            out.append(row)
        return out
    for i, y in enumerate(years):
        for s in SEASONS:
            row = dict(scope, year=y, season=s)
            for ns, fields in SEASONAL.items():
                block = env.get(ns) or {}
                for f in fields:
                    a = block.get(f'{f}_{s}') if ns == 'hseas' else block.get(f'{s}_{f}')
                    row[f'{ns}.{f}'] = jsonable(float(a[i])) if isinstance(a, np.ndarray) and a.shape == (len(years),) \
                        else None
            out.append(row)
    return out


def _mws_conditions(r):
    out = {}
    for group in ('stress', 'pathways'):
        for cid, c in sorted((r.get(group) or {}).items()):
            st = c.get('status')
            out[f'{cid}__holds'] = None if st in (None, 'unknown') else st == 'triggered'
            out[f'{cid}__status'] = st
            out[f'{cid}__intensity'] = jsonable(c.get('intensity'))
            out[f'{cid}__severity'] = c.get('severity')
            out[f'{cid}__posterior'] = jsonable(c.get('posterior'))
    sig = r.get('signals') or {}
    out['signals_on'] = [{'id': k, 'kind': v.get('kind'), 'grade': jsonable(v.get('grade'))}
                         for k, v in sorted(sig.items()) if v.get('on')]
    return out


def _wb_rows(b, K, versions, grain, conditions):
    base = dump_waterbody(b, K, versions)
    base = {'wb_id': base['id'], **{k: v for k, v in base.items() if k not in _DROP}}
    if conditions:
        for cid, c in sorted((b.get('rules') or {}).items()):
            st = c.get('status')
            base[f'{cid}__holds'] = None if st in (None, 'unknown') else st == 'triggered'
            base[f'{cid}__status'] = st
            base[f'{cid}__intensity'] = jsonable(c.get('intensity'))
        base['signals_on'] = [{'id': k, 'kind': 'signal', 'grade': jsonable(v)}
                              for k, v in sorted((b.get('signals') or {}).items()) if v]
    if grain == 'entity':
        return [base]
    years = [int(y) for y in (b.get('years') or [])]
    scope = {k: base.get(k) for k in ('wb_id', 'state', 'district', 'tehsil', 'type', 'status', 'home_mws')}
    for k, v in base.items():
        if k.startswith(('ctx_', 'share_')):
            scope[k] = v
    if conditions:
        scope.update({k: v for k, v in base.items() if '__' in k or k == 'signals_on'})
    out = []
    for i, y in enumerate(years):
        row = dict(scope, year=y)
        for k in WB_SERIES:
            a = b.get(k)
            row[k] = jsonable(float(a[i])) if a is not None and len(a) == len(years) and a[i] is not None else None
        out.append(row)
    return out


def to_arrow(rows, meta):
    import pyarrow as pa
    if not rows:
        return pa.table({}).replace_schema_metadata(meta)
    cols = {}
    for r in rows:
        for k in r:
            cols.setdefault(k, None)
    data = {k: [r.get(k) for r in rows] for k in cols}
    arrays = {}
    for k, v in data.items():
        try:
            arrays[k] = pa.array(v)
        except (pa.ArrowInvalid, pa.ArrowTypeError):
            # mixed types (a number in one row, a string in another): keep the column as text
            arrays[k] = pa.array([None if x is None else (json.dumps(x) if isinstance(x, (dict, list)) else str(x))
                                  for x in v], pa.string())
    return pa.table(arrays).replace_schema_metadata(meta)


def convert(tbl, as_):
    if as_ == 'arrow':
        return tbl
    if as_ == 'polars':
        import polars as pl
        return pl.from_arrow(tbl)
    if as_ == 'pandas':
        return tbl.to_pandas()
    return tbl.to_pylist()


def select_columns(tbl, columns, kind, grain):
    """Keep the columns asked for (plus the keys); unknown names raise with the nearest valid names."""
    keys = [k for k in ('mws_id', 'wb_id', 'state', 'district', 'tehsil', 'year', 'season') if k in tbl.column_names]
    missing = [c for c in columns if c not in tbl.column_names]
    if missing:
        raise UnknownColumn(column_hint(missing, tbl.column_names, kind, grain, values=_categories(tbl)))
    return tbl.select(keys + [c for c in columns if c not in keys])


def _categories(tbl):
    """{value: column} for the text columns with few distinct values (ctx_*, dominant_system, type, status)."""
    out = {}
    for f in tbl.schema:
        if str(f.type) not in ('string', 'large_string') or f.name in ('mws_id', 'wb_id', 'home_mws'):
            continue
        vals = {x for x in tbl.column(f.name).to_pylist() if x is not None}
        if 0 < len(vals) <= MAX_CATEGORIES:
            for v in vals:
                out.setdefault(str(v), f.name)
    return out


def column_hint(missing, names, kind, grain, labels=None, values=None):
    lines = []
    for c in missing:
        if values and c in values:
            lines.append(f"  {c}: a value of column {values[c]!r}, not a column; filter on {values[c]} == {c!r}")
            continue
        near = difflib.get_close_matches(c, names, n=4, cutoff=0.6)
        if labels:
            words = set(c.lower().replace('.', ' ').replace('_', ' ').split())
            by_label = [n for n, lab in labels.items()
                        if words and words <= set((lab or '').lower().replace('-', ' ').replace(',', ' ').split())]
            near += [n for n in by_label if n not in near][:3]
        other = [g for g in GRAINS if g != grain and c in _grain_names(kind, g)]
        bit = f'  {c}: ' + (f'nearest: {", ".join(near)}' if near else 'no close match')
        if other:
            bit += f' (it is a column of grain={other[0]!r})'
        lines.append(bit)
    return f'unknown column(s) for kind={kind!r}, grain={grain!r}:\n' + '\n'.join(lines) + \
        '\nSession.schema(kind, grain) lists every column with its label, unit and categories.'


def _grain_names(kind, grain):
    if kind == 'waterbody':
        return set(WB_SERIES) | {'year'} if grain == 'year' else set()
    if grain == 'year':
        return {'year'} | {f'{ns}.{f}' for ns in NAMESPACES for f in ('precipitation', 'et', 'runoff', 'delta_g',
                                                                         'g', 'welldepth', 'moderate', 'severe',
                                                                         'mild', 'dry_spell', 'cropping_intensity')}
    if grain == 'season':
        return {'season', 'year'} | {f'hseas.{f}' for f in SEASONAL['hseas']} | {'swb.area'}
    return set()


# ---------------------------------------------------------------------------------------------------- schema
def schema_rows(session, kind, grain, tbl):
    """One dict per column of tbl: name, dtype, unit, label, description, group, values, expr, source."""
    session._activate()
    kn = session._knowledge()
    V = {v['id']: v for v in kn['V']}
    C = {d['id']: d for d in (kn['C'].get('dimensions') or [])}
    A = {a['id']: a for a in (kn['A'].get('archetypes') or [])}
    WV = {}
    if kind == 'waterbody':
        from seft.wb.score import load_knowledge
        WV = {v['id']: v for v in ((load_knowledge().get('variables') or {}).get('variables') or [])}
    out = []
    for field in tbl.schema:
        name = field.name
        d = {'name': name, 'dtype': str(field.type), 'unit': None, 'label': None, 'description': None,
             'group': None, 'values': None, 'expr': None, 'source': None}
        v = V.get(name) or WV.get(name)
        if name in ('mws_id', 'wb_id', 'state', 'district', 'tehsil', 'tehsils', 'home_mws'):
            d['group'] = 'identity'
            d['label'] = {'mws_id': 'Micro-watershed id (CoRE Stack uid)', 'wb_id': 'Waterbody id (CoRE Stack UID)',
                          'tehsils': 'Every tehsil the micro-watershed touches; tehsil is the main one',
                          'home_mws': 'Micro-watershed holding the waterbody centre'}.get(name, name.title())
        elif name == 'year':
            d.update(group='time', label='Agricultural year (first calendar year)', description=YEAR_NOTE)
        elif name == 'season':
            d.update(group='time', label='Season', description='kharif (monsoon), rabi (winter), zaid (summer)')
        elif name.startswith('ctx_') and name[4:] in C:
            c = C[name[4:]]
            d.update(group='context', label=c.get('label'), description=c.get('note'),
                     source='knowledge/contexts.json',
                     expr='; '.join(f"{k['id']}: {k.get('expr')}" for k in c.get('classes') or [] if k.get('expr')) or None)
        elif name.startswith('share_') and name[6:] in A:
            a = A[name[6:]]
            d.update(group='system share', unit='share 0-1', label=f"Share of {a.get('label')}",
                     description=a.get('description'), expr=a.get('share'), source='knowledge/archetypes.json')
        elif name == 'dominant_system':
            d.update(group='system share', label='Production system with the largest share')
        elif '__' in name:
            cid, f = name.rsplit('__', 1)
            d.update(group='condition', label=f'{cid}: {f}',
                     description={'holds': 'True when the condition is triggered; null when it cannot be judged',
                                  'status': 'triggered, not triggered, not applicable or unknown',
                                  'intensity': '0-100 strength of the evidence',
                                  'severity': 'moderate or severe when triggered',
                                  'posterior': 'Probability after community answers (prior when none)'}.get(f),
                     source='SEFT rules (knowledge/taxonomy.json, signals.json)' if kind == 'mws'
                     else 'SEFT waterbody rules (knowledge/waterbody/)')
        elif name == 'signals_on':
            d.update(group='condition', label='Signals that fired, with their grade (0.5 at the threshold, 1 at severe)')
        elif v:
            d.update(group=v.get('group'), unit=v.get('unit'), label=v.get('label'),
                     description=v.get('description') or v.get('note'), expr=v.get('expr'),
                     source='knowledge/waterbody/variables.json' if name in WV and name not in V
                     else 'knowledge/variables.json')
        elif kind == 'waterbody' and name in WB_SERIES:
            d.update(group='water presence', label=WB_SERIES[name][0], unit=WB_SERIES[name][1])
        elif '.' in name and name.split('.', 1)[0] in NAMESPACES:
            ns, f = name.split('.', 1)
            lab, unit, by = NAMESPACES[ns]
            d.update(group=ns, label=f"{lab}: {f.replace('_', ' ')}", unit=by.get(f, unit),
                     source=f'CoRE Stack dataset alias {ns}', expr=name)
        if d['dtype'] in ('string', 'large_string') or name.startswith('ctx_'):
            vals = sorted({x for x in tbl.column(name).to_pylist() if x is not None}, key=str)
            if 0 < len(vals) <= MAX_CATEGORIES and name not in ('mws_id', 'wb_id', 'home_mws'):
                d['values'] = vals
        out.append(d)
    return out
