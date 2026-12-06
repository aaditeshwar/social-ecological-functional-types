"""Persona sections of a micro-watershed report (knowledge/report/personas.json lists which, in which order).

Each builder returns a chapter dict for report.js, or None when there is nothing to say. Texts come from the
knowledge (causal_graph.json interpretation / rationale / public_note, interventions.json, questions.json,
waterbody rules and types); numbers come from the analyse result and the tehsil's scored records.
"""
from functools import lru_cache

from seft.util import load_json, knowledge_dir

from .present import jsonable

YEARS = list(range(2017, 2025))
NREGA_CATS = [
    ('soil_and_water_conservation', 'Soil and water conservation'),
    ('irrigation_on_farms', 'Irrigation on farms'),
    ('land_restoration', 'Land restoration'),
    ('plantations', 'Plantations'),
    ('other_farm_works', 'Other farm works'),
    ('off_farm_livelihood_assets', 'Off-farm livelihood assets'),
    ('community_assets', 'Community assets'),
]
# Waterbody rules that point to maintenance (Commons Connect: mark as needing maintenance)
MAINTENANCE_RULES = ('wb.siltation', 'wb.poor_retention', 'wb.inflow_shortfall', 'wb.sudden_loss',
                     'wb.drought_failure', 'wb.canal_tail_shortfall')
SITE_CATEGORIES = ('drainage_line', 'storage', 'recharge', 'soil_moisture', 'area_treatment', 'waterbody')


import re

_IDS = re.compile(r'\s*\((?:[a-z]+:\s*)?(?:s|ctx|role|sys|wb)_[a-z0-9_]+(?:\s*(?:,|and|or)\s*(?:s|ctx|role|sys|wb)_[a-z0-9_]+)*\)')


def plain(text):
    """Drop signal ids such as (s_soge_stage) or (role: fishery) from a note, for readers who do not need them."""
    if not text:
        return text
    t = _IDS.sub('', text)
    t = re.sub(r'\s*\(role:\s*[a-z_ ]+\)', '', t)
    return re.sub(r'\s+([.,;])', r'\1', t).strip()


def text_for(persona, text):
    return text if persona.get('show_signals') else plain(text)


@lru_cache(maxsize=4)
def _kn(name, kd=None):
    return load_json((knowledge_dir() if kd is None else kd) / name)


def pathway_meta():
    try:
        return {p['id']: p for p in _kn('causal_graph.json').get('stresses') or []}
    except Exception:
        return {}


def intervention_meta():
    try:
        return {i['id']: i for i in _kn('interventions.json').get('interventions') or []}
    except Exception:
        return {}


def wb_rule_meta():
    try:
        return {x['id']: x for x in _kn('waterbody/rules.json').get('rules') or []}
    except Exception:
        return {}


def wb_type_meta():
    try:
        return {x['id']: x for x in _kn('waterbody/types.json').get('types') or []}
    except Exception:
        return {}


def stress_text(n, persona, pw_ids):
    """Text for a stress chapter: the taxonomy note, or (plain) the interpretation of its fired pathways."""
    if persona.get('stress_text') == 'interpretation' and len(pw_ids) == 1:
        meta = pathway_meta()
        bits = [meta[p]['interpretation'] for p in pw_ids if (meta.get(p) or {}).get('interpretation')]
        if bits:
            return ' '.join(bits[:2])
    return text_for(persona, n.get('public_note') or '')


def pathway_text(p, persona):
    key = persona.get('pathway_text')
    if not key:
        return None
    meta = pathway_meta().get(p.get('id')) or {}
    if key == 'rationale':
        return meta.get('rationale') or p.get('public_note')
    if key == 'interpretation':
        return meta.get('interpretation')
    return p.get(key) or meta.get(key)


def questions_for(r, ids, persona, n):
    """Questions that bear on these stresses or pathways (questions.json affects_stresses)."""
    ids = set(ids)
    out = []
    for q in r.questions or []:
        if q.get('applies') is False:
            continue
        if ids & set(q.get('affects_stresses') or []):
            out.append(q.get('text') or q.get('label'))
        if len(out) >= n:
            break
    return out


