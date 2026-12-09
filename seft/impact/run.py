"""impact-run: the effect of every registered intervention, averages by unit, and the atlas bundles.

Needs the registry linked to atlas waterbodies (impact-link, or this command links first) and the waterbody
layers and tehsil data of the tehsils listed in config/impact/locations.json (wb-fetch; wb-run for the MWS
context used in the averages by rainfall regime, aquifer and so on).
Writes data/computed/impact/ (records.json, averages.json, review.md) and the atlas bundles in
data/computed/atlas/waterbody/ (impact.json, imp_<district>.json).
"""
import collections, json, math, random, shutil
from pathlib import Path
import warnings
import numpy as np
warnings.filterwarnings("ignore", category=RuntimeWarning, module=__name__)
from ..util import ROOT, load_json, slug, knowledge_dir, load_locations
from . import registry as REG
from .notes import rules as load_notes
from .pool import Pool, pool_years, mws_years, bundle_ctx, CTX_KEYS
from .estimate import Estimator, OUTCOMES
from .notes import render, signed, years_text, rules as note_rules

def _out():
    from ..util import computed_dir
    return computed_dir() / 'impact'

def _web():
    from ..util import atlas_dir
    return atlas_dir() / 'waterbody'

def type_labels():
    T = load_json(knowledge_dir() / 'waterbody' / 'types.json')
    return {t['id']: t['label'] for t in T['types']}, {t['id'] for t in T['types'] if t['in_scope']}

def build_pool(districts, wcfg=None, log=print, tehsils=None):
    """Pool over every cached tehsil of the given (state, district) pairs in the waterbody locations file; with
    tehsils ({(state, district, tehsil)}), only those tehsils of the districts."""
    from ..wb.build import build_tehsil
    wcfg = wcfg or load_locations(ROOT / 'config' / 'waterbody' / 'locations.json')
    types = load_json(knowledge_dir() / 'waterbody' / 'types.json')
    scope = {t['id'] for t in types['types'] if t['in_scope']}
    bodies, ms, ctx, tehs = [], {}, {}, []
    for s, d in districts:
        e = next((x for x in wcfg['districts'] if x['state'] == s and x['district'] == d), None)
        for t in (e or {}).get('tehsils', []):
            from ..store.presence import has_waterbodies
            if tehsils is not None and (s, d, t) not in tehsils: continue
            if not has_waterbodies(s, d, t): continue
            bs, _ = build_tehsil(s, d, t, types, log=lambda *a: None); bodies += bs; ms.update(mws_years(s, d, t)); tehs.append((d, t))
        ctx.update(bundle_ctx(d))
    P = Pool(bodies, pool_years(bodies), scope, ctx, ms)
    log(f'  pool: {len(P.key)} waterbodies in {len(tehs)} cached tehsils of {len({d for d, _ in tehs})} districts')
    return P, bodies

def treated_map(regs, pool):
    T = collections.defaultdict(list)
    for doc in regs:
        for r in doc['interventions']:
            w = r.get('waterbody') or {}
            if w.get('wb_id') is not None and r.get('year') and str(w['wb_id']) in pool.index: T[str(w['wb_id'])].append(r['year'])
    return T

def conf_flags(rec, S, wtype, area):
    F = S['flags']; out = []
    if area is not None and area < F['small']['max_area_ha']: out.append('small')
    if wtype in F['flow_driven']['types']: out.append('flow_driven')
    if rec.get('verdict') != 'not_assessable' and len(rec.get('post_years') or []) == 1: out.append('one_post_year')
    return out

def assess_waterbody(E, i, interventions, S, labels, screened=True, itype='desilting'):
    """Records (one per window) for pool row i. interventions: [{'year', 'volume_m3', 'ids', 'quality_flags'}]."""
    P = E.P; by = collections.OrderedDict()
    for x in sorted(interventions, key=lambda x: x['year']):
        e = by.setdefault(x['year'], {'year': x['year'], 'volume_m3': None, 'ids': [], 'quality_flags': []})
        if x.get('volume_m3') is not None: e['volume_m3'] = (e['volume_m3'] or 0) + x['volume_m3']
        e['ids'] += x.get('ids') or []; e['quality_flags'] = sorted(set(e['quality_flags']) | set(x.get('quality_flags') or []))
    ys = list(by); out = []
    windows = [('single' if len(ys) == 1 else 'first', ys[0], None, ys[1] if len(ys) > 1 else None)]
    if len(ys) > 1: windows.append(('combined', ys[0], ys[-1], None))
    for kind, y0, ystart, ynext in windows:
        rec = E.assess(i, y0, ystart, ynext)
        used = [by[y] for y in ys if y >= y0 and (ynext is None or y < ynext) and (kind != 'first' or y == y0)]
        rec.update(window=kind, intervention={'type': itype, 'years': [u['year'] for u in used],
                                              'volume_m3': sum(u['volume_m3'] or 0 for u in used) if any(u['volume_m3'] is not None for u in used) else None,
                                              'ids': [i_ for u in used for i_ in u['ids']]},
                   quality_flags=sorted({q for u in used for q in u['quality_flags']}))
        rec['flags'] = conf_flags(rec, S, P.type[i], float(P.area[i])) + ([] if screened else ['unscreened'])
        adjust_verdict(rec, S); out.append(rec)
    return out

