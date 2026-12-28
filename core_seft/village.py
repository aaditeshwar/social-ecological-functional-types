"""analyse(kind='village') and report(kind='village').

A village lists the micro-watersheds that hold at least min_share of its area, and always the one that holds the
most (knowledge/villages.json; seft/villages.py). Each listed MWS is analysed as usual (kind='mws'), so the
village result carries their summaries; the report is a bundle of a village cover page and one report per MWS,
linked to one another.
"""
from seft import villages as V
from seft.intro_notes import render as render_note, join_and
from seft.util import load_json, knowledge_dir, slug

from .errors import UnknownEntity
from .present import jsonable
from .types import AnalyseResult


def _note_spec():
    p = knowledge_dir() / 'villages.json'
    return (load_json(p) if p.exists() else {}).get('note') or {}


def anchor(kind, district, uid):
    """Plain #name anchors (letters, digits, hyphens), as the atlas reads them."""
    return f"{ {'village': 'v', 'waterbody': 'w'}.get(kind, 'm')}-{slug(district).replace('_', '-')}-{str(uid).replace('_', '-')}"


def atlas_link(kind, district, uid):
    base = V.settings().get('atlas_url')
    return f'{base}#{anchor(kind, district, uid)}' if base else None


def locate(session, state, district, uid, tehsil=None, fetch=False):
    """(village id, tehsils of the district with cached data, pairs, village info, outline record)."""
    try:
        vid = int(uid)
    except (TypeError, ValueError):
        raise UnknownEntity(f'village uid must be a census village code, not {uid!r}')
    tehs = list(session._cached_tehsils(state, district)) or list(session._tehsils(state, district))
    pairs, info = V.district_pairs(state, district, tehs)
    if vid not in pairs:
        raise UnknownEntity(f'village {vid} is not in {state}/{district} (or has no micro-watershed intersections)')
    outline = None
    for t in ([tehsil] if tehsil else []) + tehs:
        for v in V.load_tehsil(state, district, t):
            if v.get('id') == vid:
                outline = dict(v, tehsil=t)
                break
        if outline:
            break
    return vid, tehs, pairs, info, outline


def analyse_village(session, state, district, uid, tehsil=None, answers=None, fetch=True, detail='summary'):
    vid, tehs, pairs, info, outline = locate(session, state, district, uid, tehsil, fetch)
    S = V.settings()
    rows = V.village_mws(pairs[vid], S['min_share'])
    vi = info.get(vid) or {}
    home_t = vi.get('tehsil') or (outline or {}).get('tehsil') or tehsil
    # tehsil of each MWS: the tehsil whose data lists it
    from seft.load import load_tehsil_villages
    mws_teh = {}
    for t in tehs:
        try:
            pr, _ = load_tehsil_villages(state, district, t)
        except Exception:
            continue
        for m, v, a in pr:
            if v == vid:
                mws_teh.setdefault(m, t)
    out = []
    for m, share, ha, largest in rows:
        try:
            r = session.analyse('mws', state=state, district=district, tehsil=mws_teh.get(m) or home_t, uid=m,
                                answers=(answers or {}).get(m) if isinstance(answers, dict) else None,
                                fetch=fetch, detail=detail)
        except Exception as e:  # an MWS outside the cached tehsils
            out.append({'uid': m, 'share': share, 'area_ha': ha, 'largest': largest, 'error': str(e)[:200]})
            continue
        trig = [o for o in r.observed_stresses or [] if o.get('status') == 'triggered']
        out.append({
            'uid': m, 'tehsil': r.tehsil, 'share': share, 'area_ha': ha, 'largest': largest,
            'intro_note': r.intro_note, 'dominant_system': (r.mix or {}).get('dominant'),
            'observed_stresses': [{'id': o['id'], 'label': o.get('label'), 'type': o.get('type'),
                                   'intensity': o.get('intensity')} for o in trig],
            'atlas': atlas_link('mws', district, m),
        })
    env, dev = _env(vid, vi, outline, home_t, pairs[vid], out, S)
    note = render_note(_note_spec(), env)
    kv = session._versions()
    lib, kn = (kv.get('library'), kv.get('knowledge')) if isinstance(kv, dict) else (None, None)
    res = AnalyseResult(kind='village', state=state, district=district, tehsil=home_t, uid=str(vid),
                        library_version=lib or '', knowledge_version=kn or '')
    res.identity = jsonable({'name': env['name'], 'village_id': vid, 'tehsil': home_t, 'area_ha': round(sum(pairs[vid].values()), 1),
                             'outline': bool(outline), 'atlas': atlas_link('village', district, vid),
                             'rule': f"micro-watersheds holding at least {env['min_pct']}% of the village, and always the largest"})
    res.intro_note = note
    res.villages = [jsonable({'id': vid, 'name': env['name'], 'tehsil': home_t, 'population': vi.get('pop'),
                              'st_population': vi.get('st'), 'sc_population': vi.get('sc'), 'literacy_rate': vi.get('literacy'),
                              'livestock': vi.get('livestock'), 'antyodaya': vi.get('anty'),
                              'facilities': vi.get('fac'), 'development': dev})]
    res.mws = jsonable(out)
    res.outline = (outline or {}).get('geom')
    from .validation import village as val_village
    res.validation = val_village(res)
    return res