def actions(r, persona, pw_labels):
    """Interventions as items, grouped by side when the persona asks for it."""
    n = int(persona.get('max_interventions') or 5)
    meta = intervention_meta()
    sides = (_kn('interventions.json').get('sides') or {})
    items = []
    for iv in (r.interventions or [])[:n]:
        m = meta.get(iv.get('id')) or {}
        it = {'id': iv.get('id'), 'name': iv.get('name'), 'fit': iv.get('fit'),
              'what': iv.get('what'), 'where': iv.get('where'), 'side': iv.get('side') or m.get('side'),
              'extra': []}
        if persona.get('show_evidence'):
            because = [pw_labels.get(b, b) for b in iv.get('because') or []]
            if because:
                it['extra'].append('Addresses: ' + '; '.join(because) + '.')
            if m.get('site_spec'):
                it['extra'].append('Siting: ' + m['site_spec'])
            if iv.get('caution') or m.get('caution'):
                it['extra'].append('Caution: ' + (iv.get('caution') or m.get('caution')))
            if m.get('practice'):
                it['extra'].append('Where it has worked: ' + '; '.join(m['practice'][:2]))
        if persona.get('show_schemes_in_stress') and iv.get('schemes'):
            it['extra'].append('Schemes: ' + ', '.join(_scheme_names(iv['schemes'])) + '.')
        items.append(it)
    if not persona.get('actions_by_side'):
        return {'items': items}
    titles = {
        'supply': 'Keep more water in the landscape (supply side)',
        'demand': 'Use water better (demand side)',
    }
    groups = []
    for side in ('supply', 'demand'):
        rows = [i for i in items if i.get('side') == side]
        if rows:
            groups.append({'title': titles[side], 'prose': sides.get(side), 'items': rows})
    rest = [i for i in items if i.get('side') not in ('supply', 'demand')]
    if rest:
        groups.append({'title': 'Other works', 'items': rest})
    return {'groups': groups}


def _scheme_names(ids):
    try:
        S = {s['id']: s for s in _kn('schemes.json').get('schemes') or []}
    except Exception:
        S = {}
    return [(S.get(i) or {}).get('name') or i for i in ids]


# ------------------------------------------------------------------ waterbodies in the unit

def unit_waterbodies(session, r):
    try:
        bodies = session._score_wb(r.state, r.district, [r.tehsil], fetch=False)
    except Exception:
        return []
    return [b for b in bodies if b.get('home_mws') == r.uid]


def _wb_issues(b, rules_meta, only=None):
    out = []
    for rid, v in (b.get('rules') or {}).items():
        if v.get('status') != 'triggered':
            continue
        if only and rid not in only:
            continue
        m = rules_meta.get(rid) or {}
        out.append((rid, m.get('label') or rid, v.get('intensity'), m.get('type')))
    out.sort(key=lambda x: -(x[2] or 0))
    return out


def _marker(b, label, color):
    c = b.get('centroid')
    if not (isinstance(c, (list, tuple)) and len(c) == 2):
        return None
    return {'lon': c[0], 'lat': c[1], 'label': str(label), 'color': color}


def _wb_rows(bodies, rules_meta, types_meta, only, max_n, with_intensity):
    rows, markers = [], []
    ranked = []
    for b in bodies:
        iss = _wb_issues(b, rules_meta, only)
        if iss:
            ranked.append((max(x[2] or 0 for x in iss), b, iss))
    ranked.sort(key=lambda t: -t[0])
    for k, (_, b, iss) in enumerate(ranked[:max_n], start=1):
        t = types_meta.get(b.get('type')) or {}
        name = b.get('wb_name') if b.get('wb_name') not in (None, 'None', '') else None
        what = '; '.join(f"{lab} ({round(x)})" if with_intensity and x is not None else lab
                         for _, lab, x, _ in iss)
        rows.append({
            'n': k, 'id': b.get('wb_id'),
            'name': (name + ', ' if name else '') + (t.get('label') or b.get('type') or 'waterbody'),
            'area': f"{float(b.get('area_ha') or 0):.2f} ha",
            'what': what,
            'where': ', '.join((b.get('villages') or [])[:2]) or None,
        })
        m = _marker(b, k, '#c62828')
        if m:
            markers.append(m)
    return rows, markers