def adjust_verdict(rec, S):
    """A likely gain or loss with fewer than verdict.min_post_years_full years after the work is an early sign."""
    v = rec.get('verdict'); need = S['verdict'].get('min_post_years_full', 2)
    if v in ('likely_gain', 'likely_loss') and len(rec.get('post_years') or []) < need:
        rec['verdict'] = 'early_gain' if v == 'likely_gain' else 'early_loss'
    return rec

GAINS, LOSSES = ('likely_gain', 'early_gain'), ('likely_loss', 'early_loss')

def note_env(rec, wb, S, labels, group=None, itype='desilting'):
    it = next((t for t in S['intervention_types'] if t['id'] == itype), {'label': itype})
    e = (rec.get('effects') or {}).get('W') or {}; did = e.get('did')
    vol = (rec.get('intervention') or {}).get('volume_m3'); area = wb.get('area')
    tl = labels.get(wb.get('type'), wb.get('type') or 'waterbody').lower()
    tlp = ' / '.join(x + 's' for x in tl.split(' / '))
    flags = [S['flags'][f]['label'] for f in rec.get('flags') or [] if f in S['flags']] + \
            [S['registry_quality']['labels'].get(q, q) for q in rec.get('quality_flags') or [] if q != 'volume_implausible']
    ys = (rec.get('intervention') or {}).get('years') or []
    g = group or {}
    return {'verdict': rec.get('verdict'), 'intervention_label_lower': it['label'].lower(),
            'year_label': ' and '.join(years_text([y]) for y in ys) or '–', 'type_label': tl, 'type_label_plural': tlp,
            'effect_signed': signed(did), 'effect_abs': f'{abs(did):.1f}' if did is not None else '–',
            'n_controls': (rec.get('controls') or {}).get('n', 0), 'radius_km': S['matching']['radius_km'],
            'post_text': years_text(rec.get('post_years')), 'reason': rec.get('reason') or '',
            'has_volume': vol is not None, 'volume_text': f'{vol:,.0f}' if vol is not None else '',
            'depth_text': f'{vol / (area * 1e4):.2f}' if vol is not None and area else '–',
            'n_flags': len(flags), 'flags_text': '; '.join(flags),
            'implausible': 'volume_implausible' in (rec.get('quality_flags') or []),
            'group_n': g.get('n', 0), 'group_unit': g.get('unit', ''), 'group_mean_signed': signed(g.get('mean')),
            'group_label': g.get('label', tlp), 'group_concern': bool(g.get('concern')),
            'group_placebo_text': 'gaining on' if (g.get('placebo_mean') or 0) > 0 else 'falling behind'}