def _env(vid, vi, outline, home_t, areas, out, S):
    """The village note's fields: name, area, its micro-watersheds and their triggered stresses, population,
    development gaps and far services. out: the listed MWS (uid, share, area_ha, observed_stresses, ...)."""
    stress_ct, labels = {}, {}
    for x in out:
        for o in x.get('observed_stresses') or []:
            stress_ct[o['id']] = stress_ct.get(o['id'], 0) + 1
            labels[o['id']] = o.get('label') or o['id']
    tot = sum(areas.values())
    listed = sum(x['area_ha'] for x in out)
    pop, st, sc = vi.get('pop'), vi.get('st'), vi.get('sc')
    stress_items = sorted(stress_ct.items(), key=lambda kv: -kv[1])
    env = {
        'name': vi.get('name') or (outline or {}).get('name') or f'Village {vid}', 'tehsil': home_t,
        'area_ha': round(tot), 'n_mws': len(out),
        'mws_text': join_and([f"{x['uid']} ({round(100 * x['share'])}%)" for x in out]),
        'largest_uid': out[0]['uid'] if out else '', 'largest_pct': round(100 * out[0]['share']) if out else 0,
        'outside_pct': round(100 * (tot - listed) / tot) if tot else 0,
        'pop': pop, 'st_pct': round(100 * st / pop) if pop and st is not None else None,
        'sc_pct': round(100 * sc / pop) if pop and sc is not None else None,
        'literacy': vi.get('literacy'),
        'n_stress': len(stress_items),
        'stress_text': join_and([f"{labels[k].lower()} (in {n} of {len(out)})" if len(out) > 1 else labels[k].lower()
                                 for k, n in stress_items[:5]]),
        'min_pct': round(100 * S['min_share']),
    }
    dev = V.development(vi.get('anty'), vi.get('fac'))
    env.update({'n_gaps': len(dev['gaps']), 'n_themes': dev['n_themes'],
                'gap_text': join_and([g.lower() for g in dev['gaps'][:3]]),
                'n_far': len(dev['far']), 'far_text': join_and(dev['far'][:3])})
    return env, dev


def mws_entry(m, share, ha, largest, row, district):
    """A listed micro-watershed of a village, from a tehsil.mws_row (None when its tehsil is not cached)."""
    if row is None:
        return {'uid': m, 'share': share, 'area_ha': ha, 'largest': largest,
                'error': 'its tehsil is not in the cache'}
    trig = [o for o in row['observed_stresses'] if o.get('status') == 'triggered']
    return {'uid': m, 'tehsil': row['tehsil'], 'share': share, 'area_ha': ha, 'largest': largest,
            'intro_note': row['intro_note'], 'dominant_system': (row['mix'] or {}).get('dominant'),
            'observed_stresses': [{'id': o['id'], 'label': o.get('label'), 'type': o.get('type'),
                                   'intensity': o.get('intensity')} for o in trig],
            'atlas': atlas_link('mws', district, m)}


