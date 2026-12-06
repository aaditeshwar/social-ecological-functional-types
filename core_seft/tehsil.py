"""Every micro-watershed, village or waterbody of one tehsil in one call: the stress and rule outputs, their
intensities, the intro note and the fields the note is written from (Session.tehsil_entities).

Each row is built by the same functions as analyse() for one unit (present.py, village.py, intro_notes.py), from
the district's saved results, so a row matches the corresponding analyse() result. Questions, Commons Connect
forms and intervention suggestions are left out; call analyse() for one unit to get them.
"""
import re

from seft.intro_notes import render, rules as note_rules, mws_env, wb_env

from .present import (jsonable, _notes_and_stresses, _signals, _mix, _context, _production_systems,
                      present_schemes, present_wb_schemes, _rule_on)

_IDENT = re.compile(r'[A-Za-z_][A-Za-z0-9_.]*')
_SKIP = {'and', 'or', 'not', 'in', 'is', 'if', 'else', 'true', 'false', 'True', 'False', 'None', 'null',
         'min', 'max', 'abs', 'round', 'len', 'any', 'all', 'sum'}


def note_keys(spec):
    """The env fields a note spec reads: placeholders in its texts and names in its `when` expressions."""
    keys = set()
    for r in (spec or {}).get('main', []) + (spec or {}).get('add', []):
        keys.update(re.findall(r'\{(\w+)\}', r.get('text') or ''))
        when = re.sub(r"'[^']*'|\"[^\"]*\"", '', str(r.get('when') or ''))
        keys.update(k for k in _IDENT.findall(when) if k not in _SKIP)
    return keys


def note_fields(spec, env, keys=None):
    """The values the note was written from: {field: value} for the fields the spec reads (ctx.<dim> as ctx)."""
    keys = keys if keys is not None else note_keys(spec)
    out = {}
    for k in sorted(keys):
        head = k.split('.')[0]
        if head in env and head not in out:
            out[head] = env[head]
    return jsonable(out)


def _header(session, kind, state, district, tehsil, rows):
    v = session._versions()
    return {'kind': kind, 'state': state, 'district': district, 'tehsil': tehsil,
            'library_version': v['library'], 'knowledge_version': v['knowledge'], 'n': len(rows), 'entities': rows}


# ------------------------------------------------------------------ micro-watersheds

def mws_row(r, kn, spec, keys, district):
    """One MWS: identity, intro note and its fields, stresses (pathway level and observed), signals, mix, context."""
    from .village import atlas_link
    used = set()
    for res in (r.get('stress') or {}).values():
        used.update(res.get('signals_on') or []); used.update(res.get('signals_unknown') or [])
    notes, observed, pathways = _notes_and_stresses(r, kn['G'], kn['T'], 'summary')
    env = mws_env(r, kn['A'], kn['C'], kn['T'])
    area = r.get('area')
    return {
        'uid': str(r['uid']), 'tehsil': r.get('tehsil'), 'tehsils': list(r.get('tehsils') or []),
        'area_ha': jsonable(area), 'n_villages': r.get('n_villages'),
        'intro_note': render(spec, env) or None, 'note_fields': note_fields(spec, env, keys),
        'observed_stresses': observed,          # present ones: id, label, status, intensity, severity, posterior, band
        'pathways': pathways,                   # stress rules: status, intensity, severity, signals_on, signals_unknown
        'signals': _signals(r, kn['S'], used, 'summary'),
        'notes': notes,
        'mix': _mix(r, kn['A']), 'context': _context(r, kn['C']),
        'production_systems': _production_systems(r, kn['T']),
        'schemes': [{'id': s['id'], 'name': s['name']} for s in present_schemes(r.get('schemes'), kn['SC'])],
        'atlas': atlas_link('mws', district, r['uid']),
    }


