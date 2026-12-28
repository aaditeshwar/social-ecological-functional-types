"""Questions that test the diagnosis (knowledge/validation.json, knowledge/waterbody/validation.json).

They are record-only: nothing here changes a result. Each question is filled from what the result shows for
the entity, the way the atlas fills it (web/index.html valQuestions), and returned in AnalyseResult.validation.
Collected answers go in the format of docs/validation.md.
"""
import re

from seft.expr import evaluate
from seft.util import knowledge_dir, load_json

_PH = re.compile(r'\{([A-Za-z_][A-Za-z0-9_.]*)\}')
_CACHE = {}


def load(kind):
    """The validation spec for 'mws' or 'village' (knowledge/validation.json) or 'waterbody'."""
    path = knowledge_dir() / ('waterbody/validation.json' if kind == 'waterbody' else 'validation.json')
    key = str(path)
    if key not in _CACHE:
        _CACHE[key] = load_json(path) if path.exists() else {}
    return _CACHE[key]


def fmt_value(v, unit=None):
    """Same formatting as the atlas's fmtVal + unitLabel."""
    if v is None or (isinstance(v, float) and v != v):
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return str(v)
    if unit in ('share', 'share of years', 'share of TLU', 'share of tree cover'):
        x = v * 100
        return f"{x:.1f}%" if abs(v) < 0.1 else f"{x:.0f}%"
    a = abs(v)
    if a >= 1000:
        s = f"{round(v):,}"
    elif a >= 100:
        s = f"{v:.0f}"
    elif a >= 10:
        s = f"{v:.1f}"
    else:
        s = f"{v:.2f}"
    return s + (f" {unit}" if unit and not unit.startswith('share') else '')


def plain(label):
    """A label without the part in brackets: 'Terrain (plain >= 60%)' -> 'Terrain'."""
    return re.sub(r'\s*\(.*$', '', str(label or '')).strip() or str(label or '')


def prob_text(p):
    return 'flagged from the data' if p is None else f"about {round(p * 100)}% likely"


def signed(x, n=1):
    """Same as the atlas's impSigned: '+4.0', '−3.1', '0.0'."""
    if x is None:
        return None
    t = f"{abs(x):.{n}f}"
    if float(t) == 0:
        return f"{0:.{n}f}"
    return ('+' if x > 0 else '−') + t


def _records(path):
    key = ('rec', str(path))
    try:
        mt = path.stat().st_mtime_ns
    except OSError:
        return None
    hit = _CACHE.get(key)
    if hit and hit[0] == mt:
        return hit[1]
    data = load_json(path)
    _CACHE[key] = (mt, data)
    return data


def impact_sentences(wb_id):
    """{'desilt_estimate', 'fp_estimate', 'fp_record'} for one waterbody from the saved impact records
    (data_dir/computed/impact/records.json and impact/farmpond/records.json), with the atlas's wording."""
    from seft.util import computed_dir
    out = {'desilt_estimate': '', 'fp_estimate': '', 'fp_record': False}
    base = computed_dir() / 'impact'
    labels = lambda f: (load_json(knowledge_dir() / 'impact' / f).get('verdict') or {}).get('labels') or {}
    recs = [r for r in (_records(base / 'records.json') or []) if str(r.get('wb_id')) == str(wb_id)]
    if recs:
        r = next((x for x in recs if x.get('window') != 'combined'), recs[0])
        w = ((r.get('effects') or {}).get('W') or {}).get('did')
        if r.get('verdict') != 'not_assessable' and w is not None:
            out['desilt_estimate'] = (f"The atlas estimates: {labels('settings.json').get(r['verdict'], r['verdict']).lower()} "
                                      f"({signed(w)} weeks of water a year against similar waterbodies).")
    fp = (_records(base / 'farmpond' / 'records.json') or {}).get(str(wb_id))
    if fp:
        out['fp_record'] = True
        tau = fp.get('tau')
        if fp.get('verdict') != 'not_assessable' and tau is not None:
            out['fp_estimate'] = (f"The atlas estimates: {labels('farmponds.json').get(fp['verdict'], fp['verdict']).lower()} "
                                  f"({signed(tau * 100)} points of cropping intensity in its zone of influence).")
    return out


def hyd_year(y):
    return f"{int(y)}-{str(int(y) + 1)[2:]}"


def _fill(text, fields, vars_, item):
    missing = []

    def sub(m):
        k = m.group(1)
        if k.startswith('item.'):
            v = (item or {}).get(k[5:])
        elif k.startswith('var.'):
            v = vars_.get(k[4:])
        else:
            v = fields.get(k)
        if v is None:
            missing.append(k)
            return ''
        return str(v)

    out = _PH.sub(sub, text)
    return out, missing