def unit_stats(recs, S, label, R=None, rng=None):
    A = S['averages']; rng = rng or np.random.default_rng(7)
    xs = np.array([r['effects']['W']['did'] for r in recs], float)
    out = {'n': len(recs), 'unit_label': label}
    if len(xs):
        bs = [float(np.mean(rng.choice(xs, len(xs)))) for _ in range(A['bootstrap'])] if len(xs) > 1 else [float(xs[0])]
        out.update(mean=round(float(xs.mean()), 2), lo=round(float(np.percentile(bs, 2.5)), 2), hi=round(float(np.percentile(bs, 97.5)), 2),
                   n_gain=sum(r['verdict'] in GAINS for r in recs), n_loss=sum(r['verdict'] in LOSSES for r in recs),
                   reference_mean=round(float(np.nanmean([r['effects']['W'].get('reference_mean') or np.nan for r in recs])), 2),
                   by_estimator={k: round(float(np.nanmean([r['effects']['W'].get(k) if r['effects']['W'].get(k) is not None else np.nan for r in recs])), 2)
                                 for k in ('did', 'did_rain', 'prepost_rain', 'counterfactual')},
                   RR=round(float(np.nanmean([r['effects']['RR'].get('did') if r['effects']['RR'].get('did') is not None else np.nan for r in recs])), 3),
                   SR=round(float(np.nanmean([r['effects']['SR'].get('did') if r['effects']['SR'].get('did') is not None else np.nan for r in recs])), 3))
    pl = [float(np.mean(list(r['effects']['W']['placebo'].values()))) for r in recs
          if (r['effects']['W'].get('placebo') or {}) and all(v is not None for v in r['effects']['W']['placebo'].values())]
    if len(pl) > 1:
        pb = [float(np.mean(rng.choice(pl, len(pl)))) for _ in range(A['bootstrap'])]
        pm, plo, phi = float(np.mean(pl)), float(np.percentile(pb, 2.5)), float(np.percentile(pb, 97.5))
        out.update(placebo_mean=round(pm, 2), placebo_lo=round(plo, 2), placebo_hi=round(phi, 2),
                   placebo_concern=bool(abs(pm) >= A.get('placebo_concern_weeks', 1.0) or plo > 0 or phi < 0))
    env = {'n': out['n'], 'min_n': A['min_n'], 'unit_label': label, 'intervention_label_lower': 'desilting',
           'placebo_concern': bool(out.get('placebo_concern')), 'placebo_abs': f'{abs(out.get("placebo_mean") or 0):.1f}',
           'placebo_text': 'gaining on' if (out.get('placebo_mean') or 0) > 0 else 'falling behind',
           'mean_signed': signed(out.get('mean')), 'mean_abs': f'{abs(out.get("mean") or 0):.1f}',
           'lo': out.get('lo', 0), 'hi': out.get('hi', 0), 'lo_signed': signed(out.get('lo')), 'hi_signed': signed(out.get('hi')),
           'n_gain': out.get('n_gain', 0), 'n_loss': out.get('n_loss', 0), 'expected_each': f'{0.1 * out["n"]:.1f}'.rstrip('0').rstrip('.')}
    out['note'] = render('unit', env, R)
    return out

def averages(rows, S, R=None):
    """rows: [(record, unit values dict)]; uses single/first windows that are assessable and carry no quality flag."""
    use = [(r, u) for r, u in rows if usable(r)]
    out = {}
    for k in S['averages']['units']:
        g = collections.defaultdict(list)
        for r, u in use:
            if u.get(k) is not None: g[u[k]].append(r)
        out[k] = {str(v): unit_stats(rs, S, _unit_label(k, v), R) for v, rs in g.items()}
    return out

def _unit_label(k, v):
    t = str(v).replace('_', ' ')
    return {'state': t, 'district': f'{t} district', 'tehsil': f'{t.split("/")[-1]} tehsil', 'mws': f'MWS {t}',
            'type': f'{t}s', 'dominant_system': f'{t} areas'}.get(k, f'{t} ({k.replace("ctx_", "").replace("_", " ")})')