# ------------------------------------------------------------------ sections

def field_tasks(session, r, pack, persona, mask, outline, wms_map):
    """Facilitator: what to do next in Commons Connect."""
    bodies = unit_waterbodies(session, r)
    tm, rm = wb_type_meta(), wb_rule_meta()
    in_scope = [b for b in bodies if (tm.get(b.get('type')) or {}).get('in_scope', True)
                and b.get('type') != 'river_reach']
    by_type = {}
    for b in bodies:
        lab = (tm.get(b.get('type')) or {}).get('label') or b.get('type') or 'other'
        by_type[lab] = by_type.get(lab, 0) + 1
    rows, markers = _wb_rows(in_scope, rm, tm, MAINTENANCE_RULES, 8, False)
    groups = []
    count_txt = ', '.join(f'{v} {k.lower()}' for k, v in sorted(by_type.items(), key=lambda kv: -kv[1]))
    groups.append({
        'title': '1. Geotag the water assets',
        'prose': (f'CoRE Stack maps {len(bodies)} waterbodies here ({count_txt}). Walk the drainage lines '
                  'with the village and geotag every pond, tank, check dam and well, including ones the map '
                  'misses, so that the village plan starts from what is already there.') if bodies else
                 'No waterbody is mapped here. Geotag the ponds, tanks, check dams and wells the village uses.',
    })
    if rows:
        groups.append({
            'title': '2. Mark the ones that need maintenance',
            'prose': 'The water record of these waterbodies (numbered on the map) suggests they need repair, '
                     'desilting or inlet work. Check each with the people who use it before marking it.',
            'items': [{'name': f"{x['n']}. {x['name']}", 'what': x['what'], 'where': x['where']} for x in rows],
        })
    else:
        groups.append({
            'title': '2. Mark the ones that need maintenance',
            'prose': 'No mapped pond or tank here shows a clear maintenance problem in its water record. '
                     'Ask about silted, breached or encroached structures anyway.',
        })
    sites = []
    meta = intervention_meta()
    for iv in r.interventions or []:
        m = meta.get(iv.get('id')) or {}
        if m.get('category') in SITE_CATEGORIES and m.get('site_spec') and iv.get('fit') in ('suited', 'possible'):
            spec = re.sub(r'\s*\([^()]*(?:paper|Table|manual|et al|IMSD|CGWB|PRADAN|CRIDA)[^()]*\)', '', m.get('site_spec'))
            sites.append({'name': iv.get('name'), 'what': spec})
        if len(sites) >= 5:
            break
    groups.append({
        'title': '3. Find sites for new structures',
        'prose': 'Use the site-selection rules in Commons Connect at each candidate spot. These structures suit '
                 'this landscape; the shaded map shows the zones where harvesting and recharge works fit.',
        'items': sites,
    })
    cc = [f for f in (r.commons_connect or []) if (f.get('must_ask') or {}).get('band') == 'must']
    if cc:
        groups.append({
            'title': '4. Fill these Commons Connect fields first',
            'prose': 'The answers that would most change this assessment.',
            'items': [{'name': f.get('label'), 'where': f.get('form_title')} for f in cc[:6]],
        })
    maps = []
    if markers:
        m = wms_map(pack, 'lulc', r.district, r.tehsil, mask,
                    'Waterbodies that may need maintenance (numbered), over land use.', outline=outline)
        if m:
            m['markers'] = markers
            maps.append(m)
    for lid in ('harvest_open', 'recharge_open'):
        m = wms_map(pack, lid, r.district, r.tehsil, mask, None, outline=outline)
        if m:
            maps.append(m)
            break
    return {'id': 'field_tasks', 'title': 'Next steps in Commons Connect', 'groups': groups, 'maps': maps}