def build(spec, section, fields, vars_=None, lists=None, env=None):
    """Fill one section's questions: [{id, layer, item, text, options, note, grades}], in spec order.
    fields: entity fields; vars_: formatted variable values; lists: repeat name -> items; env: for show_if."""
    vars_, lists, env = vars_ or {}, lists or {}, dict(env or {})
    env.update({k: v for k, v in fields.items() if k not in env})
    sets = spec.get('answer_sets') or {}
    out = []
    for q in spec.get(section) or []:
        if q.get('show_if'):
            try:
                if evaluate(q['show_if'], env) is not True:
                    continue
            except Exception:
                continue
        opts = q['options'] if isinstance(q.get('options'), list) else sets.get(q.get('options'), [])
        items = lists.get(q['repeat']) or [] if q.get('repeat') else [None]
        for it in items:
            text, miss = _fill(q['text'], fields, vars_, it)
            if miss:
                continue
            grades, _ = _fill(q.get('grades') or '', fields, vars_, it)
            out.append({'id': q['id'], 'layer': q.get('layer'), 'item': (it or {}).get('id') if it else None,
                        'text': text, 'options': [{'id': o['id'], 'label': o['label'], 'score': o.get('score')} for o in opts],
                        'note': bool(q.get('note')), 'grades': grades or None})
    return out


# ---------------------------------------------------------------- micro-watershed
def mws(r, res, T, G, V, A=None, C=None):
    """r: the scored MWS record; res: its AnalyseResult (observed stresses, mix, context, interventions, schemes)."""
    spec = load('mws')
    if not spec:
        return []
    ind = r.get('ind') or {}
    units = {v['id']: v.get('unit') for v in (V or {}).get('variables') or []}
    vars_ = {k: fmt_value(ind.get(k), units.get(k)) for k in units if not isinstance(ind.get(k), (list, dict))}
    env = {k: v for k, v in ind.items() if not isinstance(v, (list, dict))}
    mix = res.mix or {}
    shares = mix.get('shares') or {}
    labels = {a['id']: a['label'] for a in (A or {}).get('archetypes') or []}
    dom = max((k for k in shares if k != 'other'), key=lambda k: shares.get(k) or 0, default=None)
    fields = {'dominant_id': dom, 'dominant_system': labels.get(dom, dom) if dom else None,
              'dominant_share': f"{round(100 * shares[dom])}%" if dom and shares.get(dom) is not None else None}
    present = [{'id': k, 'label': labels.get(k, k), 'share': f"{round(100 * (shares.get(k) or 0))}%"}
               for k in mix.get('present') or [] if k not in (dom, 'other')]
    ctx = res.context or {}
    clabels = ctx.get('labels') or {}
    contexts = []
    for d in (C or {}).get('dimensions') or []:
        cid = ctx.get(d['id'])
        if cid:
            contexts.append({'id': f"{d['id']}:{cid}", 'dimension': plain(d.get('label', d['id'])).lower(),
                             'label': plain(clabels.get(d['id'], cid))})
    rules = {x['id']: x for x in (G or {}).get('stresses') or []}
    osi = {}
    for p in (T or {}).get('production_systems') or []:
        for o in p['observed_stresses']:
            osi[f"{p['id']}.{o['id']}"] = (p, o)
    shown_s, shown_o = [], []
    for row in res.observed_stresses or []:
        if not _present(row):
            continue
        base, _, t = row['id'].partition(':')
        p_o = osi.get(base)
        otype = t or (p_o[1].get('type') if p_o else 'stress')
        lab = (p_o[1]['label'] if p_o else row.get('label') or row['id']) + (' (opportunities)' if t else '')
        full = f"{p_o[0]['label']} › {lab}" if p_o else lab
        cause = '; '.join(rules.get(x, {}).get('label', x) for x in row.get('positive') or []) or None
        it = {'id': row['id'], 'label': full, 'prob': prob_text(row.get('posterior')), 'cause': cause}
        (shown_o if otype == 'opportunity' else shown_s).append(it)
    ivs = [{'id': x['id'], 'label': x.get('name', x['id'])} for x in res.interventions or [] if x.get('fit') == 'suited']
    sch = [{'id': x['id'], 'label': x.get('name', x['id'])} for x in res.schemes or []]
    lists = {'present_systems': present, 'contexts': contexts, 'shown_stresses': shown_s,
             'shown_opportunities': shown_o, 'suggested_interventions': ivs, 'matched_schemes': sch}
    return build(spec, 'mws', fields, vars_, lists, env)