def _mws_touching(session, state, district, tehsil, fetch=True):
    """MWS records that touch this tehsil. Uses the parquet tehsil filter when the district is not in memory."""
    tehs = session._tehsils_for_query('tehsil', state, district, tehsil=tehsil, fetch=fetch)
    session._ensure(state, district, tehs, fetch=fetch, layers=False)
    cached = session._cached_tehsils(state, district)
    v = session._stamp_ok(session._mws, (state, district), 'mws', cached)
    if v is not None:
        recs = v[0]
    else:
        from seft.computed_pq import records_for_tehsil
        recs = records_for_tehsil(state, district, 'mws', tehsil, cached, session.knowledge_dir)
        if recs is not None:
            return recs
        recs, _, _, _ = session._district_mws(state, district)
    return [r for r in recs if tehsil in (r.get('tehsils') or [r.get('tehsil')])]


def tehsil_mws(session, state, district, tehsil, fetch=True):
    recs = _mws_touching(session, state, district, tehsil, fetch=fetch)
    kn = session._knowledge()
    spec = note_rules('watershed').get('mws'); keys = note_keys(spec)
    rows = []
    for r in recs:
        row = mws_row(r, kn, spec, keys, district)
        # home: the tehsil holding most of its village area (seft.load), the only tehsil whose rollup counts it;
        # shared: it straddles the boundary and its home is a neighbouring tehsil
        row['in_tehsil'] = 'home' if r.get('tehsil') == tehsil else 'shared'
        rows.append(row)
    rows.sort(key=lambda x: (x['in_tehsil'] != 'home', x['uid']))
    out = _header(session, 'mws', state, district, tehsil, rows)
    out['n_home'] = sum(x['in_tehsil'] == 'home' for x in rows)
    return out


# ------------------------------------------------------------------ villages

def tehsil_villages(session, state, district, tehsil, fetch=True):
    """Every village whose census tehsil is this one. Its micro-watersheds may lie in neighbouring tehsils, so
    the district's saved MWS results are read (only cached tehsils; others are listed with an error)."""
    from seft import villages as V
    from .village import village_row, mws_entry
    tehs = session._tehsils_for_query('tehsil', state, district, tehsil=tehsil, fetch=fetch)
    session._score_mws(state, district, tehs, fetch=fetch)
    recs = session._district_mws(state, district)[0]
    kn = session._knowledge()
    spec = note_rules('watershed').get('mws'); keys = note_keys(spec)
    by = {str(r['uid']): r for r in recs}
    cached = list(session._cached_tehsils(state, district))
    pairs, info = V.district_pairs(state, district, cached)
    outlines = {v.get('id'): v for v in V.load_tehsil(state, district, tehsil) if v.get('id') is not None}
    memo = {}

    def mws_of(m):
        if m not in memo:
            r = by.get(str(m))
            memo[m] = mws_row(r, kn, spec, keys, district) if r else None
        return memo[m]

    from .village import _note_spec
    vspec = _note_spec(); vkeys = note_keys(vspec)
    rows = []
    for vid, vi in sorted(info.items(), key=lambda kv: (kv[1].get('name') or '', kv[0])):
        if vi.get('tehsil') != tehsil or vid not in pairs:
            continue
        out = [mws_entry(m, share, ha, largest, mws_of(m), district) for m, share, ha, largest in
               V.village_mws(pairs[vid], V.settings()['min_share'])]
        rows.append(village_row(vid, vi, outlines.get(vid), tehsil, pairs[vid], out, vspec, vkeys))
    return _header(session, 'village', state, district, tehsil, rows)


# ------------------------------------------------------------------ waterbodies

def _r(x, n=3):
    x = jsonable(x)
    return round(x, n) if isinstance(x, float) else x


def _rule_names(rule):
    text = ' '.join(str(rule.get(k) or '') for k in ('gate', 'trigger', 'intensity'))
    return {k for k in _IDENT.findall(text) if k.startswith(('s_', 'ctx_', 'role_'))}