def recce(session, r, pack, persona, mask, outline, wms_map):
    """Expert: waterbodies whose water record raises a question, as recce sites."""
    bodies = unit_waterbodies(session, r)
    rows, markers = _wb_rows(bodies, wb_rule_meta(), wb_type_meta(), None,
                             int(persona.get('max_recce') or 10), True)
    if not rows:
        return None
    m = wms_map(pack, 'water_swb', r.district, r.tehsil, mask,
                'Recce sites (numbered) over seasonal water and mapped waterbodies.', outline=outline)
    if m:
        m['markers'] = markers
    return {
        'id': 'recce', 'title': 'Recce sites',
        'prose': 'Waterbodies whose 2017–24 water record triggered a rule (intensity 0–100 in brackets). '
                 'River reaches flagged for dry-season loss point to falling baseflow; ponds and tanks flagged '
                 'for siltation, poor retention or sudden loss are worth a look at the bund, inlet and bed. '
                 'Each stress map above also letters its largest patches of affected land (A, B, C) with '
                 'their coordinates, e.g. the biggest block of fields that gained a season over a depleting '
                 'aquifer: walk those too.',
        'table': {'columns': ['#', 'Waterbody', 'Area', 'What the record shows', 'Village'],
                  'rows': [[x['n'], x['name'], x['area'], x['what'], x['where'] or '—'] for x in rows]},
        'maps': [m] if m else [],
    }


HYDRO_STATS = ['precip_mean', 'precip_cv', 'kharif_rain_share', 'runoff_ratio', 'et_p_ratio', 'dg_mean',
               'dg_neg_frac', 'dg_share', 'dg_trend', 'soge_stage', 'swb_frac', 'swb_rabi_persist', 'swb_slope_pct']


def hydrogeology(r, recs, pack, persona, mask, outline, wms_map, indicator_stats, stat):
    ctx = (r.context or {}).get('labels') or {}
    names = {'gw_category': 'Groundwater category (block)', 'canal': 'Canal', 'cropping': 'Cropping regime'}
    stats = [stat(names.get(k) or k.replace('_', ' ').capitalize(), v) for k, v in ctx.items()
             if k in ('rainfall', 'aquifer', 'terrain', 'gw_category', 'canal', 'cropping') and v]
    stats = [s for s in stats if s]
    stats += indicator_stats(r, HYDRO_STATS, len(HYDRO_STATS), recs, r.tehsil)
    maps = [m for m in (wms_map(pack, lid, r.district, r.tehsil, mask, None, outline=outline)
                        for lid in ('terrain_drainage', 'delta_g')) if m]
    return {
        'id': 'hydrogeology', 'title': 'Hydrogeology at a glance',
        'prose': 'Setting and water balance from CoRE Stack (2017–24), with the tehsil mean for comparison. '
                 'Aquifer and groundwater category are block or district level; ΔG and well depth are per micro-watershed.',
        'stats': stats, 'maps': maps,
    }


def hypotheses(r, persona):
    bands = set(persona.get('question_bands') or ['must'])
    rows = []
    for q in r.questions or []:
        ma = q.get('must_ask') or {}
        if q.get('applies') is False or (ma.get('band') and ma.get('band') not in bands):
            continue
        rows.append([q.get('text') or q.get('id'), ma.get('why') or '', q.get('rationale') or ''])
        if len(rows) >= int(persona.get('max_questions') or 12):
            break
    if not rows:
        return None
    return {
        'id': 'hypotheses', 'title': 'What to ask on the visit',
        'prose': 'Questions ranked by how much the answer would change the assessment. Answers can be fed back '
                 'with analyse(answers=...) to re-score the unit.',
        'table': {'columns': ['Question', 'Why it matters', 'Background'], 'rows': rows},
    }