def _present(row):
    """An observed stress the result shows as likely: triggered, or with a causal pathway present."""
    return row.get('status') == 'triggered' or bool(row.get('positive'))


# ---------------------------------------------------------------- waterbody
def waterbody(b, res, K, works=None, impact=None):
    """b: the scored waterbody; res: its AnalyseResult; works: recorded desilting years;
    impact: {'desilt_estimate', 'fp_estimate', 'fp_record'}; by default from the saved impact records."""
    spec = load('waterbody')
    if not spec:
        return []
    if impact is None:
        try:
            impact = impact_sentences(b.get('wb_id'))
        except Exception:
            impact = {}
    v = b.get('vars') or {}
    years = b.get('years') or []
    status = res.status or ''
    st_labels = spec.get('status_labels') or {}
    ys = sorted(set(works or []))
    fw = v.get('first_wet_year')
    fields = {
        'years_wet': v.get('years_wet'), 'n_years': len(years) or None, 'first_year': years[0] if years else None,
        'status': status, 'status_label': st_labels.get(status, status),
        'area_ha': fmt_value(b.get('area_ha')), 'type': res.type, 'type_label': (res.identity or {}).get('type_label', res.type),
        'desilted': bool(ys), 'desilt_year': ', '.join(hyd_year(y) for y in ys) if ys else None,
        'desilt_estimate': (impact or {}).get('desilt_estimate', ''),
        'new_pond': status == 'new' or bool((impact or {}).get('fp_record')),
        'fp_year_text': f" (it first held water in {hyd_year(fw)})" if fw else '',
        'fp_estimate': (impact or {}).get('fp_estimate', ''),
    }
    rspec = {x['id']: x for x in K['rules']['rules']}
    rolespec = {x['id']: x for x in (K.get('roles') or {}).get('roles') or []}
    roles = [{'id': k, 'label': rolespec.get(k, {}).get('label', k), 'weight': w}
             for k, w in sorted((res.roles or {}).items(), key=lambda kv: -(kv[1] or 0)) if (w or 0) >= 0.4]
    shown_s, shown_o = [], []
    from .present import _rule_on
    pa = K['questions']['assessment'].get('positive_at', 0.5)
    recs = b.get('rules') or {}
    for row in res.pathways or []:
        if not _rule_on(recs.get(row['id']) or {}, pa):
            continue
        r = rspec.get(row['id'], {})
        it = {'id': row['id'], 'label': row.get('label') or row['id'], 'prob': prob_text(row.get('posterior'))}
        (shown_o if r.get('type') == 'opportunity' else shown_s).append(it)
    ivs = [{'id': x['id'], 'label': x.get('name', x['id'])} for x in res.interventions or [] if x.get('fit') == 'suited']
    lists = {'roles': roles, 'shown_stresses': shown_s, 'shown_opportunities': shown_o, 'suggested_interventions': ivs}
    env = {k: x for k, x in v.items() if not isinstance(x, (list, dict))}
    return build(spec, 'waterbody', fields, {}, lists, env)


# ---------------------------------------------------------------- village
def village(res):
    """res: the village AnalyseResult (mws with triggered observed stresses, villages[0].development)."""
    spec = load('village')
    if not spec:
        return []
    out = res.mws or []
    cnt, lab = {}, {}
    for x in out:
        for o in x.get('observed_stresses') or []:
            cnt[o['id']] = cnt.get(o['id'], 0) + 1
            lab[o['id']] = (o.get('label') or o['id']) + (' (opportunities)' if ':' in o['id'] else '')
    flagged = [{'id': k, 'label': lab[k], 'n': n} for k, n in sorted(cnt.items(), key=lambda kv: -kv[1])]
    dev = ((res.villages or [{}])[0] or {}).get('development') or {}
    gaps = [{'id': t['id'], 'label': t['label']} for g in dev.get('groups') or [] for t in g.get('themes') or []
            if t.get('rating') == 'low']
    if not gaps and dev.get('gaps'):
        gaps = [{'id': g, 'label': g} for g in dev['gaps']]
    vk = load_json(knowledge_dir() / 'villages.json') if (knowledge_dir() / 'villages.json').exists() else {}
    keys = {lab: key for key, lab, _ in (vk.get('access') or {}).get('items') or []}
    far = [{'id': keys.get(a['label'], a['label']), 'label': a['label'].lower(), 'km': round(a['km'])}
           for a in dev.get('access') or [] if a.get('far')]
    fields = {'n_mws': len(out)}
    lists = {'development_gaps': gaps, 'far_services': far, 'flagged_stresses': flagged}
    return build(spec, 'village', fields, {}, lists, {})