def village_row(vid, vi, outline, home_t, areas, out, spec, keys, district=None):
    """One village for Session.tehsil_villages: the same note and fields as analyse(kind='village')."""
    from .tehsil import note_fields
    env, dev = _env(vid, vi, outline, home_t, areas, out, settings_cached())
    return jsonable({
        'uid': str(vid), 'name': env['name'], 'tehsil': home_t, 'area_ha': round(sum(areas.values()), 1),
        'intro_note': render_note(spec, env) or None, 'note_fields': note_fields(spec, env, keys),
        'population': vi.get('pop'), 'st_population': vi.get('st'), 'sc_population': vi.get('sc'),
        'literacy_rate': vi.get('literacy'),
        'development': {k: dev.get(k) for k in ('gaps', 'far', 'n_themes') if k in dev},
        'mws': out, 'centroid': (outline or {}).get('centroid'),
        'atlas': atlas_link('village', district, vid) if district else None,
    })


_S = None
def settings_cached():
    global _S
    if _S is None: _S = V.settings()
    return _S


# ------------------------------------------------------------------ report bundle

def _mws_feature(district, tehsils, uid):
    from .report import _mws_mask
    for t in tehsils:
        m, _ = _mws_mask(district, t, uid)
        if m:
            return m
    return None


def _label_point(feat):
    try:
        from shapely.geometry import shape
        p = shape(feat['geometry']).representative_point()
        return [round(p.x, 5), round(p.y, 5)]
    except Exception:
        return None