def data_gaps(r):
    try:
        S = {s['id']: s for s in _kn('signals.json').get('signals') or []}
    except Exception:
        S = {}
    gaps = []
    for p in r.pathways or []:
        for sid in p.get('signals_unknown') or []:
            lab = (S.get(sid) or {}).get('label') or sid
            gaps.append((lab, p.get('label') or p.get('id')))
    if not gaps:
        return None
    seen, rows = set(), []
    for lab, pw in gaps:
        if (lab, pw) in seen:
            continue
        seen.add((lab, pw))
        rows.append([lab, pw])
    return {
        'id': 'data_gaps', 'title': 'Data gaps',
        'prose': 'Signals the data could not evaluate here, and the pathways they feed. A pathway resting on '
                 'missing signals is less certain than its intensity suggests.',
        'table': {'columns': ['Missing signal', 'Pathway'], 'rows': rows[:20]},
    }


def _nrega_series(r):
    try:
        from seft.load import load_tehsil_bio
        bio = load_tehsil_bio(r.state, r.district, r.tehsil)
    except Exception:
        return None, None
    return bio.get(r.uid), bio


def _sum(v):
    try:
        return float(sum(x for x in v if x == x))
    except TypeError:
        return float(v) if isinstance(v, (int, float)) and v == v else 0.0


def nrega(r, pack, persona, mask, outline, wms_map):
    rec, bio = _nrega_series(r)
    ns = (rec or {}).get('nrega') or {}
    if not rec or not any(c in ns for c, _ in NREGA_CATS):
        return None
    area = float(rec.get('area') or 0) or None
    teh = {}
    for u, x in (bio or {}).items():
        n2 = x.get('nrega') or {}
        a = float(x.get('area') or 0)
        if not a:
            continue
        for c, _ in NREGA_CATS:
            if c in n2:
                teh.setdefault(c, []).append(_sum(n2[c]) / a * 1000)
    rows, total = [], 0
    for c, lab in NREGA_CATS:
        if c not in ns:
            continue
        n = _sum(ns[c])
        total += n
        dens = n / area * 1000 if area else None
        xs = teh.get(c) or []
        mean = sum(xs) / len(xs) if xs else None
        cmp = '—'
        if dens is not None and mean is not None and max(dens, mean) < 1:
            cmp = 'few anywhere in the tehsil'
        elif dens is not None and mean is not None and mean > 0:
            ratio = dens / mean
            cmp = 'well above' if ratio > 1.5 else ('above' if ratio > 1.1 else
                  ('below' if ratio < 0.9 else 'about the same'))
            if ratio < 0.5:
                cmp = 'well below'
        rows.append([lab, int(round(n)), f'{dens:.1f}' if dens is not None else '—',
                     f'{mean:.1f}' if mean is not None else '—', cmp])
    by_year = []
    for i, y in enumerate(YEARS):
        s = 0.0
        for c, _ in NREGA_CATS:
            v = ns.get(c)
            try:
                x = v[i]
                if x == x:
                    s += float(x)
            except Exception:
                pass
        by_year.append(round(s))
    m = wms_map(pack, 'nrega_assets', r.district, r.tehsil, mask, None, outline=outline)
    return {
        'id': 'nrega', 'title': 'NREGA works already done',
        'prose': (f'{int(total)} NREGA works were recorded here in 2017–24 (CoRE Stack nrega_annual). '
                  'Per 1,000 ha they are compared with the tehsil mean of the same category. '
                  'The map shows geotagged NREGA assets (Bhuvan), which go back to 2006, so it holds more '
                  'works than the table.'),
        'table': {'columns': ['Category', 'Works 2017–24', 'Per 1,000 ha', 'Tehsil mean per 1,000 ha', 'Compared with the tehsil'],
                  'rows': rows},
        'chart': {'labels': [str(y) for y in YEARS], 'series': [{'id': 'nrega', 'label': 'NREGA works per year', 'values': by_year}]},
        'maps': [m] if m else [],
    }


ANTY_STATS = ['piped_water_coverage', 'kuccha_share', 'shg_coverage', 'mfp_dependence', 'fpo_access',
              'bank_distance_km']


def people_extra(r, indicator_stats, recs):
    return indicator_stats(r, ANTY_STATS, len(ANTY_STATS), recs, r.tehsil)