def main(registry_ids=None, cfg_path=None, out=None, web=True, link=True, log=print):
    S = REG.settings(); R = note_rules(); labels, scope = type_labels()
    paths = [REG.REG_DIR / f'{r}.json' for r in registry_ids] if registry_ids else None
    regs = REG.load_all(paths)
    if not regs: raise SystemExit('No registry in data/registries/. Build one with impact-build-registry.')
    icfg = load_locations(cfg_path or REG.IMPACT_CFG / 'locations.json')
    wcfg = load_locations(ROOT / 'config' / 'waterbody' / 'locations.json')
    if link:
        for doc in regs:
            REG.link(doc, wcfg, log=log); REG.save(doc, REG.REG_DIR / f'{doc["registry"]["id"]}.json')
    # Every linked work in a cached tehsil is assessed. The pool holds every cached tehsil of the districts with such
    # works (their untreated waterbodies are the reference distributions), and the cached tehsils of other districts
    # that come within the control radius of a work (controls may lie across a district boundary).
    BB = REG.tehsil_bounds(wcfg, log)
    works = [(w['state'], w['district'], w.get('tehsil'), r.get('point') or r.get('desilting_point'))
             for doc in regs for r in doc['interventions'] for w in [r.get('waterbody') or {}]
             if w.get('wb_id') is not None and r.get('year') and (w.get('state'), w.get('district'), w.get('tehsil')) in BB]
    wd = {(s_, d_) for s_, d_, _, _ in works}
    rad = S['matching']['radius_km'] / 111.0
    near = set()
    for (s_, d_, t_), b in BB.items():
        if (s_, d_) in wd: near.add((s_, d_, t_)); continue
        padx = rad / max(math.cos(math.radians((b[1] + b[3]) / 2)), 0.2)
        if any(pt and b[0] - padx <= pt[0] <= b[2] + padx and b[1] - rad <= pt[1] <= b[3] + rad for *_, pt in works):
            near.add((s_, d_, t_))
    districts = sorted({(s_, d_) for s_, d_, _ in near})
    pool, _ = build_pool(districts, wcfg, log, tehsils=near)
    train = training_districts(icfg)
    log(f'  {len(works)} linked works in {len(wd)} districts; training sample: {len(train)} districts of '
        f'config/impact/locations.json (roles reference, test)')
    E = Estimator(pool, S, treated_map(regs, pool))
    by = collections.defaultdict(list)
    for doc in regs:
        for r in doc['interventions']:
            w = r.get('waterbody') or {}
            if w.get('wb_id') is not None and r.get('year') and str(w['wb_id']) in pool.index:
                by[str(w['wb_id'])].append({'year': r['year'], 'volume_m3': r.get('volume_m3'), 'ids': [r['id']], 'quality_flags': r.get('quality_flags') or []})
    log(f'  {sum(len(v) for v in by.values())} interventions on {len(by)} pool waterbodies')
    recs = []
    for n, (k, xs) in enumerate(sorted(by.items())):
        i = pool.index[k]
        wb = {'wb_id': k, 'state': pool.state[i], 'district': pool.district[i], 'tehsil': pool.tehsil[i], 'mws': pool.mws[i],
              'type': pool.type[i], 'area': round(float(pool.area[i]), 2), 'xy': [round(float(c), 5) for c in pool.lonlat[i]]}
        for rec in assess_waterbody(E, i, xs, S, labels):
            recs.append({**wb, **rec})
        if (n + 1) % 100 == 0: log(f'    {n + 1} of {len(by)} waterbodies')
    for r in recs:
        r['ctx'] = {c: (pool.ctx[pool.index[r['wb_id']]] or {}).get(c) for c in CTX_KEYS}
        r['sample'] = 'training' if (r['state'], r['district']) in train else 'coverage'
    AV = finalize(recs, S, R, labels)
    write(recs, AV, regs, S, out, web, log)
    return recs, AV

TRAIN_ROLES = ('reference', 'test')
LOCAL_UNITS = ('state', 'district', 'tehsil', 'mws')      # averages over a place: every assessed work there

def training_districts(icfg=None):
    """{(state, district)} of the training sample: impact districts with the role reference or test. Averages across
    places (by type, context, system), the comparison groups beyond a district, review.md and the prediction model
    use only their works; every other linked work is assessed and averaged within its own district, tehsil and MWS."""
    icfg = icfg or load_locations(REG.IMPACT_CFG / 'locations.json')
    return {(d['state'], d['district']) for d in icfg['districts'] if set(d.get('roles') or []) & set(TRAIN_ROLES)}

def in_training(r):
    return r.get('sample', 'training') == 'training'

def usable(r):
    return r['window'] in ('single', 'first') and r['verdict'] != 'not_assessable' and not r['quality_flags']

def pick_group(r, ok, S, labels, cache, all_unit='all assessed districts'):
    """Comparison group for a waterbody note: its district and type if that has averages.min_n works, else its
    rainfall regime and type, else all works of its type."""
    A = S['averages']; tl = labels.get(r['type'], r['type'] or 'waterbody').lower(); tlp = ' / '.join(x + 's' for x in tl.split(' / '))
    rain = (r.get('ctx') or {}).get('ctx_rainfall')
    for kind in A.get('group_order', ['district', 'ctx_rainfall', 'all']):
        if kind == 'district': key, unit = ('district', r['district'], r['type']), f"{r['district']} district"
        elif kind == 'ctx_rainfall':
            if not rain: continue
            key, unit = ('rain', rain, r['type']), f"{rain.replace('_', '-')} areas"
        else: key, unit = ('type', r['type']), all_unit
        if key not in cache:
            sel = [x for x in ok if x['type'] == r['type'] and (kind == 'district' or in_training(x)) and (
                       kind == 'all' or (kind == 'district' and x['district'] == r['district'])
                       or (kind == 'ctx_rainfall' and (x.get('ctx') or {}).get('ctx_rainfall') == rain))]
            st = unit_stats(sel, S, unit) if sel else {'n': 0}
            cache[key] = {'n': st['n'], 'unit': unit, 'label': tlp, 'mean': st.get('mean'), 'concern': st.get('placebo_concern', False),
                          'placebo_mean': st.get('placebo_mean')}
        g = cache[key]
        if g['n'] >= A['min_n'] or kind == 'all': return g if g['n'] else None
    return None