def build_village_report(session, *, state, district, uid, tehsil=None, persona=None, answers=None,
                         fetch=True, embed_maps=False, map_timeout=30):
    """A village cover page and one report per listed MWS, linked to one another (ReportBundle)."""
    from .report import (load_report_knowledge, _persona, _wms_map, _villages_table, build, embed_images)
    from .types import ReportBundle
    from seft.geo import decode
    pack = load_report_knowledge(session.knowledge_dir)
    persona_id, pconf = _persona(pack, persona)
    r = analyse_village(session, state, district, uid, tehsil=tehsil, answers=answers, fetch=fetch, detail='summary')
    name = (r.identity or {}).get('name') or f'Village {r.uid}'
    tehs = list(session._cached_tehsils(state, district)) or [r.tehsil]
    order = [r.tehsil] + [t for t in tehs if t != r.tehsil]
    village_feat = None
    if r.outline:
        rings = decode(r.outline)
        village_feat = {'type': 'Feature', 'properties': {'kind': 'village', 'uid': r.uid},
                        'geometry': {'type': 'MultiPolygon', 'coordinates': [[[list(p) for p in ring]] for ring in rings]}}
    palette = ['#1565c0', '#6a1b9a', '#00838f', '#ef6c00', '#2e7d32', '#ad1457']
    feats, ext = [], []
    for k, m in enumerate(r.mws):
        f = _mws_feature(district, order, m['uid'])
        if not f:
            continue
        feats.append({'geometry': f['geometry'], 'label': f"{m['uid']} · {round(100 * m['share'])}%",
                      'at': _label_point(f), 'href': f"mws_{m['uid']}.html", 'color': palette[k % len(palette)]})
        ext.append(f['geometry'])
    chapters = []
    mp = _wms_map(pack, 'lulc', district, r.tehsil, village_feat,
                  f'{name} (magenta) and the micro-watersheds it falls in, over land use. Click one to open its report.')
    if mp:
        mp['measure'] = False
        mp['features'] = feats
        if ext:
            polys = []
            for g in ext + ([village_feat['geometry']] if village_feat else []):
                polys.extend([g['coordinates']] if g['type'] == 'Polygon' else g['coordinates'])
            mp['extent'] = {'type': 'Feature', 'properties': {},
                            'geometry': {'type': 'MultiPolygon', 'coordinates': polys}}
    rows = []
    for m in r.mws:
        st = '; '.join(o.get('label') or o['id'] for o in m.get('observed_stresses') or []) or 'none flagged'
        rows.append({'name': f"Micro-watershed {m['uid']}", 'href': f"mws_{m['uid']}.html",
                     'fit': f"{round(100 * m['share'])}% of the village, {m['area_ha']:.0f} ha",
                     'what': m.get('intro_note') or m.get('error') or '',
                     'extra': [f'Flagged: {st}.']})
    chapters.append({'id': 'mws', 'title': 'Micro-watersheds of this village',
                     'prose': (r.identity or {}).get('rule', '').capitalize() + '.',
                     'maps': [mp] if mp else [], 'items': rows})
    vt = _villages_table(r, 'Census 2011 and livestock census, for the whole village.')
    for v in vt.get('rows') or []:
        v['href'] = None
    chapters.append({'id': 'people', 'title': 'Who lives here', 'villages_table': vt})
    dev = (r.villages[0] if r.villages else {}).get('development') or {}
    if dev.get('groups') or dev.get('access'):
        groups = []
        for g in dev.get('groups') or []:
            groups.append({'title': g['label'], 'items': [
                {'name': t['label'], 'fit': t['rating'] + (' — a gap' if t['rating'] == 'low' else '')} for t in g['themes']]})
        hh = dev.get('households') or []
        acc = dev.get('access') or []
        chapters.append({
            'id': 'development', 'title': 'Development profile',
            'prose': ('Mission Antyodaya (2020) rates the village on development themes; '
                      + (f"{len(dev['gaps'])} of {dev['n_themes']} are rated low (gaps): {', '.join(dev['gaps'])}." if dev.get('gaps')
                         else 'none is rated low.')),
            'groups': groups,
            'table': {'columns': ['Households', 'Number', 'Share'],
                      'rows': [[h['label'], int(h['value']), f"{round(100 * h['share'])}%" if h.get('share') is not None else '—'] for h in hh]} if hh else None,
        })
        if acc:
            chapters.append({'id': 'access', 'title': 'Distance to services',
                             'prose': 'Road distance to the nearest facility of each kind (CoRE Stack facilities data). '
                                      'Far means beyond the limit shown.',
                             'table': {'columns': ['Facility', 'km', 'Limit', ''],
                                       'rows': [[a['label'], a['km'], a['limit_km'], 'far' if a['far'] else ''] for a in acc]}})
    links = [{'label': 'Open in the atlas', 'href': (r.identity or {}).get('atlas'), 'target': '_blank'}] \
        if (r.identity or {}).get('atlas') else []
    links += [{'label': f"MWS {m['uid']} ({round(100 * m['share'])}%)", 'href': f"mws_{m['uid']}.html"} for m in r.mws]
    cover = jsonable({
        'kind': 'village', 'persona': persona_id, 'persona_label': pconf.get('label'),
        'title': f'{name} village', 'place': f'{state} / {district} / {r.tehsil}',
        'state': state, 'district': district, 'tehsil': r.tehsil, 'uid': r.uid,
        'intro_note': r.intro_note, 'chapters': chapters, 'links': links, 'maps_optional': True,
        'versions': {'library': r.library_version, 'knowledge': r.knowledge_version},
    })
    if embed_maps:
        ok, bad = embed_images(cover, timeout=map_timeout)
        cover['embed_stats'] = {'fetched': ok, 'failed': bad}
    pages = {'index.html': cover}
    for m in r.mws:
        if m.get('error'):
            continue
        rep = build(session, 'mws', state=state, district=district, tehsil=m.get('tehsil'), uid=m['uid'],
                    persona=persona_id, fetch=fetch, embed_maps=embed_maps, map_timeout=map_timeout)
        sp = rep.spec
        sp['links'] = [{'label': f'← {name} village', 'href': 'index.html'}] + [
            {'label': f"MWS {x['uid']}", 'href': f"mws_{x['uid']}.html"} for x in r.mws
            if x['uid'] != m['uid'] and not x.get('error')]
        for ch in sp.get('chapters') or []:
            for v in ((ch.get('villages_table') or {}).get('rows') or []):
                if str(v.get('id')) == str(r.uid):
                    v['href'] = 'index.html'
        pages[f"mws_{m['uid']}.html"] = sp
    return ReportBundle(kind='village', persona=persona_id, state=state, district=district, tehsil=r.tehsil,
                        uid=r.uid, pages=pages)