def underserved(r, recs, unit, persona):
    """MWS of the tehsil that share this unit's main stresses, with a larger ST/SC share or lower literacy
    and fewer NREGA water works than the tehsil median."""
    if not recs:
        return None
    mine = [o['id'] for o in (r.observed_stresses or []) if o.get('status') == 'triggered']
    if not mine:
        return None
    labels = {o['id']: o.get('label') or o['id'] for o in (r.observed_stresses or [])}

    def ind(rec, k):
        v = (rec.get('ind') or {}).get(k)
        return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v else None

    def med(k):
        xs = sorted(x for x in (ind(rec, k) for rec in recs) if x is not None)
        return xs[len(xs) // 2] if xs else None
    m_nrega, m_lit = med('nrega_water_per_1000ha'), med('literacy')
    rows = []
    for rec in recs:
        flagged = [s for s in mine if ((rec.get('pathways') or {}).get(s) or {}).get('status') == 'triggered']
        if not flagged:
            continue
        nw, lit = ind(rec, 'nrega_water_per_1000ha'), ind(rec, 'literacy')
        stsc = sum(x for x in (ind(rec, 'st_share'), ind(rec, 'sc_share')) if x is not None)
        low_nrega = nw is not None and m_nrega is not None and nw < m_nrega
        low_lit = lit is not None and m_lit is not None and lit < m_lit
        if not (low_nrega and (low_lit or stsc >= 0.3)):
            continue
        score = len(flagged) + stsc * 2 + (1 if low_lit else 0)
        rows.append((score, rec, flagged, nw, lit, stsc))
    rows.sort(key=lambda t: -t[0])
    n = int(persona.get('max_underserved') or 8)
    if not rows:
        return {'id': 'underserved', 'title': 'Underserved areas in the tehsil',
                'prose': 'No other micro-watershed in the tehsil shares these stresses with fewer NREGA water works '
                         'and a weaker social profile.'}
    table = []
    for score, rec, flagged, nw, lit, stsc in rows[:n]:
        uid = rec.get('uid')
        table.append([
            uid + (' (this one)' if uid == r.uid else ''),
            '; '.join(labels.get(s, s) for s in flagged),
            f'{round(100 * stsc)}%',
            f'{lit:.0f}%' if lit is not None else '—',
            f'{nw:.1f}' if nw is not None else '—',
            str(rec.get('n_villages') or '—'),
        ])
    return {
        'id': 'underserved', 'title': 'Underserved areas in the tehsil',
        'prose': (f'Micro-watersheds of {r.tehsil} that share at least one of this unit\'s stresses, have fewer '
                  f'NREGA water works per 1,000 ha than the tehsil median ({m_nrega:.1f}), and have literacy below '
                  f'the median ({m_lit:.0f}%) or an ST and SC share of 30% or more. Candidates for livelihood and '
                  'NRM programmes; check them on the ground.') if m_nrega is not None and m_lit is not None else None,
        'table': {'columns': ['Micro-watershed', 'Shared stresses', 'ST + SC', 'Literacy', 'NREGA water works / 1,000 ha', 'Villages'],
                  'rows': table},
    }


def wb_field_tasks(r, persona):
    """Facilitator, waterbody report: what to record in Commons Connect."""
    trig = [n for n in (r.notes or []) if n.get('type') != 'opportunity']
    needs = [n for n in trig if n.get('id') in MAINTENANCE_RULES]
    groups = [{
        'title': '1. Geotag it and record its type',
        'prose': 'Check the type, size and who uses the water (irrigation, livestock, fish, households), and '
                 'photograph the bund, inlet and outlet.',
    }]
    if needs:
        groups.append({
            'title': '2. Mark it as needing maintenance if the village agrees',
            'items': [{'name': n.get('label'), 'what': plain(n.get('public_note'))} for n in needs],
        })
    cc = [f for f in (r.commons_connect or []) if (f.get('must_ask') or {}).get('band') == 'must']
    if cc:
        groups.append({'title': ('3.' if needs else '2.') + ' Fill these Commons Connect fields first',
                       'items': [{'name': f.get('label'), 'where': f.get('form_title')} for f in cc[:6]]})
    return {'id': 'field_tasks', 'title': 'Next steps in Commons Connect', 'groups': groups}