def finalize(recs, S, R=None, labels=None, log=print):
    """Verdicts (early signs), averages by unit and the public notes, from computed records. Idempotent."""
    R = R or note_rules(); labels = labels or type_labels()[0]
    ctxs = {}
    for r in recs:
        adjust_verdict(r, S)
        if not r.get('ctx'):
            if r['district'] not in ctxs: ctxs[r['district']] = bundle_ctx(r['district'])
            r['ctx'] = {c: (ctxs[r['district']].get(r.get('mws')) or {}).get(c) for c in CTX_KEYS}
    unit_of = lambda r: {'state': r['state'], 'district': r['district'], 'tehsil': f"{r['district']}/{r['tehsil']}", 'mws': r['mws'],
                         'type': r['type'], **(r.get('ctx') or {})}
    rows = [(r, unit_of(r)) for r in recs]
    AV = averages(rows, S, R)
    AVt = averages([x for x in rows if in_training(x[0])], S, R)
    for k in AV:
        if k not in LOCAL_UNITS: AV[k] = AVt.get(k, {})       # across places: the training sample only
    ok = [r for r in recs if usable(r)]; cache = {}
    all_unit = 'all training districts' if any(not in_training(r) for r in recs) else 'all assessed districts'
    for r in recs:
        g = pick_group(r, ok, S, labels, cache, all_unit)
        r['group'] = g
        r['note'] = render('waterbody', note_env(r, r, S, labels, g), R)
    return AV

def finalize_only(out=None, web=True, log=print):
    """Rebuild verdicts, notes, averages and bundles from data/computed/impact/records.json (no estimation)."""
    S = REG.settings(); out = Path(out or _out())
    recs = json.loads((out / 'records.json').read_text(encoding='utf-8'))
    AV = finalize(recs, S, log=log)
    write(recs, AV, REG.load_all(), S, out, web, log)
    return recs, AV