def wb_row(b, K, pools, works, spec, keys, pa):
    from seft.wb.assess import assess
    from seft.wb.run import status as wb_status
    R = assess(b, {}, K, pools, K['types'])
    b = dict(b, type=R['type'], type_data=R['type_data'], rules=R['rules'])
    sig = dict(b.get('signals') or {}); sig.update(b.get('roles') or {})
    rulespec = {x['id']: x for x in K['rules']['rules']}
    rules_out = []
    for rid, res in (b['rules'] or {}).items():
        rule = rulespec.get(rid, {})
        on = _rule_on(res, pa)
        post = res.get('post') if res.get('post') is not None else res.get('posterior')
        if res.get('status') == 'not applicable':          # the rule does not apply to this type or gate
            rules_out.append({'id': rid, 'label': rule.get('label', rid), 'status': 'not applicable', 'on': False})
            continue
        rules_out.append({
            'id': rid, 'label': rule.get('label', rid), 'status': res.get('status'), 'on': bool(on),
            'intensity': _r(res.get('intensity')), 'posterior': _r(post), 'band': res.get('band'),
            'severe': res.get('severe'), 'public_note': rule.get('public_note') if on else None,
            'signals': {k: _r(sig.get(k)) for k in sorted(_rule_names(rule)) if k in sig},
        })
    tspec = next((t for t in K['types']['types'] if t['id'] == b.get('type')), {})
    xy = b.get('centroid') or []
    env = wb_env(b, K, works)
    return {
        'uid': str(b.get('wb_id')), 'name': b.get('wb_name'), 'tehsil': b.get('tehsil'),
        'type': b.get('type'), 'type_label': tspec.get('label'), 'type_from_data': b.get('type_data'),
        'status': b.get('status') or wb_status(b), 'area_ha': jsonable(b.get('area_ha')),
        'home_mws': b.get('home_mws'), 'stream_order': b.get('stream_order'), 'zoi_match': b.get('zoi_match'),
        'lon': xy[0] if len(xy) == 2 else None, 'lat': xy[1] if len(xy) == 2 else None,
        'villages': b.get('villages') or None, 'recorded_works': works or None,
        'intro_note': render(spec, env) or None, 'note_fields': note_fields(spec, env, keys),
        'rules': rules_out,                       # every rule: status, on, intensity, posterior, band, its signals
        'roles': jsonable(b.get('roles') or {}),
        'schemes': [{'id': s.get('id'), 'name': s.get('name')} for s in present_wb_schemes(b, K)],
    }


def _wb_in_tehsil(session, state, district, tehsil, fetch=True):
    tehs = session._tehsils_for_query('tehsil', state, district, tehsil=tehsil, fetch=fetch)
    session._ensure(state, district, tehs, fetch=fetch, layers=True)
    cached = session._cached_tehsils(state, district, 'waterbody')
    v = session._stamp_ok(session._wb, (state, district), 'waterbody', cached)
    if v is not None:
        bodies = [b for b in v if b.get('tehsil') == tehsil]
    else:
        from seft.computed_pq import records_for_tehsil
        bodies = records_for_tehsil(state, district, 'waterbody', tehsil, cached, session.knowledge_dir)
        if bodies is None:
            bodies = [b for b in session._district_wb(state, district) if b.get('tehsil') == tehsil]
    return [b for b in bodies if not b.get('outside_run')]


def tehsil_waterbodies(session, state, district, tehsil, fetch=True):
    from seft.wb.score import load_knowledge
    from seft.util import atlas_wb_pools
    bodies = _wb_in_tehsil(session, state, district, tehsil, fetch=fetch)
    K = load_knowledge(); pools = atlas_wb_pools() or {}
    pa = K['questions']['assessment'].get('positive_at', 0.5)
    works = session._works(district, fetch=fetch)
    spec = note_rules('waterbody').get('waterbody'); keys = note_keys(spec)
    rows = [wb_row(b, K, pools, works.get(str(b.get('wb_id'))), spec, keys, pa)
            for b in sorted(bodies, key=lambda b: -(b.get('area_ha') or 0))]
    return _header(session, 'waterbody', state, district, tehsil, rows)