def _finite(o):
    """Replace NaN/Infinity with None so the files are strict JSON (browsers' JSON.parse rejects NaN)."""
    if isinstance(o, float): return o if math.isfinite(o) else None
    if isinstance(o, dict): return {k: _finite(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [_finite(v) for v in o]
    return o

def write(recs, AV, regs, S, out=None, web=True, log=print):
    out = Path(out or _out()); out.mkdir(parents=True, exist_ok=True)
    recs, AV = _finite(recs), _finite(AV)
    (out / 'records.json').write_text(json.dumps(recs, indent=1, ensure_ascii=False), encoding='utf-8')
    (out / 'averages.json').write_text(json.dumps(AV, indent=1, ensure_ascii=False), encoding='utf-8')
    (out / 'review.md').write_text(review(recs, AV, S), encoding='utf-8')
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in recs: by[r['district']][r['wb_id']].append({k: v for k, v in r.items() if k not in ('state', 'district', 'wb_id', 'xy')})
    idx = {'settings': {k: S[k] for k in ('intervention_types', 'outcomes', 'matching', 'estimators', 'verdict', 'flags', 'year_convention',
                                          'reference', 'placebo_offsets', 'min_pre_years', 'averages') if k in S},
           'quality_labels': S['registry_quality']['labels'],
           'registries': [{**d['registry'], 'n': len(d['interventions']),
                           'linked': sum(1 for r in d['interventions'] if (r.get('waterbody') or {}).get('wb_id') is not None)} for d in regs],
           'districts': [{'district': d, 'slug': slug(d), 'n_waterbodies': len(v), 'n_records': sum(len(x) for x in v.values())} for d, v in sorted(by.items())],
           'averages': AV, 'panel': load_notes().get('panel', {})}
    files = {'impact': idx, **{f'imp_{slug(d)}': {'district': d, 'waterbodies': v} for d, v in by.items()}}
    log(f'  wrote {out}/records.json ({len(recs)} records), averages.json, review.md')
    if web:
        W = _web(); W.mkdir(parents=True, exist_ok=True)
        for f in W.glob('imp_*.json'): f.unlink()
        for n, o in files.items():
            (W / f'{n}.json').write_text(json.dumps(o, separators=(',', ':'), ensure_ascii=False, allow_nan=False), encoding='utf-8')
        log(f'  wrote {len(files)} bundles to {W}')

def review(recs, AV, S):
    """A short Markdown summary for deciding on pooling, estimators and thresholds."""
    L = ['# Impact review', '']
    allrecs = recs; cov = [r for r in recs if not in_training(r)]
    if cov:
        L += [f'Training sample (impact districts with the role reference or test): the summary below. Coverage: {len(cov)} records in '
              f'{len({r["district"] for r in cov})} other districts, {sum(1 for r in cov if usable(r))} usable; they are assessed, '
              f'averaged within their district, tehsil and MWS, and listed by district at the end.', '']
        recs = [r for r in recs if in_training(r)]
    ok = [r for r in recs if r['window'] in ('single', 'first') and r['verdict'] != 'not_assessable']
    L.append(f'{len(recs)} records; {len(ok)} assessable single or first windows; '
             f'{sum(1 for r in ok if r["quality_flags"])} of them carry quality flags and are left out of averages.')
    L += ['', '| Verdict | n |', '| --- | --- |'] + [f'| {k} | {v} |' for k, v in collections.Counter(r['verdict'] for r in recs).most_common()]
    reasons = collections.Counter(r.get('reason', '').split(';')[0] for r in recs if r['verdict'] == 'not_assessable')
    L += ['', '## Not assessable', '', '| Reason | n |', '| --- | --- |'] + [f'| {k} | {v} |' for k, v in reasons.most_common()]
    W = [r['effects']['W'] for r in ok if not r['quality_flags']]
    if W:
        def agree(k):
            xs = [np.sign(w['did']) == np.sign(w[k]) for w in W if w.get(k) is not None and w.get('did') is not None]
            return f'{100 * np.mean(xs):.0f}%' if xs else '–'
        def mean(k):
            xs = [w[k] for w in W if w.get(k) is not None]
            return f'{np.mean(xs):+.2f}' if xs else '–'
        L += ['', '## Estimators (weeks of water, unflagged records)', '', '| Estimator | Mean | Same sign as DiD |', '| --- | --- | --- |']
        L += [f'| {k} | {mean(k)} | {agree(k) if k != "did" else "—"} |' for k in ('did', 'did_rain', 'prepost_rain', 'counterfactual')]
        pl = [v for w in W for v in (w.get('placebo') or {}).values() if v is not None]
        if pl: L.append(f'\nPlacebo DiD: mean {np.mean(pl):+.2f}, spread {np.std(pl):.2f} weeks over {len(pl)} placebo windows.')
    tr_d = {r['district'] for r in recs}
    for k in ('district', 'type', 'ctx_rainfall', 'ctx_aquifer', 'dominant_system'):
        rows = sorted(((v, x) for v, x in (AV.get(k) or {}).items() if k != 'district' or v in tr_d), key=lambda kv: -kv[1]['n'])
        if not rows: continue
        L += ['', f'## By {k}', '', '| Unit | n | Mean DiD (95% range) | Gain / loss (incl. early) | Reference mean | Placebo mean (95% range) |', '| --- | --- | --- | --- | --- | --- |']
        L += [f"| {v} | {s['n']} | {s.get('mean', 0):+.2f} ({s.get('lo', 0):+.2f}, {s.get('hi', 0):+.2f}) | {s.get('n_gain', 0)} / {s.get('n_loss', 0)} | {s.get('reference_mean', 0):+.2f} | "
              + (f"{s['placebo_mean']:+.2f} ({s['placebo_lo']:+.2f}, {s['placebo_hi']:+.2f}){' **concern**' if s.get('placebo_concern') else ''}" if 'placebo_mean' in s else '–') + ' |' for v, s in rows]
    cov = [r for r in allrecs if not in_training(r)]
    if cov:
        L += ['', '## Coverage districts (not in the summary above)', '', '| District | Records | Verdicts | Mean DiD of usable works |', '| --- | --- | --- | --- |']
        for d in sorted({r['district'] for r in cov}):
            rs = [r for r in cov if r['district'] == d]; s = (AV.get('district') or {}).get(d) or {}
            vc = ', '.join(f'{k} {v}' for k, v in collections.Counter(r['verdict'] for r in rs).most_common())
            L.append(f"| {d} | {len(rs)} | {vc} | " + (f"{s['mean']:+.2f} (n={s['n']})" if s.get('n') else '–') + ' |')
    return '\n'.join(L) + '\n'
